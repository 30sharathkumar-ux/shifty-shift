import type { CandidateReview, CorrectionLabel } from "../types/api";

export interface Match {
  transaction_id: string;
  method: "exact" | "review" | "collision";
  points: number;
  reasons: string[];
  amount: string;
  occurred_at: string;
  origin: string;
  reference_suffix: string | null;
  counterparty: string | null;
  linkable: boolean;
}

export interface Observation {
  candidate_id: string;
  amount: string;
  direction: string;
  occurred_at: string;
  origin: string;
  reference_suffix: string | null;
  counterparty: string | null;
  economic_type: string;
  matches: Match[];
}

export interface Group {
  transaction_id: string;
  economic_type: string;
  category: string | null;
  amount: string;
  currency: string;
  direction: string;
  occurred_at: string;
  observations: Observation[];
  capacity: string | null;
  allocated: string;
  can_split: boolean;
  corrections: (CorrectionLabel | "original")[];
}

export type PendingChoice = {
  action: "link" | "separate"; revision: number; candidate_id: string;
  transaction_id?: string; correction?: CorrectionLabel; allow_evaluation?: boolean;
};
export type Resolution = PendingChoice
  | { action: "merge" | "relink" | "split"; revision: number; candidate_id: string; transaction_id?: string }
  | { action: "correct"; revision: number; candidate_id: string; classification: CorrectionLabel | "original" }
  | { action: "allocate"; revision: number; earning_id: string; receipt_id: string; amount: string };

export interface Change {
  action: string;
  revision: number;
  transaction_id: string;
  previous_id: string | null;
  candidate_id: string | null;
  amount: string | null;
  explanation: string[];
  created_at: string;
}

export interface Workspace {
  revision: number;
  conflicts: Observation[];
  groups: Group[];
  allocations: { earning_id: string; receipt_id: string; amount: string }[];
  history: Change[];
  more: boolean;
}

export function pendingChoice(row: Observation, revision: number, body: CandidateReview, match?: Match): PendingChoice {
  if (body.decision !== "confirm" || (match && (!match.linkable || !row.matches.includes(match)))) {
    throw new Error("Select a compatible payment");
  }
  return {
    action: match ? "link" : "separate", revision, candidate_id: row.candidate_id,
    ...(match ? { transaction_id: match.transaction_id } : {}),
    ...(body.correction ? { correction: body.correction, allow_evaluation: !!body.allow_evaluation } : {}),
  };
}

export function allocationAmount(input: string): string | null {
  const m = /^(0|[1-9][0-9]{0,11})(?:\.([0-9]{1,2}))?$/.exec(input.trim());
  return m ? m[1] + "." + (m[2] || "").padEnd(2, "0") : null;
}

export const changeKey = () => "match-" + Date.now() + "-" + Math.random().toString(36).slice(2);
