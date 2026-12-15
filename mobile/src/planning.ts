import type { NetEarningsSummary, SafeToSpendResponse } from "./types/api";

export type PlanInputs = Pick<SafeToSpendResponse, "available_funds" | "expected_income" | "period_days">;

// The API sends fixed-point rupees. Never round the opening balance to whole rupees.
function paise(amount: string): bigint {
  const [whole, fraction = ""] = amount.split(".");
  return BigInt(whole + fraction.padEnd(2, "0"));
}

export function initialPlan(summary: NetEarningsSummary, days: number): PlanInputs {
  const cash = paise(summary.net_work_earnings)
    - paise(summary.recorded_household_expenses)
    - paise(summary.recorded_financial_obligations_paid)
    - paise(summary.recorded_other_expenses);
  const digits = (cash > 0n ? cash : 0n).toString().padStart(3, "0");
  return {
    available_funds: digits.slice(0, -2) + "." + digits.slice(-2),
    expected_income: "0.00",
    period_days: days,
  };
}

export function matchingPlan(inputs: PlanInputs, result: SafeToSpendResponse | null) {
  if (!result || inputs.period_days !== result.period_days
    || paise(inputs.available_funds) !== paise(result.available_funds)
    || paise(inputs.expected_income) !== paise(result.expected_income)) return null;
  return result;
}
