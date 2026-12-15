import assert from "node:assert/strict";
import { test } from "node:test";
import { statementFitsConsent, statementMimeType } from "../src/ingestion/bankPreview.ts";

test("statement preview checks the complete consent period and rejects validation issues", () => {
  const period = { from_date: "2026-12-10", to_date: "2026-12-14" };
  const valid = { issues: [], rows: [{ transaction_date: "2026-12-10" }, { transaction_date: "2026-12-14" }] };
  assert.equal(statementFitsConsent(valid, period), true);
  assert.equal(statementFitsConsent({ ...valid, issues: ["Balance differs"] }, period), false);
  assert.equal(statementFitsConsent({ ...valid, rows: [{ transaction_date: "2026-12-15" }] }, period), false);
  assert.equal(statementFitsConsent({ ...valid, rows: [] }, period), false);
});

test("bank picker maps CSV and PDF extensions independently of browser MIME labels", () => {
  assert.equal(statementMimeType("synthetic.CSV"), "text/csv");
  assert.equal(statementMimeType("synthetic.pdf"), "application/pdf");
  assert.equal(statementMimeType("fake.pdf.exe"), undefined);
});
