Six Dice — Online Casino Game Specification
Version: 1.0
Purpose: Implementation brief for an AI coding agent or software developer.
Working title: Six Dice (replaceable).
Scope: One shared six-dice game with three simultaneous betting options and a server-controlled round.
1. Product overview
Build an online, multiplayer dice table. In each round, players bet on the outcome of six independent, fair, six-sided dice. All accepted bets in a round are settled against the same six dice, not separate rolls.

The casino offers three distinct bets, with different payouts and customizable magic numbers. Every bet has the same mathematical return to player (RTP) of 485/486, or approximately 99.7942387%; the house edge is 1/486, or approximately 0.2057613%.

The first playable version should use non-transferable, non-redeemable demo credits (displayed as dollar-equivalent denominations). Do not implement deposits, withdrawals, payment processing, credit redemption, or real-money operation by default. The rules and calculation engine must be currency-independent. Any future real-money version requires a separate release gate covering jurisdiction-specific review, licensing, player eligibility, identity/location checks, responsible gambling, independent game/RNG verification, payment security, and operational controls.
Non-negotiable game rules
- Exactly six standard six-sided dice are rolled once per round. Each die is independently uniform on {1, 2, 3, 4, 5, 6}.
- Count distinct face values, not their sum.
- All jackpots replace the ordinary payout; they are never added to it.
- Payouts in this document are gross, inclusive of the initial wager. A losing bet returns zero.
- All magic numbers must be selected and locked before betting closes.
- Players may place any permitted combination of bets in a round.
- Players cannot roll the dice or change an outcome. Only an authorized dealer or the server's automatic dealer can initiate the roll, after bets are locked.
- The casino cannot change odds, void individual bets, or selectively resample outcomes based on liability. Rules are versioned and fixed for each round.
2. Betting options
For the display, use short working labels: Variety, Magic Four, and Magic Pair.
Rule	Variety (A)	Magic Four (B)	Magic Pair (C)
Base stake	$1	$3	$1
Ordinary gross payout	$2	$6	$50
Jackpot gross payout	$10	$64	$60
Player inputs	None	One magic number	A supermagic number and a normal magic number
Ordinary condition	Exactly 2, 3, 5 or 6 distinct values	Exactly 4 distinct values including the selected magic number	Exactly 2 distinct values, regardless of selections
Jackpot condition	All six dice show the same value	All six dice show different values	Exactly five dice show the supermagic number and one shows the normal magic number
Losing condition	Exactly 4 distinct values	Every other result	Any result with other than exactly 2 distinct values
House edge	0.2057613%	0.2057613%	0.2057613%
A. Variety
Base stake: $1.
1. If all six dice are identical (N = 1), return $10.
2. Otherwise, if N is 2, 3, 5 or 6, return $2.
3. If N = 4, return $0.
Examples:
- [4,4,4,4,4,4] → jackpot, $10.
- [1,2,3,4,5,6] → ordinary win, $2.
- [1,1,2,3,4,4] → loss, $0 (four distinct values).
B. Magic Four
Base stake: $3. Before placing the bet, select exactly one magic number from 1 through 6.
1. If N = 6, return $64. Every magic number is necessarily present.
2. Otherwise, if N = 4 and at least one die shows the chosen magic number, return $6.
3. Otherwise, return $0.
Examples for magic number 5:
- [1,2,3,4,5,6] → jackpot, $64.
- [1,1,3,4,5,5] → ordinary win, $6.
- [1,1,2,3,4,4] → loss, $0 (four values, but none is 5).
- [5,5,5,5,5,5] → loss, $0.
C. Magic Pair
Base stake: $1. Choose two different values from 1 through 6, with different roles:
- Supermagic number: must occur five times for the jackpot.
- Normal magic number: must occur once for the jackpot.
1. If the supermagic appears exactly five times and the normal magic appears exactly once, return $60.
2. Otherwise, if N = 2, return $50, irrespective of which numbers appear or their multiplicity.
3. Otherwise, return $0.
Examples for supermagic 2 and normal magic 5:
- [2,2,2,2,2,5] in any order → jackpot, $60.
- [2,5,5,5,5,5] → ordinary win, $50 (roles reversed).
- [2,2,2,5,5,5] → ordinary win, $50 (wrong split).
- [1,1,1,1,1,6] → ordinary win, $50 (neither magic number required for ordinary wins).
- [2,2,2,2,2,2] → loss, $0.
- [1,2,3,4,5,6] → loss, $0.
Stake multiples
For the initial version, allow an integer number of base units, subject to configurable per-user and per-table limits. A player may select e.g. 1, 2, 5 or 10 units. A stake of 10 units costs $10 in A, $30 in B, or $10 in C. Multiply the corresponding gross payout by the number of units. Do not round per dollar; in particular, the B jackpot is exactly $64 per $3 unit.

Store balances, stakes, and payouts using integer credits (or integer minor currency units in a separate approved currency integration), not binary floating point. Do not accept fractional units or a negative/zero quantity. Show gross payout and net profit distinctly.
3. Verified probability and house edge
There are 6^6 = 46,656 equally probable ordered outcomes.
Number of distinct values N	Outcomes	Probability
1	6	0.0128601%
2	930	1.9933128%
3	10,800	23.1481481%
4	23,400	50.1543210%
5	10,800	23.1481481%
6	720	1.5432099%
Total	46,656	100%
General counting formula: count(N = k) = choose(6,k) × k! × S(6,k), where S is a Stirling number of the second kind.
Exact outcome counts for each base wager
Bet	Ordinary win	Jackpot	Loss	Stake	Sum of gross payouts across all outcomes
A	23,250	6	23,400	$1	46,560
B	15,600	720	30,336	$3	139,680
C	924	6	45,726	$1	46,560
- A: (23,250 × 2 + 6 × 10) / (46,656 × 1) = 485/486.
- B: (15,600 × 6 + 720 × 64) / (46,656 × 3) = 485/486. Four distinct values contain a predetermined magic number with probability 4/6, so 23,400 × 4/6 = 15,600 outcomes.
- C: (924 × 50 + 6 × 60) / (46,656 × 1) = 485/486. With distinct specified supermagic and normal magic numbers, there are exactly six choices for the lone normal-magic die's position.
Bet	Ordinary win	Jackpot	Any win
A	49.832819%	0.012860% (1 in 7,776)	49.845679%
B	33.436214%	1.543210% (1 in 64.8)	34.979424%
C	1.980453%	0.012860% (1 in 7,776)	1.993313%
The expected player net loss is stake / 486. These are theoretical long-run averages; the house can lose in an individual round or over many rounds. Magic-number choices do not alter individual bet probabilities.
4. Shared table and round lifecycle
Use a single synchronized table in the MVP. Each round has the following authoritative state machine:
1. OPEN: Start the betting window, default 15 seconds; show round ID and countdown. Accept valid bets with sufficient balance while the server time is strictly before the lock timestamp.
2. LOCKED: Atomically close betting. Reject all new bets, edits, or cancellations. Capture the accepted bet set.
3. ROLLING: An authorized dealer triggers the outcome once. The backend generates six independent uniform faces using a cryptographically secure RNG. Dice animation is display-only. Use the same result for every client.
4. SETTLED: Record the immutable dice result, settle all accepted bets exactly once, credit winnings, and publish outcomes. Display individual bet results and the new balance.
5. COMPLETE: Keep the result visible briefly (default 5 seconds), then open the next round.
Use server-generated timestamps and a server clock. Client countdowns are advisory and cannot extend the lock deadline. A disconnected player retains their accepted bets and can recover results on reconnection. If the server restarts, recover from persisted round state rather than rolling again. If an exceptional system failure requires cancelling a round, apply a documented, auditable whole-round refund procedure; do not allow a dealer to cancel a committed result or selectively void losing/winning bets.
Dealer control
The user's design requires trusted employees to control the rolls. Implement a dealer role, separate from players and ordinary admins, that can initiate a roll strictly after locking. The dealer does not choose, input, preview, reject, or reroll digital outcomes. An automatic authorized server dealer is suitable for an unattended demo table. Record the dealer ID (or automated actor) and timestamps for every state transition.

For a later live physical-dice mode, use a separate design with independent outcome capture, authenticated dealer operation and audit/verification procedures. Manual entry and video streaming are not part of the MVP; do not expose a manual result override in the digital game.
5. Player-facing interface
Create a polished, responsive single-table application with a visually distinct dark casino-table aesthetic, clear die faces, readable odds and high contrast. The crucial elements are interaction clarity and trust, not decorative effects.
Main table
- Header: game name, demo-credit balance, current round number, game rules link.
- Center: six large dice, live status (betting open, closed, rolling or settled), and synchronized countdown.
- Betting area: three cards showing each bet's base stake, winning conditions, gross ordinary/jackpot payouts, wager quantity, and controls.
- B: a single six-face magic-number selector.
- C: two separately labeled six-face selectors (Supermagic: ×5; Normal magic: ×1). Prevent identical choices. Clearly show that ordinary $50 payouts need only two distinct values.
- Bet confirmation: show total cost, possible gross returns and the chosen magic number(s). An accepted bet deducts credits once and displays a receipt; rejection displays the reason without debiting credits.
- Results: highlight payout tier (loss, ordinary, jackpot), returned amount, net change and balance. Show distinct count and the actual rolled values. Celebrate jackpots without implying that they are due or controllable.
- History: recent shared rolls and the player's own bets. Show actual outcomes without fabricated activity, teaser rolls, or misleading patterns.
- Rules and odds: permanently accessible; show the theoretical house edge, probability table and gross-versus-net explanation. Make demo-credit status explicit.
Dealer interface
- Display round state, committed result after generation, previous rounds, accepted total stake, and aggregate payout exposure.
- Provide only permitted controls for the state. Never expose controls to edit individual die faces, paytables mid-round, or target particular players.
- Use role-based access controls verified on the server, not just hidden UI buttons.
Mobile/accessibility
- Fit the dice grid and controls on small screens; allow a vertically stacked layout.
- Use text labels alongside colors, keyboard-accessible number selectors and buttons, clear loading/disabled states, reduced-motion option, and sufficient contrast.
- No autoplay wagering, misleading near-miss messages, false urgency, or promises of winning.
6. Suggested technical architecture (replaceable)
- Frontend: React + TypeScript (Vite or Next.js).
- Backend: FastAPI (Python) with REST endpoints and WebSocket broadcasts for shared round events.
- Database: PostgreSQL with transactions, unique constraints and row-level locking; use a simple local setup for the demo.
- Authentication: account/session mechanism with secure cookies or appropriately secured tokens. Dealer and administrator privileges require explicit assignment and stronger authentication.
- Deployment: frontend, API, database; keep database credentials, signing keys, and any RNG-related secrets server-side. HTTPS for a publicly accessible app.
- Keep the payout engine as a pure, independently tested module. Never accept a client-supplied payout or dice result. Use a single canonical rules version, not three independently implemented logic paths.
Data model (minimum)
- users: id, role, status, created_at.
- wallets: user_id, integer_balance (demo credits), updated_at.
- rounds: id, rules_version, status, opens_at, locks_at, generated_at, settled_at, dice[6] (null before generation), dealer_id.
- bets: id, user_id, round_id, bet_type (A/B/C), units, stake_amount, magic_number (nullable), supermagic_number (nullable), normal_magic_number (nullable), rules_version, status, gross_payout (null before settlement), created_at, settled_at, idempotency_key.
- ledger_entries: id, user_id, bet_id (nullable for demo provisioning), round_id, type (DEMO_GRANT, STAKE, PAYOUT, REFUND), signed_integer_amount, created_at, unique_reference.
- audit_events: actor, action, entity_id, timestamp, metadata.
Add database constraints for valid wager amounts, distinct magic values, valid face ranges, one committed result per round, unique idempotency keys scoped appropriately per user, and at most one debit/payout/refund of the applicable type per bet.
API contract (illustrative)
Method / route	Purpose
GET /api/rules	Current rules version, stakes, payouts, probabilities
GET /api/rounds/current	Current shared round and server timestamps
POST /api/bets	Place a bet atomically
GET /api/me/wallet	Read one's own balance
GET /api/me/bets	Read one's own wager history
GET /api/rounds/{id}	Retrieve the committed round result and status
GET /api/rounds/history	Read recent completed public results
POST /api/dealer/rounds/{id}/roll	Authenticated, state-checked trigger for one roll
WebSocket /ws/table	Public round events; send personal balances/bets over authenticated user-specific channels
Example POST /api/bets request:
{
  "round_id": "round_123",
  "bet_type": "C",
  "units": 1,
  "supermagic_number": 2,
  "normal_magic_number": 5,
  "idempotency_key": "client-generated-unique-key"
}
Client may not set stake amount, payout, result, user ID, or rules version. Derive stake and the rules version from the server-side round configuration. Reject unknown or inappropriate magic fields by bet type. Return the original receipt on an identical retried idempotent request; reject a conflicting payload reusing the key.
Settlement pseudocode
from collections import Counter
from secrets import randbelow

BASE_STAKE = {"A": 1, "B": 3, "C": 1}

def generate_dice():
    # Server-side only, once per locked round.
    return [1 + randbelow(6) for _ in range(6)]

def gross_base_payout(bet_type, dice, *, magic=None,
                      supermagic=None, normal_magic=None):
    # Preconditions: dice validated; bet parameters validated at placement.
    counts = Counter(dice)
    n = len(counts)

    if bet_type == "A":
        if n == 1:
            return 10
        return 0 if n == 4 else 2

    if bet_type == "B":
        if n == 6:
            return 64
        if n == 4 and magic in counts:
            return 6
        return 0

    if bet_type == "C":
        if counts.get(supermagic, 0) == 5 and counts.get(normal_magic, 0) == 1:
            return 60
        return 50 if n == 2 else 0

    raise ValueError("Unknown bet type")

# gross_payout = units * gross_base_payout(...)
# player_net = gross_payout - units * BASE_STAKE[bet_type]
Place a bet in one database transaction: lock/check round and wallet, verify state and time, validate parameters and exposure limit, validate sufficient balance, insert the bet and unique stake ledger entry, decrement balance, commit. Publish only committed state. Use a consistent lock order and idempotency to handle retries and simultaneous requests.

Commit the result once on the server, then settle each bet with a transactional payout ledger entry and status update. Unique references and row locks prevent double settlement. Support recovery of incomplete settlement using the same committed result. Keep wallet balances consistent with the ledger; run reconciliation checks.
7. Casino exposure and hedging
Shared dice allow partial hedging, not guaranteed profit. The third bet loses when six distinct values occur, which partially offsets A's ordinary payout and B's jackpot on that outcome. Conversely, both A and C pay when exactly two distinct values occur.

Example with one base unit of each bet, total stakes = $5:
- Six distinct values: A pays $2, B pays $64, C pays $0. Total payout $66; house net = -$61.
- All identical: A pays $10, B and C pay $0. House net = -$5.
- Two distinct values, C ordinary: A pays $2, B pays $0, C pays $50. House net = -$47.
- Two distinct values, C jackpot: A pays $2, B pays $0, C pays $60. House net = -$57.
- Four distinct values: A and C pay $0. B pays $6 if the selected magic number is present, else $0. House net is -$1 or +$5.
- Three or five distinct values: A pays $2, B and C pay $0. House net = +$3.
For these three base wagers combined, expected house net is $5/486, but the worst-case house net is -$61.

Implement a server-side exposure monitor for shared rounds if accepting substantial wagers, even in demo mode. For every possible roll, calculate sum of gross payouts over the accepted bet set; subtract from total stakes to get the house's outcome-specific net. Determine worst-case liability across all possible outcomes, including a candidate bet, and enforce configured limits before acceptance, without ever modifying the outcome distribution or previously accepted bets.

An efficient exact method is to aggregate by the six-face frequency vector (c1,...,c6), sum ci = 6. There are choose(11,5) = 462 such vectors; payout depends only on these counts, not die ordering. To compute expected payout, weight each vector by 6!/(c1!⋯c6!), not equally. The real-money risk controls, limit values, bankroll planning and exposure policy are separate deployment decisions; this mathematical example is not a guarantee of profitability.
8. Testing and acceptance criteria
Rules unit tests
Test all examples in Section 2. Additionally:
- A with N = 1, 2, 3, 4, 5, 6 gives 10, 2, 2, 0, 2, 2.
- B ordinary result with magic absent must lose; magic present must win; all six distinct must jackpot for every possible magic selection; N = 1 always loses.
- C: all 30 ordered distinct magic-number combinations must work. The jackpot is independent of die order, but not of reversing the supermagic and normal magic roles. Exactly two distinct values with no chosen magic numbers still yield the ordinary payout.
- Reject duplicate C magic numbers, missing required selections, out-of-range/non-integer numbers, invalid bet types, non-positive/non-integer quantities, insufficient balances, and client-supplied outcome or payout data.
- Ten units of B: stake 30, ordinary payout 60, jackpot 640; no rounding.
- Check that a jackpot does not also pay the ordinary payout.
Exhaustive mathematical tests
Enumerate all 46,656 ordered dice results using itertools.product(range(1,7), repeat=6), and:
1. Assert the exact distinct-value distribution in Section 3.
2. For A, all six B magic choices, and all thirty ordered C magic pairs, assert the normal/jackpot/loss counts and total gross payout in Section 3.
3. Verify exact return to player using integer equality: sum_gross * 486 == total_outcomes * base_stake * 485.
4. Compare the frequency-vector exposure method with the ordered-outcome brute force result for representative mixed bet sets.
Integration and security tests
- Two clients see the identical round ID, six dice and final result.
- A wager accepted before lock is settled once; a wager at or after lock is rejected and does not change balance.
- Concurrent bets never overdraw balances or bypass table limits. Duplicate requests and duplicate settlement jobs do not duplicate debits or credits.
- Unauthorized callers cannot roll, edit results, advance dealer-only states, or read another player's private history.
- Reconnect after a roll returns the authoritative result. Server restart during LOCKED or SETTLED recovers consistently; restart during settlement never produces a second roll.
- Casino exposure limits reject over-limit candidates before any balance change.
- Loss, ordinary and jackpot visuals match the server receipt. Gross payouts and net changes are clearly distinguished.
- Statistical RNG testing is supplementary to using a vetted uniform CSPRNG. Exhaustive enumeration validates paytables, not the randomness of the generator.
- Initial demo account balances are granted explicitly and cannot be exchanged for anything of value.
Definition of done
A playable web application supports multiple users on one shared table, all three wager types, magic-number selection, dealer-controlled secure rounds, an accurate transactional demo ledger, persistent round and wager history, a visible rules/odds page, and automated deterministic tests. No real-money integrations are enabled. All implementation assumptions in this spec that are not core rules may be changed with explicit documentation; payout semantics and the exact mathematics may not change accidentally.