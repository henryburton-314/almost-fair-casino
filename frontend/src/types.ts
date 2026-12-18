export type BetCode = "A" | "B" | "C";

export interface RulesBet {
  code: BetCode;
  name: string;
  base_stake: number;
  ordinary_gross: number;
  jackpot_gross: number;
  ordinary_condition: string;
  jackpot_condition: string;
  loss_condition: string;
  ordinary_outcomes: number;
  jackpot_outcomes: number;
  loss_outcomes: number;
  requires_magic: boolean;
  requires_pair: boolean;
}

export interface Rules {
  rules_version: string;
  total_outcomes: number;
  rtp_numerator: number;
  rtp_denominator: number;
  house_edge_numerator: number;
  house_edge_denominator: number;
  demo_credits: boolean;
  redeemable: boolean;
  betting_seconds: number;
  result_seconds: number;
  max_units: number;
  unit_choices: number[];
  max_user_stake_per_round: number;
  distribution: { distinct: number; outcomes: number }[];
  bets: RulesBet[];
}

export type RoundStatus = "OPEN" | "LOCKED" | "ROLLING" | "SETTLED" | "COMPLETE" | "CANCELLED";

export interface RoundState {
  id: number;
  rules_version: string;
  status: RoundStatus;
  opens_at: string;
  locks_at: string;
  generated_at: string | null;
  settled_at: string | null;
  server_now: string;
  dice: number[] | null;
  distinct_values: number | null;
  dealer_id: string | null;
  accepted_stake_total: number;
  accepted_bet_count: number;
}

export interface HistoryRound {
  id: number;
  rules_version: string;
  status: string;
  settled_at: string | null;
  dice: number[] | null;
  distinct_values: number | null;
  dealer_id: string | null;
}

export interface BetRecord {
  id: number;
  round_id: number;
  bet_type: BetCode;
  units: number;
  stake_amount: number;
  magic_number: number | null;
  supermagic_number: number | null;
  normal_magic_number: number | null;
  rules_version: string;
  status: string;
  gross_payout: number | null;
  net: number | null;
  tier: "loss" | "ordinary" | "jackpot" | "refund" | null;
  created_at: string;
  settled_at: string | null;
  dice: number[] | null;
  distinct_values: number | null;
  wallet_balance?: number;
  idempotent_replay?: boolean;
}

export interface User {
  id: number;
  username: string;
  role: string;
}

export interface DealerSnapshot {
  round: RoundState;
  exposure: {
    total_stake: number;
    worst_case_house_net: number;
    worst_case_loss: number;
    limit: number;
    realized_house_net: number | null;
  };
  recent_rounds: HistoryRound[];
}
