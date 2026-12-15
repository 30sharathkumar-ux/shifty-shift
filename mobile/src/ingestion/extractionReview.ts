import type { CandidateReview, CorrectionLabel, TransactionCandidate } from "../types/api";

export function confirmation(row: TransactionCandidate, correction?: CorrectionLabel, optIn = false): CandidateReview | null {
  if (row.review_state !== "pending") return null;
  const base = { schema_version: 1, decision: "confirm", version: row.version } as const;
  if (!correction) return row.validation_errors.length ? null : base;
  if (!row.extraction?.corrections.includes(correction)) return null;
  return { ...base, correction, allow_evaluation: optIn };
}

export function correctionEffect(label: CorrectionLabel) {
  if (label === "work_expense") return "Adds one work expense.";
  if (label === "personal_expense") return "Adds one household expense.";
  if (label === "insurance_premium") return "Adds one financial obligation expense.";
  if (label === "gig_payout" || label === "other_income") return "Records a receipt without adding earnings.";
  return "Records a movement without changing earnings or expenses.";
}
