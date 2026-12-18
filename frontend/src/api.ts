import type { BetRecord, DealerSnapshot, HistoryRound, RoundState, Rules, User } from "./types";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function detailMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) return String(item.msg);
        return "Invalid request.";
      })
      .join(" ");
  }
  return "Request failed.";
}

async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(path, { ...options, headers });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) throw new ApiError(response.status, detailMessage(data?.detail));
  return data as T;
}

export const api = {
  rules: () => request<Rules>("/api/rules"),
  currentRound: () => request<RoundState>("/api/rounds/current"),
  history: () => request<{ rounds: HistoryRound[] }>("/api/rounds/history"),
  wallet: (token: string) => request<{ balance: number }>("/api/me/wallet", {}, token),
  myBets: (token: string) => request<{ bets: BetRecord[] }>("/api/me/bets", {}, token),
  me: (token: string) => request<{ user: User; balance: number }>("/api/auth/me", {}, token),
  register: (username: string, password: string) =>
    request<{ token: string; user: User; balance: number }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  login: (username: string, password: string) =>
    request<{ token: string; user: User; balance: number }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  placeBet: (token: string, body: Record<string, unknown>) =>
    request<BetRecord>("/api/bets", { method: "POST", body: JSON.stringify(body) }, token),
  dealer: (token: string) => request<DealerSnapshot>("/api/dealer/snapshot", {}, token),
  roll: (token: string, roundId: number) =>
    request<RoundState>(`/api/dealer/rounds/${roundId}/roll`, { method: "POST" }, token),
};

export function credits(value: number): string {
  return value.toLocaleString("en-US");
}

export function signedCredits(value: number): string {
  const formatted = `$${credits(Math.abs(value))}`;
  if (value > 0) return `+${formatted}`;
  if (value < 0) return `−${formatted}`;
  return `$${credits(0)}`;
}

export function percent(part: number, total: number): string {
  return `${((part / total) * 100).toFixed(7)}%`;
}
