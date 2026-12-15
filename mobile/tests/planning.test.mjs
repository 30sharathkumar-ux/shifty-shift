import assert from "node:assert/strict";
import test from "node:test";
import { initialPlan, matchingPlan } from "../src/planning.ts";

const summary = {
  net_work_earnings: "8254.20",
  recorded_household_expenses: "500.10",
  recorded_financial_obligations_paid: "100.05",
  recorded_other_expenses: "60.04",
};

test("startup preserves paise and assumes zero future income for the worker horizon", () => {
  assert.deepEqual(initialPlan(summary, 14), {
    available_funds: "7594.01", expected_income: "0.00", period_days: 14,
  });
  assert.equal(initialPlan({ ...summary, net_work_earnings: "-0.01" }, 7).available_funds, "0.00");
});

test("only a response matching all visible inputs can supply a result", () => {
  const inputs = initialPlan(summary, 14);
  const result = { ...inputs, estimated_safe_to_spend: "1394.01" };
  assert.equal(matchingPlan(inputs, null), null);
  assert.equal(matchingPlan({ ...inputs, expected_income: "0" }, result), result);
  for (const change of [{ period_days: 7 }, { available_funds: "7594" }, { expected_income: "3000" }]) {
    const edited = { ...inputs, ...change };
    assert.equal(matchingPlan(edited, result), null);
    assert.equal(matchingPlan(edited, edited), edited);
  }
});
