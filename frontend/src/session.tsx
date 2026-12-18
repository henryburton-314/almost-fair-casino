import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "./api";
import type { User } from "./types";

interface Session {
  token: string;
  user: User;
}

interface SessionValue {
  session: Session | null;
  balance: number | null;
  setSession: (session: Session | null, balance?: number | null) => void;
  setBalance: (balance: number | null) => void;
  logout: () => void;
  reduceMotion: boolean;
  setReduceMotion: (value: boolean) => void;
}

const SessionContext = createContext<SessionValue | null>(null);
const STORAGE_KEY = "sixdice.session";
const MOTION_KEY = "sixdice.reduceMotion";

function readSession(): Session | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Session;
    if (!parsed.token || !parsed.user?.username) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [session, setSessionState] = useState<Session | null>(() => readSession());
  const [balance, setBalance] = useState<number | null>(null);
  const [reduceMotion, setReduceMotionState] = useState(() => {
    const stored = localStorage.getItem(MOTION_KEY);
    if (stored === "1" || stored === "0") return stored === "1";
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  });

  useEffect(() => {
    document.documentElement.dataset.motion = reduceMotion ? "reduce" : "full";
    localStorage.setItem(MOTION_KEY, reduceMotion ? "1" : "0");
  }, [reduceMotion]);

  useEffect(() => {
    if (!session) {
      setBalance(null);
      return;
    }
    let stopped = false;
    api
      .me(session.token)
      .then((result) => {
        if (!stopped) setBalance(result.balance);
      })
      .catch(() => {
        if (!stopped) {
          localStorage.removeItem(STORAGE_KEY);
          setSessionState(null);
        }
      });
    return () => {
      stopped = true;
    };
  }, [session?.token]);

  const value = useMemo<SessionValue>(
    () => ({
      session,
      balance,
      setBalance,
      setSession: (next, nextBalance) => {
        setSessionState(next);
        if (next) localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
        else localStorage.removeItem(STORAGE_KEY);
        if (nextBalance !== undefined) setBalance(nextBalance);
      },
      logout: () => {
        localStorage.removeItem(STORAGE_KEY);
        setSessionState(null);
        setBalance(null);
      },
      reduceMotion,
      setReduceMotion: setReduceMotionState,
    }),
    [session, balance, reduceMotion],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("Session is unavailable.");
  return value;
}
