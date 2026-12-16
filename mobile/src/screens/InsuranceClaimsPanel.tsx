import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { shiftShieldApi as api } from "../api/client";
import { SectionCard, StatusPill } from "../components/QuickPrimitives";
import { colors, formatInr, radii } from "../theme/tokens";
import type { CoverageInventoryOut } from "../types/api";

export function InsuranceClaimsPanel({ token }: { token: string }) {
  const [inventory, setInventory] = useState<CoverageInventoryOut | null>(null);
  const [claimCount, setClaimCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadCoverage = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      const [res, claims] = await Promise.all([
        api.getCoverageInventory(token),
        api.listClaims(token),
      ]);
      setInventory(res);
      setClaimCount(claims.length);
    } catch {
      setError("Unable to load insurance & benefit records.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadCoverage();
  }, [loadCoverage]);

  const expiringCount = inventory
    ? inventory.policies.filter((p) => p.expiry_status === "expiring_soon").length
    : 0;

  return (
    <SectionCard accessibilityLabel="Insurance coverage and claims panel">
      <View style={styles.rowBetween}>
        <Text style={styles.title}>Insurance Coverage & Claims</Text>
        <StatusPill
          label={
            inventory
              ? `${inventory.policies.length} Policy · ${claimCount} Claim`
              : "Loading..."
          }
          tone={expiringCount > 0 ? "warning" : "info"}
        />
      </View>

      {error ? (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{error}</Text>
          <Pressable accessibilityRole="button" onPress={() => void loadCoverage()}>
            <Text style={styles.retryLink}>Tap to retry</Text>
          </Pressable>
        </View>
      ) : null}

      {inventory ? (
        <View style={styles.body}>
          {inventory.duplicate_coverage_warnings.length > 0 && (
            <Text style={styles.warnText}>
              Duplicate cover check: {inventory.duplicate_coverage_warnings.join(", ")}
            </Text>
          )}
          {inventory.policies.length === 0 ? (
            <Text style={styles.metaText}>
              No policies added yet. Check official schemes below; enrollment is never automatic.
            </Text>
          ) : (
            inventory.policies.map((p) => (
              <View key={p.id} style={styles.row}>
                <View style={{ flex: 1 }}>
                  <Text style={styles.rowTitle}>
                    {p.provider_name} · ₹{formatInr(p.coverage_amount)}
                  </Text>
                  <Text style={styles.metaText}>
                    Valid until {p.effective_to} · Source: {p.source_status.replace(/_/g, " ")}
                  </Text>
                </View>
                <StatusPill
                  label={p.expiry_status.replace(/_/g, " ")}
                  tone={p.expiry_status === "active" ? "success" : "warning"}
                />
              </View>
            ))
          )}

          {inventory.benefit_discovery.slice(0, 2).map((b) => (
            <View key={b.key} style={styles.benefitBox}>
              <Text style={styles.rowTitle}>{b.title}</Text>
              <Text style={styles.metaText}>
                {b.eligibility_note} (Verify via {b.official_channel})
              </Text>
            </View>
          ))}
        </View>
      ) : loading ? (
        <Text style={styles.metaText}>Checking coverage records...</Text>
      ) : null}
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  title: { fontSize: 15, fontWeight: "800", color: colors.text, flex: 1 },
  body: { gap: 8 },
  row: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingTop: 8,
    gap: 8,
  },
  rowTitle: { fontSize: 13, fontWeight: "700", color: colors.text },
  metaText: { fontSize: 12, color: colors.textSecondary, lineHeight: 17 },
  warnText: { fontSize: 12, fontWeight: "700", color: colors.amber },
  benefitBox: {
    backgroundColor: colors.surfaceMuted,
    padding: 8,
    borderRadius: radii.sm,
    borderWidth: 1,
    borderColor: colors.border,
    gap: 2,
  },
  errorBox: { padding: 8, backgroundColor: colors.coralBg, borderRadius: radii.sm, gap: 4 },
  errorText: { fontSize: 12, color: colors.coral, fontWeight: "600" },
  retryLink: { fontSize: 12, color: colors.accentBlue, fontWeight: "700" },
});
