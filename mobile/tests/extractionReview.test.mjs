import test from "node:test";
import assert from "node:assert/strict";
import { confirmation, correctionEffect } from "../src/ingestion/extractionReview.ts";

const row = { review_state: "pending", version: 1, validation_errors: ["unclassified"],
  extraction: { corrections: ["refund", "other_income"] } };

test("abstention requires a supported explicit correction", () => {
  assert.equal(confirmation(row), null);
  assert.equal(confirmation(row, "work_expense"), null);
  assert.deepEqual(confirmation(row, "refund"), {
    schema_version: 1, decision: "confirm", version: 1, correction: "refund", allow_evaluation: false,
  });
  assert.equal(confirmation(row, "refund", true).allow_evaluation, true);
});

test("review never changes terminal items or adds consent to plain confirmation", () => {
  assert.equal(confirmation({ ...row, review_state: "confirmed" }, "refund"), null);
  assert.deepEqual(confirmation({ ...row, validation_errors: [] }, undefined, true),
    { schema_version: 1, version: 1, decision: "confirm" });
  assert.match(correctionEffect("other_income"), /without adding earnings/);
  assert.match(correctionEffect("insurance_premium"), /obligation/);
});
