import React, { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { shiftShieldApi as api } from "../api/client";
import { SectionCard, StatusPill } from "../components/QuickPrimitives";
import { colors, radii } from "../theme/tokens";
import type { TrustDashboardOut } from "../types/api";

export function TrustDashboardPanel({ token }: { token: string }) {
  const [dashboard, setDashboard] = useState<TrustDashboardOut | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadTrust = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      const res = await api.getTrustDashboard(token);
      setDashboard(res);
    } catch {
      setError("Could not load trust & case dashboard.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadTrust();
  }, [loadTrust]);

  return (
    <SectionCard accessibilityLabel="Trust, consent, and grievance case dashboard">
      <View style={styles.rowBetween}>
        <Text style={styles.title}>Trust Dashboard & Official Channels</Text>
        <StatusPill
          label={dashboard ? `${dashboard.open_cases_count} Open Case` : "Trust Controls"}
          tone={dashboard && dashboard.open_cases_count > 0 ? "warning" : "success"}
        />
      </View>

      {error ? (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{error}</Text>
          <Pressable accessibilityRole="button" onPress={() => void loadTrust()}>
            <Text style={styles.retryLink}>Tap to retry</Text>
          </Pressable>
        </View>
      ) : null}

      {dashboard ? (
        <View style={styles.body}>
          <Text style={styles.metaText}>
            Active Permissions: {dashboard.active_consents_count} · Turned Off: {dashboard.revoked_consents_count} · Activity Records: {dashboard.audit_events_count}
          </Text>
          <Text style={styles.metaText}>
            Official Escalation: {dashboard.official_escalation_channels.join(" · ")}
          </Text>
          {dashboard.cases.length === 0 ? (
            <Text style={styles.metaText}>
              No persistent dispute cases yet. Suspicious messages are never guaranteed safe automatically.
            </Text>
          ) : (
            dashboard.cases.slice(0, 3).map((c) => (
              <View key={c.id} style={styles.caseRow}>
                <Text style={styles.rowTitle}>{c.subject}</Text>
                <Text style={styles.metaText}>
                  {c.responsible_institution} · Status: {c.status.replace(/_/g, " ")}
                </Text>
              </View>
            ))
          )}
        </View>
      ) : loading ? (
        <Text style={styles.metaText}>Loading trust controls...</Text>
      ) : null}
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  title: { fontSize: 15, fontWeight: "800", color: colors.text, flex: 1 },
  body: { gap: 6 },
  rowTitle: { fontSize: 13, fontWeight: "700", color: colors.text },
  metaText: { fontSize: 12, color: colors.textSecondary, lineHeight: 17 },
  caseRow: {
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingTop: 6,
    gap: 2,
  },
  errorBox: { padding: 8, backgroundColor: colors.coralBg, borderRadius: radii.sm, gap: 4 },
  errorText: { fontSize: 12, color: colors.coral, fontWeight: "600" },
  retryLink: { fontSize: 12, color: colors.accentBlue, fontWeight: "700" },
});
