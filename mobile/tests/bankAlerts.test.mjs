import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import configure from "../app.config.js";
import { selectSharedDocument } from "../src/ingestion/documentShare.ts";
import { approvedSelection, BANK_ALERT_SAMPLE, parseBankAlert, parseSharedBankAlert } from "../src/ingestion/bankAlerts.ts";

const acceptedAlerts = [
  ["HDFC", BANK_ALERT_SAMPLE, "1250.00", "debit", "2026-12-13"],
  ["HDFC", "UPDATE: INR 2,500.00 credited to HDFC Bank A/c XX1234 on 13-Dec-26. Ref 000000123456.",
    "2500.00", "credit", "2026-12-13"],
  ["SBI", "SBI: A/c XX4321 credited by Rs 2,400.50 on 13/12/2026. Ref no 000402604210. Avl Bal Rs 7,500.00.",
    "2400.50", "credit", "2026-12-13"],
  ["ICICI", "ICICI Bank Acct XX0987 debited for INR 1,12,589.00 on 2026-12-13. UPI Ref: 000675490123.",
    "112589.00", "debit", "2026-12-13"],
  ["UPI", "UPI: Paid Rs. 415.75 to Demo Store on 13 Dec 2026. UTR: 000120903012.",
    "415.75", "debit", "2026-12-13"],
  ["UPI", "UPI: Received ₹850 from demo@fixture on 14-12-2026. Ref 000222333444.",
    "850.00", "credit", "2026-12-14"],
];

for (const [issuer, body, amount, direction, date] of acceptedAlerts) {
  test(issuer + " " + direction + " yields only typed financial fields", () => {
    const { ok, alert } = parseBankAlert(body);
    assert.equal(ok, true);
    assert.deepEqual({ ...alert, fingerprint: undefined }, {
      issuer, amount, direction, date, economic_type: "transfer", fingerprint: undefined,
    });
    const selection = approvedSelection(alert, "unused-worker-source");
    assert.deepEqual(selection, {
      kind: "sms", fingerprint: alert.fingerprint, amount, direction, date, economic_type: "transfer",
    });
    assert.match(selection.fingerprint, /^[0-9a-f]{64}$/);
  });
}

for (const [label, message, reason] of [
  ["bank OTP", "HDFC OTP 000123 for your purchase of INR 200.00.", "private_code"],
  ["verification code", BANK_ALERT_SAMPLE + " Your verification code is 000000.", "private_code"],
  ["spam", BANK_ALERT_SAMPLE + " Claim a reward at https://example.org.", "unsupported"],
  ["UPI request", "UPI: Payment request Rs. 900.00 from Demo Store on 13 Dec 2026.", "unsupported"],
  ["balance-only", "SBI: A/c XX4321 available balance INR 2,428.00 on 13/12/2026.", "balance_only"],
  ["unrelated text", "Your package arrives on 2026-12-13.", "unsupported"],
  ["wrong date", BANK_ALERT_SAMPLE.replace("13-12-26", "31-02-26"), "invalid_details"],
  ["invalid grouping", BANK_ALERT_SAMPLE.replace("1,250", "12,50"), "invalid_details"],
  ["zero amount", BANK_ALERT_SAMPLE.replace("1,250.00", "0.00"), "invalid_details"],
  ["oversized", "x".repeat(2049), "too_large"],
  ["multiple messages", BANK_ALERT_SAMPLE + "\n" + BANK_ALERT_SAMPLE, "unsupported"],
  ["ambiguous direction", "UPI: Paid Rs. 415.75 from Demo Store on 13 Dec 2026. UTR: 000120903012.", "unsupported"],
  ["unknown issuer", "update: INR 5.00 credited to A/c XX1234 on 13-Dec-26. Ref 0123456.", "unsupported"],
]) {
  test("excludes " + label, () => assert.deepEqual(parseBankAlert(message), { ok: false, reason }));
}

test("reference replays ignore formatting and differing balances", () => {
  const original = parseBankAlert(BANK_ALERT_SAMPLE);
  const variant = parseBankAlert(BANK_ALERT_SAMPLE.replace("9,100.00", "9,099.00").toLowerCase());
  const separate = parseBankAlert(BANK_ALERT_SAMPLE.replace("000123456789", "000123456782"));
  assert.equal(original.alert.fingerprint, variant.alert.fingerprint);
  assert.notEqual(original.alert.fingerprint, separate.alert.fingerprint);
});

test("existing fictional receipt and earnings formats remain usable", () => {
  const fuel = parseBankAlert("Fuel paid INR 325.50 on 2026-12-13 ref demo-03");
  assert.equal(approvedSelection(fuel.alert, "source").category, "Fuel");
  const payout = parseBankAlert("Payout received ₹850.00 on 2026-12-13");
  assert.equal(payout.alert.economic_type, "payout_receipt");
  const earned = parseBankAlert("Earnings gross INR 850.00 2026-12-13");
  assert.equal(approvedSelection(earned.alert, "source").source_id, "source");
});

test("Android text share is opt-in and the default manifest blocks SMS access", () => {
  const app = JSON.parse(readFileSync(new URL("../app.json", import.meta.url), "utf8")).expo;
  const original = process.env.EXPO_PUBLIC_ANDROID_SMS_SHARE;
  try {
    delete process.env.EXPO_PUBLIC_ANDROID_SMS_SHARE;
    assert.deepEqual(configure({ config: app }).plugins, app.plugins);
    assert.ok(app.android.blockedPermissions.includes("android.permission.READ_SMS"));
    assert.ok(app.android.blockedPermissions.includes("android.permission.RECEIVE_SMS"));
    process.env.EXPO_PUBLIC_ANDROID_SMS_SHARE = "true";
    assert.deepEqual(configure({ config: app }).plugins, [...app.plugins, ["expo-sharing", {
      android: { enabled: true, singleShareMimeTypes: ["text/plain", "image/png", "image/jpeg", "image/webp", "application/pdf"] },
      ios: { enabled: false },
    }]]);
  } finally {
    if (original === undefined) delete process.env.EXPO_PUBLIC_ANDROID_SMS_SHARE;
    else process.env.EXPO_PUBLIC_ANDROID_SMS_SHARE = original;
  }
});

test("selected document shares stage receipts and reject URLs, multiple items and private codes", () => {
  const receipt = { shareType: "text", mimeType: "text/plain", value: "Fuel receipt INR 350.00 on 2026-12-13" };
  assert.deepEqual(selectSharedDocument([receipt], { ok: false, reason: "unsupported" }), { text: receipt.value });
  assert.equal(selectSharedDocument([receipt, receipt], null), null);
  assert.equal(selectSharedDocument([receipt], { ok: false, reason: "private_code" }), null);
  assert.equal(selectSharedDocument([{ ...receipt, value: "receipt https://example.org" }],
    { ok: false, reason: "unsupported" }), null);
  const pdf = { shareType: "file", mimeType: "application/pdf", value: "content://fixture/receipt" };
  assert.equal(selectSharedDocument([pdf], null).file.mimeType, "application/pdf");
  assert.equal(selectSharedDocument([{ ...pdf, value: "https://example.org/receipt.pdf" }], null), null);
});

test("Android accepts one selected plain text payload and handles cancelled shares", () => {
  const selection = { shareType: "text", mimeType: "text/plain", value: BANK_ALERT_SAMPLE };
  assert.equal(parseSharedBankAlert([]), null);
  assert.deepEqual(parseSharedBankAlert([selection]), parseBankAlert(BANK_ALERT_SAMPLE));
  for (const payloads of [[selection, selection], [{ ...selection, shareType: "url" }],
    [{ ...selection, mimeType: "image/png" }], [{ ...selection, value: undefined }]]) {
    assert.deepEqual(parseSharedBankAlert(payloads), { ok: false, reason: "unsupported" });
  }
});
