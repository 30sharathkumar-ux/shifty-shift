import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { getStrings, LANGUAGE_OPTIONS, normalizeLang } from "../src/i18n/translations.ts";

test("all four supported languages expose complete core navigation and label sets", () => {
  assert.deepEqual(
    LANGUAGE_OPTIONS.map((o) => o.code),
    ["en", "kn", "hi", "ml"]
  );
  for (const lang of ["en", "kn", "hi", "ml"]) {
    assert.equal(normalizeLang(lang), lang);
    const s = getStrings(lang);
    assert.ok(s.tabs.home.length > 0);
    assert.ok(s.tabs.income.length > 0);
    assert.ok(s.tabs.plan.length > 0);
    assert.ok(s.tabs.profile.length > 0);
    assert.ok(s.profile.grievanceCenter.length > 0);
  }
});

test("phase 25 reusable financial panels and client APIs are integrated with accessibility and error states", () => {
  const root = path.resolve(import.meta.dirname, "..");
  const expectedFiles = [
    "src/screens/CreditReadinessPanel.tsx",
    "src/screens/InsuranceClaimsPanel.tsx",
    "src/screens/SavingsRunwayPanel.tsx",
    "src/screens/TrustDashboardPanel.tsx",
  ];
  for (const rel of expectedFiles) {
    const content = fs.readFileSync(path.join(root, rel), "utf8");
    assert.match(content, /accessibilityLabel=/);
    assert.match(content, /Tap to retry/);
  }

  const clientSrc = fs.readFileSync(path.join(root, "src/api/client.ts"), "utf8");
  for (const fnName of [
    "getCreditReadiness",
    "submitPartnerApplication",
    "withdrawPartnerApplication",
    "getCoverageInventory",
    "planSavingsRunway",
    "getTrustDashboard",
  ]) {
    assert.ok(clientSrc.includes(fnName), `Missing typed API client method: ${fnName}`);
  }
});
