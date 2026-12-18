import threading

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.auth import issue_token
from app.config import Settings
from app.errors import GameError
from app.main import create_app
from app.models import Bet, Round, User
from app.schemas import BetRequest
from app.services.game import Game


def make_app(tmp_path, **overrides):
    values = {
        "database_url": "sqlite:///" + (tmp_path / "casino.db").resolve().as_posix(),
        "session_secret": "test-secret",
        "auto_advance": False,
        "auto_dealer": False,
        "betting_seconds": 30,
        "result_seconds": 5,
        "roll_delay_seconds": 1.5,
        "initial_balance": 1000,
        "max_units": 10,
        "max_user_stake_per_round": 100,
        "max_worst_case_loss": 100_000,
        "dealer_password": "dealer-demo",
        "admin_password": "admin-demo",
    }
    values.update(overrides)
    return create_app(Settings(**values), testing=True)


@pytest.fixture
def client(tmp_path):
    app = make_app(tmp_path)
    with TestClient(app) as test_client:
        yield test_client


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def register(client, username="ada", password="password1"):
    response = client.post("/api/auth/register", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def login(client, username, password):
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def current(client):
    response = client.get("/api/rounds/current")
    assert response.status_code == 200, response.text
    return response.json()


def place(client, token, **payload):
    response = client.post("/api/bets", headers=auth(token), json=payload)
    return response


def lock(client):
    client.app.state.clock.advance(client.app.state.settings.betting_seconds)
    client.app.state.game.tick()
    return current(client)


def test_register_grants_nonredeemable_demo_credits_and_hides_the_password(client):
    created = register(client)
    assert created["balance"] == 1000
    assert "password" not in created["user"]
    me = client.get("/api/auth/me", headers=auth(created["token"]))
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "player"
    wallet = client.get("/api/me/wallet", headers=auth(created["token"]))
    assert wallet.json() == {"balance": 1000, "demo_credits": True, "redeemable": False}
    rules = client.get("/api/rules")
    body = rules.json()
    assert body["demo_credits"] is True
    assert body["redeemable"] is False
    assert body["rtp_numerator"] == 485
    assert body["rtp_denominator"] == 486
    assert body["house_edge_numerator"] == 1


def test_reserved_role_and_bad_login_are_rejected(client):
    taken = client.post("/api/auth/register", json={"username": "dealer", "password": "password1"})
    assert taken.status_code == 409
    elevated = client.post(
        "/api/auth/register",
        json={"username": "newplayer", "password": "password1", "role": "dealer"},
    )
    assert elevated.status_code == 422
    bad = client.post("/api/auth/login", json={"username": "ada", "password": "password1"})
    assert bad.status_code == 401
    expired = issue_token(1, "test-secret", ttl_seconds=-10)
    assert client.get("/api/me/wallet", headers=auth(expired)).status_code == 401
    assert client.get("/api/me/wallet", headers=auth("tampered.token")).status_code == 401


def test_two_players_share_one_round_and_cannot_read_each_others_bets(client):
    ada = register(client, "ada")
    bea = register(client, "bea")
    first = current(client)
    second = current(client)
    assert first["id"] == second["id"]
    assert first["status"] == "OPEN"
    assert first["dice"] is None
    response = place(
        client,
        ada["token"],
        round_id=first["id"],
        bet_type="A",
        units=1,
        idempotency_key="ada-variety-1",
    )
    assert response.status_code == 201, response.text
    ada_bets = client.get("/api/me/bets", headers=auth(ada["token"])).json()["bets"]
    bea_bets = client.get("/api/me/bets", headers=auth(bea["token"])).json()["bets"]
    assert len(ada_bets) == 1
    assert bea_bets == []
    public = client.get(f"/api/rounds/{first['id']}").json()
    assert "bets" not in public
    assert public["accepted_bet_count"] == 1
    assert public["accepted_stake_total"] == 1


def test_rejects_client_controlled_money_fields_and_bad_selections(client):
    ada = register(client)
    round_id = current(client)["id"]
    extra = place(
        client,
        ada["token"],
        round_id=round_id,
        bet_type="A",
        units=1,
        idempotency_key="extra-fields-key",
        stake_amount=1,
        gross_payout=10,
        dice=[1, 2, 3, 4, 5, 6],
        user_id=1,
        rules_version="9.9",
    )
    assert extra.status_code == 422
    duplicate = place(
        client,
        ada["token"],
        round_id=round_id,
        bet_type="C",
        units=1,
        supermagic_number=2,
        normal_magic_number=2,
        idempotency_key="duplicate-magic",
    )
    assert duplicate.status_code == 422
    missing = place(
        client,
        ada["token"],
        round_id=round_id,
        bet_type="B",
        units=1,
        idempotency_key="missing-magic-num",
    )
    assert missing.status_code == 422
    fractional = place(
        client,
        ada["token"],
        round_id=round_id,
        bet_type="A",
        units=1.5,
        idempotency_key="fractional-units",
    )
    assert fractional.status_code == 422
    zero = place(
        client,
        ada["token"],
        round_id=round_id,
        bet_type="A",
        units=0,
        idempotency_key="zero-units-key",
    )
    assert zero.status_code == 422
    variety_magic = place(
        client,
        ada["token"],
        round_id=round_id,
        bet_type="A",
        units=1,
        magic_number=3,
        idempotency_key="variety-magic-key",
    )
    assert variety_magic.status_code == 422
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 1000
    assert client.get("/api/me/bets", headers=auth(ada["token"])).json()["bets"] == []


def test_idempotency_replays_the_receipt_and_conflicts_on_a_different_body(client):
    ada = register(client)
    round_id = current(client)["id"]
    body = {"round_id": round_id, "bet_type": "A", "units": 2, "idempotency_key": "same-key-001"}
    first = place(client, ada["token"], **body)
    second = place(client, ada["token"], **body)
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["idempotent_replay"] is True
    assert second.json()["stake_amount"] == 2
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 998
    conflict = place(
        client,
        ada["token"],
        round_id=round_id,
        bet_type="A",
        units=3,
        idempotency_key="same-key-001",
    )
    assert conflict.status_code == 409
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 998


def test_bet_at_or_after_lock_does_not_change_the_balance(client):
    ada = register(client)
    opened = current(client)
    accepted = place(
        client,
        ada["token"],
        round_id=opened["id"],
        bet_type="A",
        units=1,
        idempotency_key="before-lock-key",
    )
    assert accepted.status_code == 201
    client.app.state.clock.advance(client.app.state.settings.betting_seconds)
    assert current(client)["status"] == "OPEN"
    late = place(
        client,
        ada["token"],
        round_id=opened["id"],
        bet_type="B",
        units=1,
        magic_number=4,
        idempotency_key="exactly-at-lock",
    )
    assert late.status_code == 400
    assert "closed" in late.json()["detail"].lower()
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 999
    locked = lock(client)
    assert locked["status"] == "LOCKED"
    after = place(
        client,
        ada["token"],
        round_id=opened["id"],
        bet_type="C",
        units=1,
        supermagic_number=1,
        normal_magic_number=2,
        idempotency_key="after-lock-key",
    )
    assert after.status_code == 400
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 999
    bets = client.get("/api/me/bets", headers=auth(ada["token"])).json()["bets"]
    assert [bet["bet_type"] for bet in bets] == ["A"]


def test_settlement_is_shared_exact_and_not_repeated(client, monkeypatch):
    monkeypatch.setattr("app.services.game.generate_dice", lambda: [1, 2, 3, 4, 5, 6])
    ada = register(client, "ada")
    bea = register(client, "bea")
    opened = current(client)
    assert place(
        client,
        ada["token"],
        round_id=opened["id"],
        bet_type="A",
        units=1,
        idempotency_key="ada-variety-a",
    ).status_code == 201
    assert place(
        client,
        ada["token"],
        round_id=opened["id"],
        bet_type="B",
        units=1,
        magic_number=1,
        idempotency_key="ada-magic-four",
    ).status_code == 201
    assert place(
        client,
        ada["token"],
        round_id=opened["id"],
        bet_type="C",
        units=1,
        supermagic_number=1,
        normal_magic_number=2,
        idempotency_key="ada-magic-pair",
    ).status_code == 201
    assert place(
        client,
        bea["token"],
        round_id=opened["id"],
        bet_type="A",
        units=10,
        idempotency_key="bea-variety-10",
    ).status_code == 201
    locked = lock(client)
    dealer = login(client, "dealer", "dealer-demo")
    player_roll = client.post(f"/api/dealer/rounds/{locked['id']}/roll", headers=auth(ada["token"]))
    assert player_roll.status_code == 403
    stranger = client.post(f"/api/dealer/rounds/{locked['id']}/roll")
    assert stranger.status_code == 401
    rolled = client.post(f"/api/dealer/rounds/{locked['id']}/roll", headers=auth(dealer["token"]))
    assert rolled.status_code == 200, rolled.text
    assert rolled.json()["dice"] == [1, 2, 3, 4, 5, 6]
    again = client.post(f"/api/dealer/rounds/{locked['id']}/roll", headers=auth(dealer["token"]))
    assert again.status_code == 409
    assert client.get(f"/api/rounds/{locked['id']}").json()["dice"] == [1, 2, 3, 4, 5, 6]
    ada_bets = client.get("/api/me/bets", headers=auth(ada["token"])).json()["bets"]
    by_type = {bet["bet_type"]: bet for bet in ada_bets}
    assert by_type["A"]["tier"] == "ordinary"
    assert by_type["A"]["gross_payout"] == 2
    assert by_type["A"]["net"] == 1
    assert by_type["B"]["tier"] == "jackpot"
    assert by_type["B"]["gross_payout"] == 64
    assert by_type["B"]["net"] == 61
    assert by_type["C"]["tier"] == "loss"
    assert by_type["C"]["gross_payout"] == 0
    assert by_type["C"]["net"] == -1
    # Stake 5, gross 66. Balance 1000 - 5 + 66.
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 1061
    bea_bet = client.get("/api/me/bets", headers=auth(bea["token"])).json()["bets"][0]
    assert bea_bet["stake_amount"] == 10
    assert bea_bet["gross_payout"] == 20
    assert bea_bet["net"] == 10
    balance = client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"]
    client.app.state.game.settle(locked["id"])
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == balance
    bea_view = client.get(f"/api/rounds/{locked['id']}", headers=auth(bea["token"]))
    assert bea_view.json()["dice"] == ada_bets[0]["dice"]


def test_restart_settles_the_committed_dice_without_a_second_roll(client, monkeypatch):
    monkeypatch.setattr("app.services.game.generate_dice", lambda: [2, 2, 2, 2, 2, 5])
    ada = register(client)
    opened = current(client)
    placed = place(
        client,
        ada["token"],
        round_id=opened["id"],
        bet_type="C",
        units=1,
        supermagic_number=2,
        normal_magic_number=5,
        idempotency_key="pair-jackpot",
    )
    assert placed.status_code == 201
    lock(client)
    dice = client.app.state.game.commit_dice(opened["id"], "user:1")
    assert dice == [2, 2, 2, 2, 2, 5]

    def explode():
        raise AssertionError("dice were generated again")

    monkeypatch.setattr("app.services.game.generate_dice", explode)
    assert client.get("/api/me/bets", headers=auth(ada["token"])).json()["bets"][0]["status"] == "ACCEPTED"
    recovered = Game(
        client.app.state.settings,
        client.app.state.session_factory,
        client.app.state.clock,
        session_secret="test-secret",
        testing=True,
    ).recover()
    assert recovered
    seen = client.get(f"/api/rounds/{opened['id']}").json()
    assert seen["dice"] == [2, 2, 2, 2, 2, 5]
    assert seen["status"] == "SETTLED"
    bet = client.get("/api/me/bets", headers=auth(ada["token"])).json()["bets"][0]
    assert bet["tier"] == "jackpot"
    assert bet["gross_payout"] == 60
    assert bet["net"] == 59
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 1059
    client.app.state.game.settle(opened["id"])
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 1059
    client.app.state.clock.advance(5)
    client.app.state.game.tick()
    nxt = current(client)
    assert nxt["id"] != opened["id"]
    assert nxt["status"] == "OPEN"
    history = client.get("/api/rounds/history").json()["rounds"]
    assert history[0]["id"] == opened["id"]
    assert history[0]["dice"] == [2, 2, 2, 2, 2, 5]


def test_committed_dice_cannot_be_rewritten(client, monkeypatch):
    monkeypatch.setattr("app.services.game.generate_dice", lambda: [3, 3, 3, 3, 3, 3])
    lock(client)
    dealer = login(client, "dealer", "dealer-demo")
    rolled = client.post(
        f"/api/dealer/rounds/{current(client)['id']}/roll",
        headers=auth(dealer["token"]),
    )
    assert rolled.status_code == 200
    session = client.app.state.session_factory()
    try:
        row = session.query(Round).filter(Round.die_1.is_not(None)).one()
        original = [row.die_1, row.die_2, row.die_3, row.die_4, row.die_5, row.die_6]
        row.die_1 = 1 if row.die_1 != 1 else 2
        with pytest.raises(SQLAlchemyError):
            session.commit()
        session.rollback()
        session.refresh(row)
        assert [row.die_1, row.die_2, row.die_3, row.die_4, row.die_5, row.die_6] == original
    finally:
        session.close()


def test_database_rejects_duplicate_magic_numbers(client):
    session = client.app.state.session_factory()
    try:
        user = session.query(User).filter(User.username == "dealer").one()
        rnd = session.query(Round).filter(Round.current_marker == 1).one()
        session.add(
            Bet(
                user_id=user.id,
                round_id=rnd.id,
                bet_type="C",
                units=1,
                stake_amount=1,
                magic_number=None,
                supermagic_number=2,
                normal_magic_number=2,
                rules_version="1.0",
                status="ACCEPTED",
                created_at=client.app.state.clock.now(),
                idempotency_key="bad-magic-pair",
            )
        )
        with pytest.raises(SQLAlchemyError):
            session.commit()
        session.rollback()
    finally:
        session.close()


def test_exposure_limit_rejects_before_any_balance_change(tmp_path):
    app = make_app(tmp_path, max_worst_case_loss=8)
    with TestClient(app) as client:
        ada = register(client)
        opened = current(client)
        rejected = place(
            client,
            ada["token"],
            round_id=opened["id"],
            bet_type="A",
            units=1,
            idempotency_key="over-limit-key",
        )
        assert rejected.status_code == 400
        assert "exposure" in rejected.json()["detail"].lower()
        assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 1000
        assert client.get("/api/me/bets", headers=auth(ada["token"])).json()["bets"] == []


def test_insufficient_balance_and_personal_stake_cap(tmp_path):
    app = make_app(tmp_path, initial_balance=4, max_user_stake_per_round=4)
    with TestClient(app) as client:
        ada = register(client)
        opened = current(client)
        poor = place(
            client,
            ada["token"],
            round_id=opened["id"],
            bet_type="A",
            units=5,
            idempotency_key="too-poor-for-five",
        )
        assert poor.status_code == 400
        assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 4
        accepted = place(
            client,
            ada["token"],
            round_id=opened["id"],
            bet_type="A",
            units=2,
            idempotency_key="within-cap",
        )
        assert accepted.status_code == 201
        capped = place(
            client,
            ada["token"],
            round_id=opened["id"],
            bet_type="C",
            units=5,
            supermagic_number=1,
            normal_magic_number=6,
            idempotency_key="over-personal-cap",
        )
        assert capped.status_code == 400
        fitting = place(
            client,
            ada["token"],
            round_id=opened["id"],
            bet_type="C",
            units=2,
            supermagic_number=1,
            normal_magic_number=6,
            idempotency_key="fills-personal-cap",
        )
        assert fitting.status_code == 201
        assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 0


def test_concurrent_bets_cannot_overdraw(tmp_path):
    app = make_app(tmp_path, initial_balance=5)
    with TestClient(app) as client:
        ada = register(client)
        opened = current(client)
        barrier = threading.Barrier(2)
        results = []

        def attempt(key, bet_type, extra):
            barrier.wait()
            body = {
                "round_id": opened["id"],
                "bet_type": bet_type,
                "units": 5,
                "idempotency_key": key,
                **extra,
            }
            try:
                client.app.state.game.place_bet(ada["user"]["id"], BetRequest(**body))
                results.append(201)
            except GameError as exc:
                results.append(exc.status_code)

        threads = [
            threading.Thread(target=attempt, args=("thread-a", "A", {})),
            threading.Thread(
                target=attempt,
                args=("thread-c", "C", {"supermagic_number": 2, "normal_magic_number": 5}),
            ),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert sorted(results) == [201, 400]
        assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 0
        assert len(client.get("/api/me/bets", headers=auth(ada["token"])).json()["bets"]) == 1


def test_whole_round_refund_is_admin_only_and_stops_after_the_roll(client, monkeypatch):
    ada = register(client)
    opened = current(client)
    place(
        client,
        ada["token"],
        round_id=opened["id"],
        bet_type="A",
        units=4,
        idempotency_key="refund-me",
    )
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 996
    dealer = login(client, "dealer", "dealer-demo")
    admin = login(client, "admin", "admin-demo")
    denied_player = client.post(
        f"/api/admin/rounds/{opened['id']}/refund",
        headers=auth(ada["token"]),
        json={"reason": "exceptional outage"},
    )
    denied_dealer = client.post(
        f"/api/admin/rounds/{opened['id']}/refund",
        headers=auth(dealer["token"]),
        json={"reason": "exceptional outage"},
    )
    assert denied_player.status_code == 403
    assert denied_dealer.status_code == 403
    refunded = client.post(
        f"/api/admin/rounds/{opened['id']}/refund",
        headers=auth(admin["token"]),
        json={"reason": "exceptional outage"},
    )
    assert refunded.status_code == 200, refunded.text
    assert refunded.json()["id"] != opened["id"]
    assert refunded.json()["status"] == "OPEN"
    assert client.get("/api/me/wallet", headers=auth(ada["token"])).json()["balance"] == 1000
    old = client.get("/api/me/bets", headers=auth(ada["token"])).json()["bets"][0]
    assert old["status"] == "REFUNDED"
    assert old["tier"] == "refund"
    history = client.get("/api/rounds/history").json()["rounds"]
    assert history[0]["id"] == opened["id"]
    assert history[0]["status"] == "CANCELLED"
    assert history[0]["dice"] is None
    monkeypatch.setattr("app.services.game.generate_dice", lambda: [1, 1, 1, 1, 1, 1])
    live = current(client)
    lock(client)
    dealer_roll = client.post(f"/api/dealer/rounds/{live['id']}/roll", headers=auth(dealer["token"]))
    assert dealer_roll.status_code == 200
    too_late = client.post(
        f"/api/admin/rounds/{live['id']}/refund",
        headers=auth(admin["token"]),
        json={"reason": "cannot cancel a committed result"},
    )
    assert too_late.status_code == 409
    assert client.get(f"/api/rounds/{live['id']}").json()["dice"] == [1, 1, 1, 1, 1, 1]


def test_dealer_snapshot_hides_from_players_and_websocket_replays_the_table(client):
    ada = register(client)
    assert client.get("/api/dealer/snapshot", headers=auth(ada["token"])).status_code == 403
    dealer = login(client, "dealer", "dealer-demo")
    snapshot = client.get("/api/dealer/snapshot", headers=auth(dealer["token"]))
    assert snapshot.status_code == 200
    body = snapshot.json()
    assert body["exposure"]["limit"] == 100_000
    assert body["exposure"]["worst_case_loss"] == 0
    assert "die_1" not in body["round"]
    with client.websocket_connect(f"/ws/table?token={ada['token']}") as socket:
        hello = socket.receive_json()
        table = socket.receive_json()
        wallet = socket.receive_json()
        bets = socket.receive_json()
    assert hello["user"]["username"] == "ada"
    assert table["type"] == "round"
    assert table["round"]["id"] == current(client)["id"]
    assert wallet == {"type": "wallet", "balance": 1000}
    assert bets["type"] == "bets"
