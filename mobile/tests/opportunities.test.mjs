import assert from "node:assert/strict";
import test from "node:test";
import { offerFreshnessAt } from "../src/opportunities.ts";

test("server-relative elapsed time expires the display at the listing boundary", () => {
  const expires = "2026-12-14T11:00:00Z";
  const evaluated = "2026-12-14T10:59:59Z";
  assert.equal(offerFreshnessAt("current", expires, evaluated, 999), "current");
  assert.equal(offerFreshnessAt("current", expires, evaluated, 1000), "expired");
  assert.equal(offerFreshnessAt("expired", expires, evaluated, -10000), "expired");
  assert.equal(offerFreshnessAt("not_yet_current", expires, evaluated, 999), "not_yet_current");
  assert.equal(offerFreshnessAt("current", "", evaluated, 0), "expired");
});
