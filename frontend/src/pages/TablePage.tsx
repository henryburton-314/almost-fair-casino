import { useEffect, useMemo, useState } from "react";
import { ApiError, api, credits, signedCredits } from "../api";
import { AuthPanel } from "../components/AuthPanel";
import { DiceRow, Die } from "../components/Dice";
import { statusLabel } from "../components/Header";
import { useSession } from "../session";
import type { BetCode, BetRecord, HistoryRound, RoundState, Rules, RulesBet } from "../types";

const RANK: Record<string, number> = {
  OPEN: 1,
  LOCKED: 2,
  ROLLING: 3,
  SETTLED: 4,
  CANCELLED: 4,
  COMPLETE: 5,
};

function preferRound(previous: RoundState | null, next: RoundState): RoundState {
  if (!previous) return next;
  if (next.id !== previous.id) {
    return Date.parse(next.opens_at) >= Date.parse(previous.opens_at) ? next : previous;
  }
  if ((RANK[next.status] ?? 0) < (RANK[previous.status] ?? 0)) return previous;
  return next;
}

function countdown(round: RoundState, skew: number): number {
  return Date.parse(round.locks_at) - (Date.now() + skew);
}

function formatClock(milliseconds: number): string {
  const seconds = Math.max(0, Math.ceil(milliseconds / 1000));
  return `0:${String(seconds).padStart(2, "0")}`;
}

const TIER_LABEL = {
  loss: "Loss",
  ordinary: "Ordinary win",
  jackpot: "Jackpot paid",
  refund: "Refunded",
};

export function TablePage() {
  const { session, setBalance, reduceMotion } = useSession();
  const [rules, setRules] = useState<Rules | null>(null);
  const [round, setRound] = useState<RoundState | null>(null);
  const [history, setHistory] = useState<HistoryRound[]>([]);
  const [bets, setBets] = useState<BetRecord[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [offline, setOffline] = useState(false);
  const [units, setUnits] = useState<Record<BetCode, number>>({ A: 1, B: 1, C: 1 });
  const [magic, setMagic] = useState(1);
  const [supermagic, setSupermagic] = useState(1);
  const [normal, setNormal] = useState(2);
  const [pending, setPending] = useState<BetCode | null>(null);
  const [busy, setBusy] = useState(false);
  const [shownDice, setShownDice] = useState<number[] | null>(null);
  const [, setTick] = useState(0);

  useEffect(() => {
    api.rules().then(setRules).catch(() => setOffline(true));
  }, []);

  useEffect(() => {
    if (supermagic === normal) {
      const replacement = [1, 2, 3, 4, 5, 6].find((face) => face !== supermagic) ?? 2;
      setNormal(replacement);
    }
  }, [supermagic, normal]);

  useEffect(() => {
    const timer = window.setInterval(() => setTick((value) => value + 1), 250);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    let stopped = false;
    let socket: WebSocket | null = null;
    let delay = 500;
    let retry = 0;

    const pull = () => {
      api
        .currentRound()
        .then((next) => {
          if (!stopped) {
            setRound((previous) => preferRound(previous, next));
            setOffline(false);
          }
        })
        .catch(() => {
          if (!stopped) setOffline(true);
        });
      api
        .history()
        .then((next) => {
          if (!stopped) setHistory(next.rounds);
        })
        .catch(() => undefined);
      if (session) {
        api
          .myBets(session.token)
          .then((next) => {
            if (!stopped) setBets(next.bets);
          })
          .catch(() => undefined);
        api
          .wallet(session.token)
          .then((next) => {
            if (!stopped) setBalance(next.balance);
          })
          .catch(() => undefined);
      }
    };

    const connect = () => {
      if (stopped) return;
      const protocol = window.location.protocol === "https:" ? "wss" : "ws";
      const token = session ? `?token=${encodeURIComponent(session.token)}` : "";
      socket = new WebSocket(`${protocol}//${window.location.host}/ws/table${token}`);
      socket.onopen = () => {
        delay = 500;
      };
      socket.onmessage = (event) => {
        const message = JSON.parse(event.data) as {
          type: string;
          round?: RoundState;
          balance?: number;
          bet?: BetRecord;
          bets?: BetRecord[];
        };
        if (message.type === "round" && message.round) {
          setRound((previous) => preferRound(previous, message.round as RoundState));
          setOffline(false);
        }
        if (message.type === "wallet" && typeof message.balance === "number") setBalance(message.balance);
        if (message.type === "bet" && message.bet) {
          setBets((current) => {
            const without = current.filter((bet) => bet.id !== message.bet?.id);
            return [message.bet as BetRecord, ...without];
          });
        }
        if (message.type === "bets" && message.bets) setBets(message.bets);
      };
      socket.onclose = () => {
        if (stopped) return;
        retry = window.setTimeout(connect, delay);
        delay = Math.min(delay * 2, 5000);
      };
    };

    pull();
    connect();
    const poll = window.setInterval(pull, 2000);
    return () => {
      stopped = true;
      window.clearInterval(poll);
      window.clearTimeout(retry);
      socket?.close();
    };
  }, [session?.token, setBalance]);

  const diceKey = round?.dice?.join(",") ?? "";
  useEffect(() => {
    if (!round?.dice) {
      setShownDice(null);
      return;
    }
    if (reduceMotion) {
      setShownDice(round.dice);
      return;
    }
    setShownDice(null);
    const timer = window.setTimeout(() => setShownDice(round.dice), 700);
    return () => window.clearTimeout(timer);
  }, [round?.id, diceKey, reduceMotion]);

  const skew = round ? Date.parse(round.server_now) - Date.now() : 0;
  const remaining = round ? countdown(round, skew) : 0;
  const open = round?.status === "OPEN" && remaining > 0;
  const concealed = !shownDice;
  const roundBets = bets.filter((bet) => bet.round_id === round?.id);

  async function confirmBet() {
    if (!session || !round || !pending || !rules) return;
    const definition = rules.bets.find((bet) => bet.code === pending);
    if (!definition) return;
    setBusy(true);
    setError(null);
    const body: Record<string, unknown> = {
      round_id: round.id,
      bet_type: pending,
      units: units[pending],
      idempotency_key: crypto.randomUUID(),
    };
    if (pending === "B") body.magic_number = magic;
    if (pending === "C") {
      body.supermagic_number = supermagic;
      body.normal_magic_number = normal;
    }
    try {
      const receipt = await api.placeBet(session.token, body);
      if (typeof receipt.wallet_balance === "number") setBalance(receipt.wallet_balance);
      setBets((current) => [receipt, ...current.filter((bet) => bet.id !== receipt.id)]);
      setPending(null);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The bet could not be placed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page table-page">
      {offline && (
        <p className="form-error" role="status">
          The table is unreachable. Start the server and refresh.
        </p>
      )}
      <section className="felt" aria-label="Dice table">
        <div className="felt-top">
          <p className="status" role="status">
            {round ? statusLabel(concealed && round.dice ? "ROLLING" : round.status) : "Waiting for the table"}
          </p>
          <p className="countdown">{open ? formatClock(remaining) : round?.status === "OPEN" ? "Closed" : ""}</p>
        </div>
        <DiceRow dice={shownDice} concealed={concealed} />
        <p className="distinct">
          {shownDice && round?.distinct_values != null
            ? `${round.distinct_values} distinct values`
            : "One shared roll for every bet"}
        </p>
        <p className="pot">
            {round
            ? `${round.accepted_bet_count} accepted ${round.accepted_bet_count === 1 ? "bet" : "bets"} · $${credits(round.accepted_stake_total)} staked`
            : ""}
        </p>
        <div className="results" aria-live="polite">
          {shownDice &&
            roundBets
              .filter((bet) => bet.tier && bet.tier !== "refund")
              .map((bet) => (
                <p key={bet.id} className={`result-line ${bet.tier ?? ""}`}>
                  <span>{TIER_LABEL[bet.tier ?? "loss"]}</span>
                  <span>
                    {betName(rules, bet.bet_type)} · gross ${credits(bet.gross_payout ?? 0)} · net{" "}
                    {signedCredits(bet.net ?? 0)}
                  </span>
                </p>
              ))}
        </div>
      </section>

      <section id="betting" className="bet-grid" aria-label="Betting">
        {rules?.bets.map((definition) => (
          <BetCard
            key={definition.code}
            definition={definition}
            units={units[definition.code]}
            onUnits={(value) => setUnits((current) => ({ ...current, [definition.code]: value }))}
            magic={magic}
            supermagic={supermagic}
            normal={normal}
            onMagic={setMagic}
            onSupermagic={setSupermagic}
            onNormal={setNormal}
            disabled={!open || !session}
            already={roundBets.some((bet) => bet.bet_type === definition.code && bet.status !== "REFUNDED")}
            onReview={() => {
              setError(null);
              setPending(definition.code);
            }}
          />
        ))}
      </section>

      {!session && <AuthPanel />}
      {session && !open && <p className="fine center">Betting is closed until the next round opens.</p>}
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}

      <section className="split">
        <div className="panel">
          <h2>Recent rolls</h2>
          {history.length === 0 ? (
            <p>No rolls yet. Results appear after the first shared round settles.</p>
          ) : (
            <ul className="history-list">
              {history.map((item) => (
                <li key={item.id}>
                  <span>Round {item.id}</span>
                  <span>
                    {item.status === "CANCELLED" || item.distinct_values == null
                      ? "Cancelled, no roll"
                      : `${item.distinct_values} distinct`}
                  </span>
                  <span className="mini-dice">
                    {item.dice?.map((face, index) => (
                      <Die key={index} value={face} small />
                    ))}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="panel">
          <h2>Your bets</h2>
          {!session ? (
            <p>Sign in to bet with demo credits. Spectators can watch the shared roll.</p>
          ) : bets.length === 0 ? (
            <p>You have no bets yet.</p>
          ) : (
            <ul className="history-list">
              {bets.slice(0, 12).map((bet) => (
                <li key={bet.id}>
                  <span>
                    {betName(rules, bet.bet_type)} · {bet.units} {bet.units === 1 ? "unit" : "units"} · round {bet.round_id}
                  </span>
                  <span>
                    {bet.tier ? TIER_LABEL[bet.tier] : "Accepted"} · stake ${credits(bet.stake_amount)}
                    {bet.gross_payout != null ? ` · gross $${credits(bet.gross_payout)}` : ""}
                    {bet.net != null ? ` · net ${signedCredits(bet.net)}` : ""}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {pending && rules && (
        <ConfirmDialog
          definition={rules.bets.find((bet) => bet.code === pending) as RulesBet}
          units={units[pending]}
          magic={magic}
          supermagic={supermagic}
          normal={normal}
          busy={busy}
          onCancel={() => setPending(null)}
          onConfirm={confirmBet}
        />
      )}
    </main>
  );
}

function betName(rules: Rules | null, code: BetCode): string {
  return rules?.bets.find((bet) => bet.code === code)?.name ?? code;
}

function BetCard({
  definition,
  units,
  onUnits,
  magic,
  supermagic,
  normal,
  onMagic,
  onSupermagic,
  onNormal,
  disabled,
  already,
  onReview,
}: {
  definition: RulesBet;
  units: number;
  onUnits: (units: number) => void;
  magic: number;
  supermagic: number;
  normal: number;
  onMagic: (face: number) => void;
  onSupermagic: (face: number) => void;
  onNormal: (face: number) => void;
  disabled: boolean;
  already: boolean;
  onReview: () => void;
}) {
  const choices = [1, 2, 5, 10];
  const blocked = disabled || already || (definition.requires_pair && supermagic === normal);
  const reason = already
    ? "Already placed this round"
    : disabled
      ? "Sign in while betting is open"
      : definition.requires_pair && supermagic === normal
        ? "Choose two different magic numbers"
        : "";
  return (
    <article className="bet-card">
      <header>
        <h2>{definition.name}</h2>
        <p>${credits(definition.base_stake)} base stake</p>
      </header>
      <p>Ordinary gross ${credits(definition.ordinary_gross)} per unit. {definition.ordinary_condition}.</p>
      <p>Jackpot gross ${credits(definition.jackpot_gross)} per unit. {definition.jackpot_condition}.</p>
      <p className="fine">A jackpot replaces the ordinary payout. {definition.loss_condition} pays gross $0.</p>
      {definition.requires_magic && (
        <FacePicker legend="Magic number" name="magic-four" value={magic} onChange={onMagic} />
      )}
      {definition.requires_pair && (
        <>
          <FacePicker
            legend="Supermagic, five dice"
            name="supermagic"
            value={supermagic}
            blocked={normal}
            onChange={onSupermagic}
          />
          <FacePicker
            legend="Normal magic, one die"
            name="normal-magic"
            value={normal}
            blocked={supermagic}
            onChange={onNormal}
          />
          <p className="fine">The ordinary $50 gross payout needs only two distinct values, not these numbers.</p>
        </>
      )}
      <fieldset className="units">
        <legend>Units</legend>
        {choices.map((choice) => (
          <label key={choice}>
            <input
              type="radio"
              name={`units-${definition.code}`}
              checked={units === choice}
              onChange={() => onUnits(choice)}
            />
            {choice}
          </label>
        ))}
      </fieldset>
      <p>
        Cost ${credits(units * definition.base_stake)} · ordinary gross ${credits(units * definition.ordinary_gross)} ·
        jackpot gross ${credits(units * definition.jackpot_gross)}
      </p>
      <button type="button" className="primary" disabled={blocked} onClick={onReview}>
        {already ? "Accepted" : `Review ${definition.name}`}
      </button>
      {reason && <p className="fine">{reason}</p>}
    </article>
  );
}

function FacePicker({
  legend,
  name,
  value,
  blocked,
  onChange,
}: {
  legend: string;
  name: string;
  value: number;
  blocked?: number;
  onChange: (face: number) => void;
}) {
  return (
    <fieldset className="faces">
      <legend>{legend}</legend>
      {[1, 2, 3, 4, 5, 6].map((face) => (
        <label key={face} className={value === face ? "selected" : ""}>
          <input
            type="radio"
            name={name}
            value={face}
            checked={value === face}
            disabled={blocked === face}
            onChange={() => onChange(face)}
          />
          <Die value={face} small />
          <span>{face}</span>
        </label>
      ))}
    </fieldset>
  );
}

function ConfirmDialog({
  definition,
  units,
  magic,
  supermagic,
  normal,
  busy,
  onCancel,
  onConfirm,
}: {
  definition: RulesBet;
  units: number;
  magic: number;
  supermagic: number;
  normal: number;
  busy: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const stake = units * definition.base_stake;
  const ordinary = units * definition.ordinary_gross;
  const jackpot = units * definition.jackpot_gross;
  const title = useMemo(() => `Confirm ${definition.name}`, [definition.name]);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel]);

  return (
    <div className="modal-backdrop">
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="confirm-title">
        <h2 id="confirm-title">{title}</h2>
        <p>
          {units} {units === 1 ? "unit" : "units"} · cost ${credits(stake)} in demo credits.
        </p>
        {definition.requires_magic && <p>Magic number {magic}.</p>}
        {definition.requires_pair && (
          <p>
            Supermagic {supermagic} · normal magic {normal}.
          </p>
        )}
        <p>Ordinary win: gross ${credits(ordinary)} · net {signedCredits(ordinary - stake)}.</p>
        <p>Jackpot: gross ${credits(jackpot)} · net {signedCredits(jackpot - stake)}.</p>
        <p>Loss: gross $0 · net {signedCredits(-stake)}.</p>
        <p className="fine">Only one of these is paid. A jackpot replaces the ordinary payout. Demo credits have no cash value.</p>
        <div className="modal-actions">
          <button type="button" className="quiet" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button type="button" className="primary" onClick={onConfirm} disabled={busy}>
            {busy ? "Sending" : "Confirm bet"}
          </button>
        </div>
      </div>
    </div>
  );
}
