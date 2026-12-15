import { test } from "node:test";
import assert from "node:assert/strict";
import { allocationAmount, pendingChoice } from "../src/ingestion/reconciliation.ts";

test("allocations preserve paise and reject ambiguous numeric input", () => {
  assert.equal(allocationAmount("100.1"), "100.10");
  assert.equal(allocationAmount(" 987654321098.99 "), "987654321098.99");
  assert.equal(allocationAmount("0"), "0.00");
  for (const text of ["-1", "1.234", "1e2", "02", "1,000", "", "NaN", "1000000000000"]) {
    assert.equal(allocationAmount(text), null);
  }
});

test("review carries the observed revision, correction and evaluation choice", () => {
  const match = { transaction_id: "tx", linkable: true };
  const row = { candidate_id: "c", matches: [match] };
  const body = { decision: "confirm", correction: "work_expense", allow_evaluation: true };
  assert.deepEqual(pendingChoice(row, 4, body, match), {
    action: "link", revision: 4, candidate_id: "c", transaction_id: "tx",
    correction: "work_expense", allow_evaluation: true,
  });
  assert.deepEqual(pendingChoice(row, 7, { decision: "confirm" }), {
    action: "separate", revision: 7, candidate_id: "c",
  });
  assert.throws(() => pendingChoice(row, 4, body, { ...match, transaction_id: "other" }));
  match.linkable = false;
  assert.throws(() => pendingChoice(row, 4, body, match));
});
