import type { OfferFreshness } from "./types/api";

/** Age a loaded offer against server time, independent of the device clock offset. */
export function offerFreshnessAt(
  freshness: OfferFreshness,
  expiresAt: string,
  evaluatedAt: string,
  elapsedMs: number,
): OfferFreshness {
  if (freshness !== "current") return freshness;
  const expiration = Date.parse(expiresAt);
  const current = Date.parse(evaluatedAt) + Math.max(0, elapsedMs);
  return !Number.isFinite(expiration) || !Number.isFinite(current) || current >= expiration
    ? "expired" : "current";
}
