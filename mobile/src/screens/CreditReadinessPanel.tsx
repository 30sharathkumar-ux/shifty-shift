import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, SectionCard, StatusPill } from "../components/QuickPrimitives";
import { colors, formatInr, radii } from "../theme/tokens";
import type { CreditReadinessOut, PartnerApplicationOut } from "../types/api";

export function CreditReadinessPanel({ token }: { token: string }) {
  const [readiness, setReadiness] = useState<CreditReadinessOut | null>(null);
  const [apps, setApps] = useState<PartnerApplicationOut[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [consentChecked, setConsentChecked] = useState(false);

  const loadData = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      const [r, list] = await Promise.all([
        api.getCreditReadiness(token),
        api.listPartnerApplications(token),
      ]);
      setReadiness(r);
      setApps(list);
    } catch {
      setError("Could not load credit readiness context.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleSandboxApply = async () => {
    if (!consentChecked || !token) return;
    setError("");
    try {
      await api.submitPartnerApplication(token, {
        product_type: "credit_readiness",
        partner_name: "Sandbox Regulated NBFC (Simulated)",
        requested_amount: "5000.00",
        separate_consent_confirmed: true,
        disclosure_acknowledged: true,
      });
      setConsentChecked(false);
      await loadData();
    } catch {
      setError("Sandbox partner request failed; no application submitted.");
    }
  };

  const handleWithdraw = async (id: string) => {
    if (!token) return;
    await api.withdrawPartnerApplication(token, id);
    await loadData();
  };

  return (
    <SectionCard accessibilityLabel="Credit readiness and sandbox partner workflow panel">
      <View style={styles.rowBetween}>
        <Text style={styles.title}>Credit Readiness Context</Text>
        <StatusPill
          label={readiness?.live_lending_enabled ? "Partner Enabled" : "Sandbox Only"}
          tone="info"
        />
      </View>

      {error ? (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{error}</Text>
          <Pressable accessibilityRole="button" onPress={() => void loadData()}>
            <Text style={styles.retryLink}>Tap to retry</Text>
          </Pressable>
        </View>
      ) : null}

      {readiness ? (
        <View style={styles.body}>
          <Text style={styles.metricLine}>
            30-Day Surplus Estimate: ₹{formatInr(readiness.estimated_monthly_surplus)} · Active Days: {readiness.active_days_30d}
          </Text>
          <Text style={styles.metaText}>
            Band: {readiness.affordability_band.replace(/_/g, " ")} · Verified records: {readiness.verified_record_pct}%
          </Text>
          <Text style={styles.metaText}>{readiness.partner_decision_attribution}</Text>

          <Pressable
            accessibilityRole="checkbox"
            accessibilityState={{ checked: consentChecked }}
            onPress={() => setConsentChecked((v) => !v)}
            style={styles.consentRow}
          >
            <Text style={styles.checkbox}>{consentChecked ? "[x]" : "[ ]"}</Text>
            <Text style={styles.metaText}>
              I separately consent to share a sandbox-only ₹5,000 readiness snapshot (revocable anytime).
            </Text>
          </Pressable>

          <PrimaryButton
            label="Submit Sandbox Application"
            onPress={() => void handleSandboxApply()}
            disabled={!consentChecked || loading}
            tone="navy"
          />

          {apps.length === 0 ? (
            <Text style={styles.metaText}>No sandbox partner applications submitted yet.</Text>
          ) : (
            apps.slice(0, 3).map((app) => (
              <View key={app.id} style={styles.appRow}>
                <View style={{ flex: 1 }}>
                  <Text style={styles.rowTitle}>
                    {app.partner_name} · ₹{formatInr(app.requested_amount)}
                  </Text>
                  <Text style={styles.metaText}>
                    Status: {app.status} ({app.provider_mode})
                  </Text>
                </View>
                {app.status !== "withdrawn" && (
                  <Pressable
                    accessibilityRole="button"
                    accessibilityLabel={`Withdraw application ${app.id}`}
                    style={styles.withdrawBtn}
                    onPress={() => void handleWithdraw(app.id)}
                  >
                    <Text style={styles.withdrawText}>Withdraw</Text>
                  </Pressable>
                )}
              </View>
            ))
          )}
        </View>
      ) : loading ? (
        <Text style={styles.metaText}>Loading transparent affordability metrics...</Text>
      ) : null}
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  title: { fontSize: 15, fontWeight: "800", color: colors.text, flex: 1 },
  body: { gap: 8 },
  metricLine: { fontSize: 13, fontWeight: "700", color: colors.navy },
  metaText: { fontSize: 12, color: colors.textSecondary, lineHeight: 17, flex: 1 },
  consentRow: { flexDirection: "row", alignItems: "flex-start", gap: 8, paddingVertical: 4 },
  checkbox: { fontSize: 13, fontWeight: "800", color: colors.navy },
  appRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    gap: 8,
  },
  rowTitle: { fontSize: 13, fontWeight: "700", color: colors.text },
  withdrawBtn: {
    backgroundColor: colors.coralBg,
    borderWidth: 1,
    borderColor: colors.coralBorder,
    borderRadius: radii.sm,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  withdrawText: { fontSize: 11, fontWeight: "700", color: colors.coral },
  errorBox: { padding: 8, backgroundColor: colors.coralBg, borderRadius: radii.sm, gap: 4 },
  errorText: { fontSize: 12, color: colors.coral, fontWeight: "600" },
  retryLink: { fontSize: 12, color: colors.accentBlue, fontWeight: "700" },
});
