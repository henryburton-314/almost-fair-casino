import json
from datetime import datetime, timezone

from app.engine.payout import JACKPOT_GROSS


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def dice_list(row) -> list[int] | None:
    faces = [row.die_1, row.die_2, row.die_3, row.die_4, row.die_5, row.die_6]
    if all(face is None for face in faces):
        return None
    if any(face is None for face in faces):
        raise RuntimeError("Round has a partial dice result.")
    return [int(face) for face in faces]


def assign_dice(row, dice: list[int]) -> None:
    if dice_list(row) is not None:
        return
    row.die_1, row.die_2, row.die_3, row.die_4, row.die_5, row.die_6 = dice


def tier_for(bet) -> str | None:
    if bet.status == "REFUNDED":
        return "refund"
    if bet.gross_payout is None:
        return None
    if bet.gross_payout == 0:
        return "loss"
    if bet.gross_payout == JACKPOT_GROSS[bet.bet_type] * bet.units:
        return "jackpot"
    return "ordinary"


def round_payload(row, *, now: datetime, stake_total: int, bet_count: int) -> dict:
    dice = dice_list(row)
    return {
        "id": row.id,
        "rules_version": row.rules_version,
        "status": row.status,
        "opens_at": iso(row.opens_at),
        "locks_at": iso(row.locks_at),
        "generated_at": iso(row.generated_at),
        "settled_at": iso(row.settled_at),
        "server_now": iso(now),
        "dice": dice,
        "distinct_values": len(set(dice)) if dice else None,
        "dealer_id": row.dealer_id,
        "accepted_stake_total": stake_total,
        "accepted_bet_count": bet_count,
    }


def history_payload(row) -> dict:
    dice = dice_list(row)
    return {
        "id": row.id,
        "rules_version": row.rules_version,
        "status": row.status,
        "settled_at": iso(row.settled_at),
        "dice": dice,
        "distinct_values": len(set(dice)) if dice else None,
        "dealer_id": row.dealer_id,
    }


def bet_payload(bet, round_row=None) -> dict:
    gross = bet.gross_payout
    dice = dice_list(round_row) if round_row is not None else None
    return {
        "id": bet.id,
        "round_id": bet.round_id,
        "bet_type": bet.bet_type,
        "units": bet.units,
        "stake_amount": bet.stake_amount,
        "magic_number": bet.magic_number,
        "supermagic_number": bet.supermagic_number,
        "normal_magic_number": bet.normal_magic_number,
        "rules_version": bet.rules_version,
        "status": bet.status,
        "gross_payout": gross,
        "net": None if gross is None else gross - bet.stake_amount,
        "tier": tier_for(bet),
        "created_at": iso(bet.created_at),
        "settled_at": iso(bet.settled_at),
        "idempotency_key": bet.idempotency_key,
        "dice": dice,
        "distinct_values": len(set(dice)) if dice else None,
    }


def audit(session, actor: str, action: str, entity_id: str, metadata: dict, now: datetime) -> None:
    from app.models import AuditEvent

    session.add(
        AuditEvent(
            actor=actor,
            action=action,
            entity_id=str(entity_id),
            created_at=now,
            metadata_json=json.dumps(metadata, separators=(",", ":"), sort_keys=True),
        )
    )
