import { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";
import { api, credits } from "../api";
import { useSession } from "../session";

const STATUS: Record<string, string> = {
  OPEN: "Betting open",
  LOCKED: "Betting closed",
  ROLLING: "Rolling",
  SETTLED: "Result",
  COMPLETE: "Result",
  CANCELLED: "Round cancelled",
};

export function statusLabel(status: string): string {
  return STATUS[status] ?? status;
}

export function Header() {
  const { session, balance, logout, reduceMotion, setReduceMotion } = useSession();
  const [roundId, setRoundId] = useState<number | null>(null);
  const [rulesVersion, setRulesVersion] = useState("1.0");

  useEffect(() => {
    let stopped = false;
    const pull = () => {
      api
        .currentRound()
        .then((round) => {
          if (!stopped) {
            setRoundId(round.id);
            setRulesVersion(round.rules_version);
          }
        })
        .catch(() => undefined);
    };
    pull();
    const timer = window.setInterval(pull, 2000);
    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, []);

  return (
    <header className="topbar">
      <a className="skip" href="#betting">
        Skip to betting
      </a>
      <div className="brand">
        <p className="wordmark">Six Dice</p>
        <p className="brand-note">Shared table · Rules {rulesVersion}</p>
      </div>
      <div className="balance-block">
        <span className="demo-badge">Demo credits</span>
        <strong>{balance == null ? "—" : `$${credits(balance)}`}</strong>
        <span className="balance-note">No cash value</span>
      </div>
      <p className="round-chip">Round {roundId ?? "—"}</p>
      <nav className="nav" aria-label="Primary">
        <NavLink to="/" end>
          Table
        </NavLink>
        <NavLink to="/rules">Rules</NavLink>
        <NavLink to="/dealer">Dealer</NavLink>
      </nav>
      <div className="who">
        <span>{session ? session.user.username : "Spectator"}</span>
        {session && (
          <button type="button" className="quiet" onClick={logout}>
            Sign out
          </button>
        )}
        <button
          type="button"
          className="quiet"
          aria-pressed={reduceMotion}
          onClick={() => setReduceMotion(!reduceMotion)}
        >
          Reduce motion
        </button>
      </div>
    </header>
  );
}
