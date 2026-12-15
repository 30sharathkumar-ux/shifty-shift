import { sha256 } from "@noble/hashes/sha2.js";
import { bytesToHex, utf8ToBytes } from "@noble/hashes/utils.js";
import type { SelectedSms } from "../types/api";

export const MAX_ALERT_LENGTH = 2048;
type AlertFields = Omit<SelectedSms, "kind" | "source_id">;
export type ParsedAlert = AlertFields & { issuer: string };
export type AlertResult =
  | { ok: true; alert: ParsedAlert }
  | { ok: false; reason: "empty" | "too_large" | "private_code" | "balance_only" | "unsupported" | "invalid_details" };


const money = "(?:INR|Rs\\.?|₹)\\s*(?<amount>[0-9,]+(?:\\.[0-9]{1,2})?)";
const date = "(?<date>[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}[- /](?:[0-9]{1,2}|[A-Za-z]{3})[- /][0-9]{2,4})";
const account = "(?:A/c|Acct\\.?|Account)\\s*(?:[X*]{1,12}\\s*)?(?<account>[0-9]{4})";
const movement = "(?<movement>debited|credited)";
const verb = "(?<movement>paid|received)";
const reference = "(?:[.,;]?\\s*(?:UPI\\s+)?(?:Ref(?:\\s+(?:No|ID))?\\.?|UTR|RRN)\\s*[:#-]?\\s*(?<reference>[A-Z0-9_-]{4,40}))?";
const balance = "(?:[.,;]?\\s*(?:Avl\\.?|Available|A/c)\\s+Bal(?:ance)?\\.?\\s*:?\\s*(?:INR|Rs\\.?|₹)\\s*[0-9,]+(?:\\.[0-9]{1,2})?)?";
const ending = reference + balance + "\\.?";
const templates = [
  { issuer: "HDFC", pattern: new RegExp(
    "^(?:HDFC(?: Bank)?\\s*:\\s*|UPDATE:\\s*)" + money + "\\s+" + movement +
    "\\s+(?:from|to)\\s+(?:HDFC(?: Bank)?\\s+)?" + account + "\\s+on\\s+" + date + ending + "$", "i",
  ) },
  { issuer: "SBI", pattern: new RegExp(
    "^SBI(?: Bank)?[: -]+?" + account + "\\s+(?:(?:has been|is)\\s+)?" + movement +
    "\\s+(?:by|with|for)\\s+" + money + "\\s+on\\s+" + date + ending + "$", "i",
  ) },
  { issuer: "ICICI", pattern: new RegExp(
    "^ICICI(?: Bank)?[: ]+" + account + "\\s+" + movement +
    "\\s+(?:for|by|with)\\s+" + money + "\\s+on\\s+" + date + ending + "$", "i",
  ) },
  { issuer: "UPI", pattern: new RegExp(
    "^UPI\\s*:\\s*" + verb + "\\s+" + money +
    "\\s+(?<relation>to|from)\\s+[A-Z0-9][ A-Z0-9&@._-]{0,59}?\\s+on\\s+" + date + ending + "$", "i",
  ) },
];
const standalone = new RegExp(
  "^(?<label>fuel|petrol|grocery|repair|payout received|earnings)" +
  "(?: (?:total|paid|credited|gross))?[: ]+" + money + "\\s+(?:on |date: ?)?"+ date + reference + "\\.?$", "i",
);

const privateCode = /\b(?:otp|o\s*[.-]?\s*t\s*[.-]?\s*p|passcode|password|verification code|security code|one[- ]time(?: code| password)?|(?:upi|atm|card|enter|your)\s+pin|cvv|m[\s-]?pin)\b/i;
const suspicious = /(?:https?:\/\/|www\.|bit\.ly\/|t\.me\/|\b(?:click|claim|reward|free gift|congratulations|cashback offer|payment request|pending|declined|failed|reversed)\b)/i;

function normalizedMoney(value: string): string | null {
  // Plain digits, Western grouping or Indian grouping. Keep exact decimal strings.
  const [integer, decimals = ""] = value.split(".");
  if (!/^(?:[0-9]+|[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]?(?:,[0-9]{2})+,[0-9]{3})$/.test(integer)) return null;
  const digits = integer.replaceAll(",", "").replace(/^0+(?=\d)/, "");
  if (digits.length > 12) return null;
  const fixed = digits + "." + decimals.padEnd(2, "0");
  return fixed === "0.00" ? null : fixed;
}

function normalizedDate(value: string): string | null {
  const parts = value.toLowerCase().split(/[- /]/);
  const months = "jan feb mar apr may jun jul aug sep oct nov dec".split(" ");
  const yearFirst = parts[0].length === 4;
  let year = yearFirst ? parts[0] : parts[2];
  if (year.length === 2) year = "20" + year;
  const month = /^[0-9]+$/.test(parts[1]) ? Number(parts[1]) : months.indexOf(parts[1]) + 1;
  const day = Number(yearFirst ? parts[2] : parts[0]);
  if (year.length !== 4 || +year < 2000 || month < 1 || month > 12 || day < 1 || day > 31) return null;
  const iso = [year, String(month).padStart(2, "0"), String(day).padStart(2, "0")].join("-");
  const check = new Date(iso + "T00:00:00Z");
  return Number.isFinite(check.valueOf()) && check.toISOString().slice(0, 10) === iso ? iso : null;
}

function fingerprint(issuer: string, fields: Record<string, string>, text: string): string {
  const identity = fields.reference
    ? [issuer, fields.account ?? "", fields.reference.toUpperCase()].join("|")
    : text.toUpperCase();
  return bytesToHex(sha256(utf8ToBytes("shiftshield-sms-v1|" + identity)));
}

function bankAlert(issuer: string, fields: Record<string, string>, text: string): AlertResult {
  const date = normalizedDate(fields.date);
  const amount = normalizedMoney(fields.amount);
  if (!date || !amount) return { ok: false, reason: "invalid_details" };
  const direction = /^(credited|received)$/i.test(fields.movement) ? "credit" : "debit";
  if (fields.relation && (fields.relation.toLowerCase() === "from") !== (direction === "credit")) {
    return { ok: false, reason: "unsupported" };
  }
  return { ok: true, alert: {
    issuer, date, amount, direction, economic_type: "transfer", fingerprint: fingerprint(issuer, fields, text),
  } };
}

function fixtureAlert(fields: Record<string, string>, text: string): AlertResult {
  const date = normalizedDate(fields.date);
  const amount = normalizedMoney(fields.amount);
  if (!date || !amount) return { ok: false, reason: "invalid_details" };
  const label = fields.label.toLowerCase();
  const earning = label === "earnings";
  const receipt = label === "payout received";
  const category = label === "repair" ? "Vehicle maintenance" : label === "grocery" ? "Food / Groceries" : "Fuel";
  return { ok: true, alert: {
    issuer: "Fictional receipt", date, amount, direction: earning || receipt ? "credit" : "debit",
    economic_type: earning ? "earning" : receipt ? "payout_receipt" : "expense",
    category: earning || receipt ? undefined : category,
    fingerprint: fingerprint(label, fields, text),
  } };
}

/** Parse selected text synchronously and offline. The result contains no original text or identifiers. */
export function parseBankAlert(input: string): AlertResult {
  if (input.length > MAX_ALERT_LENGTH) return { ok: false, reason: "too_large" };
  const text = input.normalize("NFKC").replace(/\s+/gu, " ").trim();
  if (!text) return { ok: false, reason: "empty" };
  if (text.length > MAX_ALERT_LENGTH) return { ok: false, reason: "too_large" };
  if (privateCode.test(text)) return { ok: false, reason: "private_code" };
  if (suspicious.test(text)) return { ok: false, reason: "unsupported" };
  for (const { issuer, pattern } of templates) {
    const fields = pattern.exec(text)?.groups;
    if (fields && (!/^UPDATE:/i.test(text) || /\bHDFC\b/i.test(text))) {
      return bankAlert(issuer, fields, text);
    }
  }
  const fields = standalone.exec(text)?.groups;
  if (fields) return fixtureAlert(fields, text);
  if (/\b(?:balance|bal\.?)\b/i.test(text) && !/\b(?:debited|credited|paid|received)\b/i.test(text)) {
    return { ok: false, reason: "balance_only" };
  }
  return { ok: false, reason: "unsupported" };
}

export function parseSharedBankAlert(payloads: readonly {
  shareType?: string;
  mimeType?: string;
  value?: string;
}[]): AlertResult | null {
  if (!payloads.length) return null;
  const [selection] = payloads;
  if (payloads.length !== 1 || selection.shareType !== "text" ||
      selection.mimeType !== "text/plain" || typeof selection.value !== "string") {
    return { ok: false, reason: "unsupported" };
  }
  return parseBankAlert(selection.value);
}

export function approvedSelection(alert: ParsedAlert, sourceId: string): SelectedSms {
  return {
    kind: "sms", fingerprint: alert.fingerprint, date: alert.date,
    amount: alert.amount, direction: alert.direction, economic_type: alert.economic_type,
    ...(alert.category ? { category: alert.category } : {}),
    ...(alert.economic_type === "earning" ? { source_id: sourceId } : {}),
  };
}

export const BANK_ALERT_SAMPLE =
  "HDFC Bank: Rs.1,250.00 debited from A/c XX1234 on 13-12-26. UPI Ref 000123456789. Avl Bal Rs.9,100.00.";
