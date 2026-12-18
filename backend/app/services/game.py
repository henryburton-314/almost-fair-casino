"""Authoritative round lifecycle, bets, and the demo ledger."""

import logging
import threading
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.auth import hash_password, issue_token, read_token, verify_password
from app.engine.dice import generate_dice
from app.engine.exposure import PlacedBet, exposure_summary
from app.engine.payout import RULES_VERSION, gross_payout, stake_amount, validate_selection
from app.errors import GameError
from app.models import AuditEvent, Bet, LedgerEntry, Round, User, Wallet
from app.serialize import (
    assign_dice,
    audit,
    bet_payload,
    dice_list,
    history_payload,
    round_payload,
)

logger = logging.getLogger(__name__)

COUNTED_STATUSES = ("ACCEPTED", "SETTLED")


class UserView:
    def __init__(self, user_id: int, username: str, role: str, balance: int) -> None:
        self.id = user_id
        self.username = username
        self.role = role
        self.balance = balance

    def public(self) -> dict:
        return {"id": self.id, "username": self.username, "role": self.role}


class Game:
    def __init__(self, settings, session_factory, clock, *, session_secret: str, testing: bool) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.clock = clock
        self.session_secret = session_secret
        self.password_iterations = 10_000 if testing else 200_000
        self._lock = threading.RLock()

    def seed(self) -> None:
        with self._lock:
            session = self._open()
            try:
                self._ensure_account(session, self.settings.dealer_username, self.settings.dealer_password, "dealer")
                self._ensure_account(session, self.settings.admin_username, self.settings.admin_password, "admin")
                if session.query(Round).filter(Round.current_marker == 1).one_or_none() is None:
                    self._open_round(session, "system:startup")
                self._assert_consistent(session)
                session.commit()
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()

    def recover(self) -> list[dict]:
        """Finish a committed roll after a restart. Never generates a second result."""
        with self._lock:
            session = self._open()
            try:
                row = self._current(session)
                if row is None:
                    opened = self._open_round(session, "system:startup")
                    self._assert_consistent(session)
                    session.commit()
                    return [self._public_round(session, opened)]
                if dice_list(row) is not None and self._needs_settlement(session, row):
                    return self._settle_in_session(session, row)
                return []
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()

    def tick(self) -> list[dict]:
        with self._lock:
            session = self._open()
            try:
                now = self.clock.now()
                row = self._current(session)
                if row is None:
                    opened = self._open_round(session, "system:startup")
                    session.commit()
                    return [self._public_round(session, opened)]
                if row.status == "OPEN" and now >= row.locks_at:
                    row.status = "LOCKED"
                    audit(session, "system:clock", "round.lock", str(row.id), {}, now)
                    session.commit()
                    return [self._public_round(session, row)]
                if (
                    row.status == "LOCKED"
                    and self.settings.auto_dealer
                    and now >= row.locks_at + timedelta(seconds=self.settings.roll_delay_seconds)
                ):
                    self._commit_dice_in_session(session, row, "system:auto-dealer")
                    return self._settle_in_session(session, row)
                if row.status == "ROLLING" and dice_list(row) is not None:
                    return self._settle_in_session(session, row)
                if (
                    row.status == "SETTLED"
                    and row.settled_at is not None
                    and now >= row.settled_at + timedelta(seconds=self.settings.result_seconds)
                ):
                    opened = self._complete_and_open(session, row)
                    return [self._public_round(session, opened)]
                return []
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()

    def register(self, username: str, password: str) -> dict:
        if username in {self.settings.dealer_username, self.settings.admin_username}:
            raise GameError("That username is already registered.", 409)
        with self._lock:
            session = self._open()
            try:
                if session.query(User).filter(User.username == username).one_or_none():
                    raise GameError("That username is already registered.", 409)
                user = self._create_user(session, username, password, "player")
                self._assert_consistent(session)
                session.commit()
                view = self._view(session, user.id)
                return self._auth_payload(view)
            except GameError:
                session.rollback()
                raise
            except IntegrityError as exc:
                session.rollback()
                raise GameError("That username is already registered.", 409) from exc
            finally:
                session.close()

    def login(self, username: str, password: str) -> dict:
        with self._lock:
            session = self._open()
            try:
                user = session.query(User).filter(User.username == username).one_or_none()
                if user is None:
                    hash_password(password, iterations=self.password_iterations)
                    raise GameError("Incorrect username or password.", 401)
                if not verify_password(password, user.password_hash):
                    raise GameError("Incorrect username or password.", 401)
                if user.status != "active":
                    raise GameError("This account is not active.", 403)
                now = self.clock.now()
                audit(session, f"user:{user.id}", "user.login", str(user.id), {}, now)
                session.commit()
                return self._auth_payload(self._view(session, user.id))
            except GameError:
                session.rollback()
                raise
            finally:
                session.close()

    def user_from_token(self, token: str) -> UserView:
        user_id = read_token(token, self.session_secret)
        with self._lock:
            session = self._open()
            try:
                user = session.get(User, user_id)
                if user is None or user.status != "active":
                    raise GameError("Authentication required.", 401)
                return self._view(session, user.id)
            finally:
                session.close()

    def rules_view(self) -> dict:
        from app.rules_doc import build_rules

        return build_rules(self.settings)

    def current_round_view(self) -> dict:
        with self._lock:
            session = self._open()
            try:
                row = self._current(session)
                if row is None:
                    raise GameError("No active round.", 404)
                return round_payload(row, now=self.clock.now(), **self._counts(session, row.id))
            finally:
                session.close()

    def round_view(self, round_id: int) -> dict:
        with self._lock:
            session = self._open()
            try:
                row = session.get(Round, round_id)
                if row is None:
                    raise GameError("Round not found.", 404)
                return round_payload(row, now=self.clock.now(), **self._counts(session, row.id))
            finally:
                session.close()

    def history(self, limit: int) -> list[dict]:
        limit = min(max(limit, 1), 50)
        with self._lock:
            session = self._open()
            try:
                rows = (
                    session.query(Round)
                    .filter(Round.status.in_(("COMPLETE", "CANCELLED")))
                    .order_by(Round.id.desc())
                    .limit(limit)
                    .all()
                )
                return [history_payload(row) for row in rows]
            finally:
                session.close()

    def my_bets(self, user_id: int, limit: int = 50) -> list[dict]:
        limit = min(max(limit, 1), 100)
        with self._lock:
            session = self._open()
            try:
                rows = (
                    session.query(Bet, Round)
                    .join(Round, Bet.round_id == Round.id)
                    .filter(Bet.user_id == user_id)
                    .order_by(Bet.id.desc())
                    .limit(limit)
                    .all()
                )
                return [bet_payload(bet, rnd) for bet, rnd in rows]
            finally:
                session.close()

    def connection_snapshot(self, user_id: int | None) -> list[dict]:
        payloads = [{"type": "hello", "user": None}]
        with self._lock:
            session = self._open()
            try:
                row = self._current(session)
                if user_id is not None:
                    view = self._view(session, user_id)
                    payloads[0] = {"type": "hello", "user": view.public()}
                if row is not None:
                    payloads.append(
                        {
                            "type": "round",
                            "round": round_payload(row, now=self.clock.now(), **self._counts(session, row.id)),
                        }
                    )
                if user_id is not None:
                    payloads.append({"type": "wallet", "balance": self._view(session, user_id).balance})
                    bets = (
                        session.query(Bet, Round)
                        .join(Round, Bet.round_id == Round.id)
                        .filter(Bet.user_id == user_id)
                        .order_by(Bet.id.desc())
                        .limit(50)
                        .all()
                    )
                    payloads.append({"type": "bets", "bets": [bet_payload(bet, rnd) for bet, rnd in bets]})
                return payloads
            finally:
                session.close()

    def place_bet(self, user_id: int, body) -> tuple[dict, list[dict], bool]:
        with self._lock:
            session = self._open()
            try:
                existing = (
                    session.query(Bet)
                    .filter(Bet.user_id == user_id, Bet.idempotency_key == body.idempotency_key)
                    .one_or_none()
                )
                if existing is not None:
                    if not self._same_request(existing, body):
                        raise GameError("That idempotency key was already used for a different bet.", 409)
                    receipt = self._receipt(session, existing, replay=True)
                    session.rollback()
                    return receipt, [], True

                row = self._lock_query(session, session.query(Round).filter(Round.id == body.round_id)).one_or_none()
                if row is None:
                    raise GameError("Round not found.", 404)
                now = self.clock.now()
                if row.status != "OPEN" or row.current_marker != 1 or now >= row.locks_at:
                    raise GameError("Betting is closed for this round.", 400)
                if row.rules_version != RULES_VERSION:
                    raise GameError("Unsupported rules version.", 500)
                try:
                    validate_selection(
                        body.bet_type,
                        body.units,
                        body.magic_number,
                        body.supermagic_number,
                        body.normal_magic_number,
                        max_units=self.settings.max_units,
                    )
                except ValueError as exc:
                    raise GameError(str(exc), 400) from exc

                duplicate = (
                    session.query(Bet)
                    .filter(Bet.user_id == user_id, Bet.round_id == row.id, Bet.bet_type == body.bet_type)
                    .one_or_none()
                )
                if duplicate is not None:
                    raise GameError("You already placed this bet type on this round.", 400)

                stake = stake_amount(body.bet_type, body.units)
                wallet = self._lock_query(session, session.query(Wallet).filter(Wallet.user_id == user_id)).one()
                if wallet.integer_balance < stake:
                    raise GameError("Insufficient demo credits.", 400)
                already = (
                    session.query(func.coalesce(func.sum(Bet.stake_amount), 0))
                    .filter(Bet.user_id == user_id, Bet.round_id == row.id, Bet.status.in_(COUNTED_STATUSES))
                    .scalar()
                )
                if int(already) + stake > self.settings.max_user_stake_per_round:
                    raise GameError("That bet exceeds your per-round stake limit.", 400)

                accepted = (
                    session.query(Bet)
                    .filter(Bet.round_id == row.id, Bet.status.in_(COUNTED_STATUSES))
                    .all()
                )
                candidate = accepted + [
                    Bet(
                        bet_type=body.bet_type,
                        units=body.units,
                        magic_number=body.magic_number,
                        supermagic_number=body.supermagic_number,
                        normal_magic_number=body.normal_magic_number,
                    )
                ]
                summary = exposure_summary([self._placed(bet) for bet in candidate])
                if summary["worst_case_loss"] > self.settings.max_worst_case_loss:
                    raise GameError("That bet exceeds the table exposure limit.", 400)

                bet = Bet(
                    user_id=user_id,
                    round_id=row.id,
                    bet_type=body.bet_type,
                    units=body.units,
                    stake_amount=stake,
                    magic_number=body.magic_number,
                    supermagic_number=body.supermagic_number,
                    normal_magic_number=body.normal_magic_number,
                    rules_version=row.rules_version,
                    status="ACCEPTED",
                    gross_payout=None,
                    created_at=now,
                    idempotency_key=body.idempotency_key,
                )
                session.add(bet)
                session.flush()
                session.add(
                    LedgerEntry(
                        user_id=user_id,
                        bet_id=bet.id,
                        round_id=row.id,
                        type="STAKE",
                        signed_integer_amount=-stake,
                        created_at=now,
                        unique_reference=f"stake:{bet.id}",
                    )
                )
                wallet.integer_balance -= stake
                wallet.updated_at = now
                audit(
                    session,
                    f"user:{user_id}",
                    "bet.accept",
                    str(bet.id),
                    {"round_id": row.id, "bet_type": bet.bet_type, "units": bet.units, "stake": stake},
                    now,
                )
                self._assert_consistent(session)
                session.commit()
                receipt = self._receipt(session, bet, replay=False)
                events = [
                    self._public_round(session, row),
                    {"audience": "user", "user_id": user_id, "payload": {"type": "wallet", "balance": receipt["wallet_balance"]}},
                    {"audience": "user", "user_id": user_id, "payload": {"type": "bet", "bet": receipt}},
                ]
                return receipt, events, False
            except GameError:
                session.rollback()
                raise
            except IntegrityError as exc:
                session.rollback()
                message = str(exc.orig) if getattr(exc, "orig", None) else str(exc)
                if "uq_bet" in message or "UNIQUE" in message.upper():
                    raise GameError("That bet conflicts with an existing bet.", 409) from exc
                raise
            finally:
                session.close()

    def commit_dice(self, round_id: int, actor: str) -> list[int]:
        with self._lock:
            session = self._open()
            try:
                row = session.get(Round, round_id)
                if row is None:
                    raise GameError("Round not found.", 404)
                return self._commit_dice_in_session(session, row, actor)
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()

    def settle(self, round_id: int) -> tuple[dict, list[dict]]:
        with self._lock:
            session = self._open()
            try:
                row = session.get(Round, round_id)
                if row is None:
                    raise GameError("Round not found.", 404)
                events = self._settle_in_session(session, row)
                payload = next(event["payload"]["round"] for event in events if event["payload"]["type"] == "round")
                return payload, events
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()

    def roll(self, round_id: int, actor: str) -> tuple[dict, list[dict]]:
        self.commit_dice(round_id, actor)
        return self.settle(round_id)

    def dealer_snapshot(self) -> dict:
        with self._lock:
            session = self._open()
            try:
                row = self._current(session)
                if row is None:
                    raise GameError("No active round.", 404)
                _stake, _count, bets = self._book(session, row.id)
                summary = exposure_summary([self._placed(bet) for bet in bets])
                realized = None
                if row.status in ("SETTLED", "COMPLETE") and all(bet.gross_payout is not None for bet in bets):
                    realized = summary["total_stake"] - sum(bet.gross_payout or 0 for bet in bets)
                recent = (
                    session.query(Round)
                    .filter(Round.status.in_(("COMPLETE", "CANCELLED")))
                    .order_by(Round.id.desc())
                    .limit(12)
                    .all()
                )
                return {
                    "round": round_payload(row, now=self.clock.now(), **self._counts(session, row.id)),
                    "exposure": {
                        "total_stake": summary["total_stake"],
                        "worst_case_house_net": summary["worst_case_house_net"],
                        "worst_case_loss": summary["worst_case_loss"],
                        "limit": self.settings.max_worst_case_loss,
                        "realized_house_net": realized,
                    },
                    "recent_rounds": [history_payload(item) for item in recent],
                }
            finally:
                session.close()

    def refund(self, round_id: int, actor: str, reason: str) -> tuple[dict, list[dict]]:
        with self._lock:
            session = self._open()
            try:
                row = session.get(Round, round_id)
                if row is None:
                    raise GameError("Round not found.", 404)
                if row.current_marker != 1:
                    raise GameError("Only the current round can be refunded.", 409)
                if dice_list(row) is not None or row.status not in ("OPEN", "LOCKED"):
                    raise GameError("A committed result cannot be cancelled.", 409)
                now = self.clock.now()
                bets = session.query(Bet).filter(Bet.round_id == row.id, Bet.status == "ACCEPTED").all()
                user_ids = set()
                for bet in bets:
                    wallet = self._lock_query(session, session.query(Wallet).filter(Wallet.user_id == bet.user_id)).one()
                    wallet.integer_balance += bet.stake_amount
                    wallet.updated_at = now
                    session.add(
                        LedgerEntry(
                            user_id=bet.user_id,
                            bet_id=bet.id,
                            round_id=row.id,
                            type="REFUND",
                            signed_integer_amount=bet.stake_amount,
                            created_at=now,
                            unique_reference=f"refund:{bet.id}",
                        )
                    )
                    bet.status = "REFUNDED"
                    bet.settled_at = now
                    user_ids.add(bet.user_id)
                row.status = "CANCELLED"
                row.settled_at = now
                row.current_marker = None
                audit(
                    session,
                    actor,
                    "round.refund",
                    str(row.id),
                    {"reason": reason, "refunded_bets": len(bets)},
                    now,
                )
                session.flush()
                opened = self._open_round(session, actor)
                self._assert_consistent(session)
                session.commit()
                events = [self._public_round(session, opened)]
                for user_id in user_ids:
                    balance = session.get(Wallet, user_id).integer_balance
                    events.append(
                        {"audience": "user", "user_id": user_id, "payload": {"type": "wallet", "balance": balance}}
                    )
                refunded = session.query(Bet).filter(Bet.round_id == row.id, Bet.status == "REFUNDED").all()
                for bet in refunded:
                    events.append(
                        {
                            "audience": "user",
                            "user_id": bet.user_id,
                            "payload": {"type": "bet", "bet": bet_payload(bet, row)},
                        }
                    )
                opened_payload = round_payload(opened, now=self.clock.now(), **self._counts(session, opened.id))
                return opened_payload, events
            except GameError:
                session.rollback()
                raise
            finally:
                session.close()

    def _open(self):
        return self.session_factory()

    def _lock_query(self, session, query):
        bind = session.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            return query.with_for_update()
        return query

    def _create_user(self, session, username: str, password: str, role: str) -> User:
        now = self.clock.now()
        user = User(
            username=username,
            password_hash=hash_password(password, iterations=self.password_iterations),
            role=role,
            status="active",
            created_at=now,
        )
        session.add(user)
        session.flush()
        session.add(Wallet(user_id=user.id, integer_balance=self.settings.initial_balance, updated_at=now))
        session.add(
            LedgerEntry(
                user_id=user.id,
                bet_id=None,
                round_id=None,
                type="DEMO_GRANT",
                signed_integer_amount=self.settings.initial_balance,
                created_at=now,
                unique_reference=f"demo-grant:{user.id}",
            )
        )
        audit(session, f"user:{user.id}", "user.register", str(user.id), {"role": role}, now)
        return user

    def _ensure_account(self, session, username: str, password: str, role: str) -> None:
        existing = session.query(User).filter(User.username == username).one_or_none()
        if existing is None:
            self._create_user(session, username, password, role)
            logger.info("Seeded %s account %s", role, username)

    def _current(self, session):
        return session.query(Round).filter(Round.current_marker == 1).one_or_none()

    def _open_round(self, session, actor: str) -> Round:
        now = self.clock.now()
        row = Round(
            rules_version=self.settings.rules_version,
            status="OPEN",
            opens_at=now,
            locks_at=now + timedelta(seconds=self.settings.betting_seconds),
            current_marker=1,
        )
        session.add(row)
        session.flush()
        audit(
            session,
            actor,
            "round.open",
            str(row.id),
            {"rules_version": row.rules_version, "locks_at": row.locks_at.isoformat()},
            now,
        )
        return row

    def _complete_and_open(self, session, row: Round) -> Round:
        now = self.clock.now()
        row.status = "COMPLETE"
        row.current_marker = None
        audit(session, "system:clock", "round.complete", str(row.id), {}, now)
        session.flush()
        opened = self._open_round(session, "system:round-cycle")
        session.commit()
        return opened

    def _commit_dice_in_session(self, session, row: Round, actor: str) -> list[int]:
        if row.status not in ("LOCKED", "ROLLING"):
            raise GameError("Roll is only allowed after betting is locked.", 409)
        existing = dice_list(row)
        if existing is not None:
            return existing
        dice = generate_dice()
        now = self.clock.now()
        assign_dice(row, dice)
        row.generated_at = now
        row.dealer_id = actor
        row.status = "ROLLING"
        audit(session, actor, "round.roll", str(row.id), {"dice": dice}, now)
        session.commit()
        return dice

    def _needs_settlement(self, session, row: Round) -> bool:
        if row.status == "ROLLING":
            return True
        return session.query(Bet).filter(Bet.round_id == row.id, Bet.status == "ACCEPTED").count() > 0

    def _settle_in_session(self, session, row: Round) -> list[dict]:
        dice = dice_list(row)
        if dice is None:
            raise GameError("No committed result to settle.", 409)
        if row.status not in ("ROLLING", "SETTLED"):
            raise GameError("This round is not ready to settle.", 409)
        if row.rules_version != RULES_VERSION:
            raise GameError("Unsupported rules version.", 500)
        now = self.clock.now()
        bets = session.query(Bet).filter(Bet.round_id == row.id, Bet.status == "ACCEPTED").all()
        events: list[dict] = []
        touched: set[int] = set()
        for bet in bets:
            if bet.rules_version != RULES_VERSION:
                raise GameError("Unsupported rules version.", 500)
            gross = gross_payout(
                bet.bet_type,
                bet.units,
                dice,
                magic=bet.magic_number,
                supermagic=bet.supermagic_number,
                normal_magic=bet.normal_magic_number,
            )
            bet.gross_payout = gross
            bet.status = "SETTLED"
            bet.settled_at = now
            if gross > 0:
                wallet = self._lock_query(session, session.query(Wallet).filter(Wallet.user_id == bet.user_id)).one()
                wallet.integer_balance += gross
                wallet.updated_at = now
                session.add(
                    LedgerEntry(
                        user_id=bet.user_id,
                        bet_id=bet.id,
                        round_id=row.id,
                        type="PAYOUT",
                        signed_integer_amount=gross,
                        created_at=now,
                        unique_reference=f"payout:{bet.id}",
                    )
                )
            touched.add(bet.user_id)
            events.append(
                {"audience": "user", "user_id": bet.user_id, "payload": {"type": "bet", "bet": bet_payload(bet, row)}}
            )
        if row.status != "SETTLED":
            row.status = "SETTLED"
            row.settled_at = now
            audit(
                session,
                row.dealer_id or "system:settlement",
                "round.settle",
                str(row.id),
                {"dice": dice, "bets": len(bets)},
                now,
            )
        for user_id in touched:
            balance = session.get(Wallet, user_id).integer_balance
            events.append({"audience": "user", "user_id": user_id, "payload": {"type": "wallet", "balance": balance}})
        self._assert_consistent(session)
        session.commit()
        events.append(self._public_round(session, row))
        return events

    def _book(self, session, round_id: int):
        bets = (
            session.query(Bet)
            .filter(Bet.round_id == round_id, Bet.status.in_(COUNTED_STATUSES))
            .all()
        )
        return sum(bet.stake_amount for bet in bets), len(bets), bets

    def _counts(self, session, round_id: int) -> dict:
        stake, count, _bets = self._book(session, round_id)
        return {"stake_total": stake, "bet_count": count}

    def _public_round(self, session, row: Round) -> dict:
        payload = round_payload(row, now=self.clock.now(), **self._counts(session, row.id))
        return {"audience": "public", "payload": {"type": "round", "round": payload}}

    def _placed(self, bet) -> PlacedBet:
        return PlacedBet(
            bet.bet_type,
            bet.units,
            magic=bet.magic_number,
            supermagic=bet.supermagic_number,
            normal_magic=bet.normal_magic_number,
        )

    def _view(self, session, user_id: int) -> UserView:
        user = session.get(User, user_id)
        wallet = session.get(Wallet, user_id)
        return UserView(user.id, user.username, user.role, wallet.integer_balance)

    def _auth_payload(self, view: UserView) -> dict:
        return {
            "token": issue_token(view.id, self.session_secret),
            "user": view.public(),
            "balance": view.balance,
        }

    def _receipt(self, session, bet: Bet, *, replay: bool) -> dict:
        row = session.get(Round, bet.round_id)
        payload = bet_payload(bet, row)
        payload["wallet_balance"] = session.get(Wallet, bet.user_id).integer_balance
        payload["idempotent_replay"] = replay
        return payload

    def _same_request(self, bet: Bet, body) -> bool:
        return (
            bet.round_id == body.round_id
            and bet.bet_type == body.bet_type
            and bet.units == body.units
            and bet.magic_number == body.magic_number
            and bet.supermagic_number == body.supermagic_number
            and bet.normal_magic_number == body.normal_magic_number
        )

    def _assert_consistent(self, session) -> None:
        totals = {
            user_id: int(total)
            for user_id, total in session.query(
                LedgerEntry.user_id,
                func.coalesce(func.sum(LedgerEntry.signed_integer_amount), 0),
            )
            .group_by(LedgerEntry.user_id)
            .all()
        }
        wallets = session.query(Wallet).all()
        wallet_ids = set()
        for wallet in wallets:
            wallet_ids.add(wallet.user_id)
            ledger_total = totals.get(wallet.user_id, 0)
            if ledger_total != wallet.integer_balance:
                raise RuntimeError(
                    f"Ledger mismatch for user {wallet.user_id}: "
                    f"wallet {wallet.integer_balance} ledger {ledger_total}"
                )
        missing = set(totals) - wallet_ids
        if missing:
            raise RuntimeError(f"Ledger entries without a wallet: {sorted(missing)}")
        # Touch the audit table so a missing migration fails loudly in tests.
        session.query(func.count(AuditEvent.id)).scalar()
