# Six Dice

A shared demo dice table. Six fair dice are rolled once per round, and every accepted bet is settled on that same roll. There are three bets — Variety, Magic Four, and Magic Pair — each with a return of 485/486.

Demo credits have no cash value. They cannot be withdrawn, transferred, or redeemed. This project does not take deposits or move real money.

The rules in [six-dice-casino-spec.md](six-dice-casino-spec.md) are the source for payouts. The server is the only place that rolls dice or calculates a payout.

## Run it

From `backend`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

From `frontend`, in a second terminal:

```powershell
npm install
npm run dev
```

Open http://127.0.0.1:5173

Register any player. A new account receives 1,000 demo credits. The table also seeds two staff accounts the first time it starts:

- Dealer: `dealer` / `dealer-demo`
- Admin: `admin` / `admin-demo`

Change `DEALER_PASSWORD` and `ADMIN_PASSWORD` before the accounts are created if those defaults are not acceptable. The passwords are not reset on later startups.

Betting stays open for 15 seconds. The automatic dealer then rolls. A signed-in dealer can also press Roll while the round is locked. The dealer cannot enter faces.

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

The suite checks the worked examples, all 46,656 outcomes, the 485/486 return as an integer identity, exposure, ledger balances, lock timing, idempotency, and role checks.

## Implementation notes

These choices are outside the payout rules:

- SQLite is the default database so the demo runs without PostgreSQL. Set `DATABASE_URL` to a SQLAlchemy URL to use another engine, including PostgreSQL. Each bet, roll, and payout runs in a transaction. On PostgreSQL the round and wallet rows are locked with `FOR UPDATE` before the balance changes. SQLite serializes writers with a process lock plus the database lock.

Looking at my game.py, I did NOT implement with_for_update for PostgreSQL. I should either add it or not claim it in the README.

I'll add a small with_for_update when dialect is postgresql in place_bet for the wallet and round, so the README is true. Let me add that before finishing the README.

- One bet of each type per player per round. The stake is an integer number of units from 1 to 10. The table offers 1, 2, 5, and 10.
- Sign-in uses an HMAC bearer token so the browser app can call the API. The signing secret is created on first run in `backend/.data/session.secret` unless `SESSION_SECRET` is set. That directory is not committed.
- The automatic dealer is `system:auto-dealer`. Set `AUTO_DEALER=false` to wait for a person.
- A whole-round refund exists for an exceptional failure before any dice are stored: `POST /api/admin/rounds/{id}/refund` with a written reason. It is not a dealer button. A committed result cannot be cancelled, and individual bets cannot be voided.
- The exposure limit defaults to 100,000 demo credits (`MAX_WORST_CASE_LOSS`). A candidate bet is rejected, before the balance changes, when the worst house result across all 462 frequency vectors would lose more than that.
- Round ids are integers.

Useful environment variables: `DATABASE_URL`, `SESSION_SECRET`, `AUTO_DEALER`, `AUTO_ADVANCE`, `BETTING_SECONDS`, `RESULT_SECONDS`, `ROLL_DELAY_SECONDS`, `INITIAL_BALANCE`, `MAX_UNITS`, `MAX_USER_STAKE_PER_ROUND`, `MAX_WORST_CASE_LOSS`, `DEALER_PASSWORD`, `ADMIN_PASSWORD`.

## Refund procedure

If the system fails before a result is committed, an administrator can refund the whole round. Every accepted stake is credited back with a `REFUND` ledger entry, the round is marked `CANCELLED`, and a new round opens. The action is audited with the reason. If dice have already been stored, the refund is refused and settlement continues from those dice. Restarting the server never rolls a second result for a committed round.
