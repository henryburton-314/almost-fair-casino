import { useEffect, useState } from "react";
import { ApiError, api, credits, signedCredits } from "../api";
import { DiceRow, Die } from "../components/Dice";
import { statusLabel } from "../components/Header";
import { AuthPanel } from "../components/AuthPanel";
import { useSession } from "../session";
import type { DealerSnapshot } from "../types";

export function DealerPage() {
  const { session } = useSession();
  const [snapshot, setSnapshot] = useState<DealerSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!session || session.user.role !== "dealer") {
      setSnapshot(null);
      return;
    }
    let stopped = false;
    const pull = () => {
      api
        .dealer(session.token)
        .then((next) => {
          if (!stopped) {
            setSnapshot(next);
            setError(null);
          }
        })
        .catch((caught) => {
          if (!stopped) setError(caught instanceof ApiError ? caught.message : "The dealer view could not be loaded.");
        });
    };
    pull();
    const timer = window.setInterval(pull, 1000);
    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, [session?.token, session?.user.role]);

  async function roll() {
    if (!session || !snapshot) return;
    setBusy(true);
    setError(null);
    try {
      await api.roll(session.token, snapshot.round.id);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The roll could not be sent.");
    } finally {
      setBusy(false);
    }
  }

  const isDealer = session?.user.role === "dealer";
  const locked = snapshot?.round.status === "LOCKED";

  return (
    <main className="page">
      <section className="panel prose">
        <h1>Dealer</h1>
        <p>
          The dealer starts the roll after betting locks. The server generates the dice. There is no control to type,
          preview, reject, or reroll a result, and no control to change a paytable or single out a player.
        </p>
        <p className="fine">An automatic dealer also rolls shortly after lock, so an unattended demo table keeps moving.</p>
        {!session && <AuthPanel />}
        {session && !isDealer && (
          <p className="form-error" role="status">
            This account cannot deal. Dealer access is a separate role, checked on the server.
          </p>
        )}
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        {snapshot && isDealer && (
          <>
            <div className="dealer-stats">
              <p>
                <span>Round</span>
                <strong>{snapshot.round.id}</strong>
              </p>
              <p>
                <span>State</span>
                <strong>{statusLabel(snapshot.round.status)}</strong>
              </p>
              <p>
                <span>Accepted stake</span>
                <strong>${credits(snapshot.exposure.total_stake)}</strong>
              </p>
              <p>
                <span>Worst-case house net</span>
                <strong>{signedCredits(snapshot.exposure.worst_case_house_net)}</strong>
              </p>
              <p>
                <span>Exposure limit</span>
                <strong>${credits(snapshot.exposure.limit)}</strong>
              </p>
              <p>
                <span>Realized house net</span>
                <strong>
                  {snapshot.exposure.realized_house_net == null
                    ? "—"
                    : signedCredits(snapshot.exposure.realized_house_net)}
                </strong>
              </p>
            </div>
            <DiceRow dice={snapshot.round.dice} concealed={!snapshot.round.dice} />
            {snapshot.round.distinct_values != null && (
              <p>{snapshot.round.distinct_values} distinct values</p>
            )}
            <button className="primary" type="button" onClick={roll} disabled={!locked || busy}>
              {busy ? "Rolling" : "Roll the dice"}
            </button>
            {!locked && <p className="fine">The roll is available only while the round is locked.</p>}
            <h2>Previous rounds</h2>
            {snapshot.recent_rounds.length === 0 ? (
              <p>No completed rounds yet.</p>
            ) : (
              <ul className="history-list">
                {snapshot.recent_rounds.map((round) => (
                  <li key={round.id}>
                    <span>Round {round.id}</span>
                    <span>{round.status === "CANCELLED" ? "Cancelled" : `${round.distinct_values} distinct`}</span>
                    <span className="mini-dice">
                      {round.dice?.map((face, index) => (
                        <Die key={index} value={face} small />
                      ))}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </section>
    </main>
  );
}
