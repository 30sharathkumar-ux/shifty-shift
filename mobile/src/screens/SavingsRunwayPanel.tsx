import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";

import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip, SectionCard, StatusPill } from "../components/QuickPrimitives";
import { colors, formatInr, radii } from "../theme/tokens";
import type { SavingsRunwayOut } from "../types/api";

export function SavingsRunwayPanel({ token }: { token: string }) {
  const [runway, setRunway] = useState<SavingsRunwayOut | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [essentialsOverride, setEssentialsOverride] = useState("");
  const [targetDays, setTargetDays] = useState<number>(14);

  const loadRunway = useCallback(
    async (override?: string, target?: number) => {
      if (!token) return;
      setLoading(true);
      setError("");
      try {
        const res = await api.planSavingsRunway(token, {
          daily_essentials_override: override?.trim() ? override.trim() : null,
          target_runway_days: target ?? targetDays,
        });
        setRunway(res);
      } catch {
        setError("Unable to load financial runway right now.");
      } finally {
        setLoading(false);
      }
    },
    [token, targetDays]
  );

  useEffect(() => {
    void loadRunway();
  }, [loadRunway]);

  return (
    <SectionCard accessibilityLabel="Adaptive savings and financial runway panel">
      <View style={styles.rowBetween}>
        <Text style={styles.title}>Reserve Runway & Adaptive Savings</Text>
        <StatusPill
          label={runway?.runway_status === "estimated" ? "Estimated" : "Needs Essentials Data"}
          tone={runway?.runway_status === "estimated" ? "info" : "warning"}
        />
      </View>

      <Text style={styles.helper}>
        No automatic debits or transfers. Estimate how long current reserves cover recorded daily essentials.
      </Text>

      <View style={styles.rowGap}>
        {[7, 14, 30].map((d) => (
          <QuickChip
            key={d}
            label={`${d}-Day Goal`}
            selected={targetDays === d}
            onPress={() => {
              setTargetDays(d);
              void loadRunway(essentialsOverride, d);
            }}
          />
        ))}
      </View>

      <View style={styles.inputRow}>
        <TextInput
          style={styles.input}
          value={essentialsOverride}
          onChangeText={setEssentialsOverride}
          placeholder="Correct daily essentials (INR, optional)"
          keyboardType="decimal-pad"
          accessibilityLabel="Override daily essential outflow in INR"
        />
        <PrimaryButton
          label={loading ? "Updating..." : "Recalculate"}
          onPress={() => void loadRunway(essentialsOverride, targetDays)}
          tone="navy"
          disabled={loading}
        />
      </View>

      {error ? (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{error}</Text>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Retry loading savings runway"
            onPress={() => void loadRunway()}
          >
            <Text style={styles.retryLink}>Tap to retry</Text>
          </Pressable>
        </View>
      ) : null}

      {runway ? (
        <View style={styles.cardBody}>
          <View style={styles.gridRow}>
            <View style={styles.statBox}>
              <Text style={styles.statLabel}>Available Reserve</Text>
              <Text style={styles.statVal}>₹{formatInr(runway.available_reserve_total)}</Text>
            </View>
            <View style={styles.statBox}>
              <Text style={styles.statLabel}>Estimated Runway</Text>
              <Text style={styles.statVal}>
                {runway.estimated_runway_days ? `${runway.estimated_runway_days} days` : "Unknown"}
              </Text>
            </View>
          </View>

          <Text style={styles.metaText}>
            Daily essentials baseline: {runway.daily_essential_outflow ? `₹${formatInr(runway.daily_essential_outflow)}` : "Unknown"} ({runway.denominator_source.replace(/_/g, " ")})
          </Text>
          <Text style={styles.metaText}>
            Weekly flexible plan: ₹{formatInr(runway.adaptive_plan.low_earnings_week)} (slow week) to ₹{formatInr(runway.adaptive_plan.typical_week)} (typical week)
          </Text>
          <Text style={styles.metaText}>
            Unpaid obligations: {runway.unpaid_obligations.length} (₹{formatInr(runway.unpaid_obligations_total)})
          </Text>
        </View>
      ) : !loading ? (
        <Text style={styles.metaText}>Add a reserve goal or essential expense to see your runway.</Text>
      ) : null}
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  rowGap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  title: { fontSize: 15, fontWeight: "800", color: colors.text, flex: 1 },
  helper: { fontSize: 12, color: colors.textSecondary, lineHeight: 17 },
  inputRow: { flexDirection: "row", gap: 8, alignItems: "center" },
  input: {
    flex: 1,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.md,
    paddingHorizontal: 10,
    paddingVertical: 8,
    fontSize: 13,
    backgroundColor: colors.white,
    color: colors.text,
  },
  cardBody: { gap: 6 },
  gridRow: { flexDirection: "row", gap: 8 },
  statBox: {
    flex: 1,
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.sm,
    padding: 10,
    borderWidth: 1,
    borderColor: colors.border,
  },
  statLabel: { fontSize: 11, fontWeight: "700", color: colors.textMuted },
  statVal: { fontSize: 16, fontWeight: "800", color: colors.navy, marginTop: 2 },
  metaText: { fontSize: 12, color: colors.textSecondary, lineHeight: 17 },
  errorBox: { padding: 8, backgroundColor: colors.coralBg, borderRadius: radii.sm, gap: 4 },
  errorText: { fontSize: 12, color: colors.coral, fontWeight: "600" },
  retryLink: { fontSize: 12, color: colors.accentBlue, fontWeight: "700" },
});
