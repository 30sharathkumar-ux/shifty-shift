import React, { useEffect, useState } from "react";
import { Platform, StyleSheet, Text, TextInput, View } from "react-native";

import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip, SectionCard, StatusPill } from "../components/QuickPrimitives";
import { colors, formatInr, radii } from "../theme/tokens";
import type {
  PassportExportOut,
  PassportPreviewOut,
  PassportRecordSummary,
} from "../types/api";

export function PassportPanel({ token }: { token: string }) {
  const [daysWindow, setDaysWindow] = useState<7 | 30 | 90>(30);
  const [preview, setPreview] = useState<PassportPreviewOut | null>(null);
  const [exportsList, setExportsList] = useState<PassportRecordSummary[]>([]);
  const [lastExport, setLastExport] = useState<PassportExportOut | null>(null);
  const [purpose, setPurpose] = useState("credit_readiness");
  const [expiresHours, setExpiresHours] = useState(72);
  const [reviewed, setReviewed] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadPreviewAndExports = async (days: number) => {
    if (!token) return;
    setLoading(true);
    setError("");
    const end = new Date().toISOString().slice(0, 10);
    const start = new Date(Date.now() - (days - 1) * 86400_000).toISOString().slice(0, 10);
    try {
      const [pv, list] = await Promise.all([
        api.previewPassport(token, start, end),
        api.listPassportExports(token),
      ]);
      setPreview(pv);
      setExportsList(list);
    } catch {
      setError("Could not load Income Passport preview.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadPreviewAndExports(daysWindow);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, daysWindow]);

  const handleExport = async () => {
    if (!token || !preview) return;
    setError("");
    try {
      const res = await api.exportPassport(token, {
        period_start: preview.period_start,
        period_end: preview.period_end,
        purpose: purpose.trim() || "credit_readiness",
        expires_in_hours: expiresHours,
        worker_reviewed: reviewed,
      });
      setLastExport(res);
      setReviewed(false);
      await loadPreviewAndExports(daysWindow);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not export Income Passport.");
    }
  };

  const handleRevoke = async (passportId: string) => {
    if (!token) return;
    setError("");
    try {
      await api.revokePassport(token, passportId);
      await loadPreviewAndExports(daysWindow);
    } catch {
      setError("Could not revoke Income Passport.");
    }
  };

  const handleDownloadCsv = () => {
    if (Platform.OS === "web" && lastExport && typeof document !== "undefined") {
      const blob = new Blob([lastExport.csv_export], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `shiftshield-passport-${lastExport.passport_id.slice(0, 8)}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    }
  };

  return (
    <SectionCard>
      <View style={s.rowBetween}>
        <Text style={s.title}>Worker Income Passport</Text>
        {preview && (
          <StatusPill
            label={preview.is_synthetic ? "SYNTHETIC DEMO" : preview.overall_verification_status}
            tone={preview.is_synthetic ? "warning" : "info"}
          />
        )}
      </View>
      <Text style={s.note}>
        Redacted, revocable earnings proof reconciled to confirmed ledger totals — never shares raw SMS or creates a universal ID.
      </Text>

      <View style={s.chipWrap}>
        {([7, 30, 90] as const).map((d) => (
          <QuickChip
            key={d}
            label={`${d}d window`}
            selected={daysWindow === d}
            onPress={() => setDaysWindow(d)}
          />
        ))}
      </View>

      {loading && <Text style={s.note}>Preparing Income Passport preview…</Text>}
      {!!error && <Text style={s.err}>{error}</Text>}

      {preview && (
        <View style={s.stack}>
          <View style={s.grid}>
            <View style={s.box}>
              <Text style={s.boxLabel}>Earned (Net)</Text>
              <Text style={s.boxVal}>₹{formatInr(preview.earned_net)}</Text>
            </View>
            <View style={s.box}>
              <Text style={s.boxLabel}>Received Cash</Text>
              <Text style={s.boxVal}>₹{formatInr(preview.received_cash)}</Text>
            </View>
            <View style={s.box}>
              <Text style={s.boxLabel}>Net Work</Text>
              <Text style={s.boxVal}>₹{formatInr(preview.net_work_earnings)}</Text>
            </View>
          </View>

          <Text style={s.meta}>
            Coverage: {preview.coverage_days_with_records}/{preview.total_period_days} days · Status:{" "}
            {preview.overall_verification_status}
          </Text>

          {preview.missing_data_disclosures.map((d, idx) => (
            <Text key={idx} style={s.warn}>
              • {d}
            </Text>
          ))}

          <View style={s.rowBetween}>
            <Text style={s.meta}>Share Purpose:</Text>
            <TextInput
              style={s.input}
              value={purpose}
              onChangeText={setPurpose}
              placeholder="e.g. credit_readiness"
            />
          </View>

          <View style={s.chipWrap}>
            {[24, 72, 168].map((h) => (
              <QuickChip
                key={h}
                label={`Expires in ${h}h`}
                selected={expiresHours === h}
                onPress={() => setExpiresHours(h)}
              />
            ))}
            <QuickChip
              label={reviewed ? "✓ I reviewed redacted data" : "Tap to confirm review"}
              selected={reviewed}
              onPress={() => setReviewed((v) => !v)}
            />
          </View>

          <PrimaryButton
            label="Export & Create Expiring Share Link"
            onPress={() => {
              void handleExport();
            }}
            tone="navy"
          />

          {lastExport && (
            <View style={s.exportBox}>
              <Text style={s.exportTitle}>Active Share Link (expires {lastExport.expires_at.slice(0, 16)} UTC)</Text>
              <Text style={s.meta}>{lastExport.share_url}</Text>
              {Platform.OS === "web" && (
                <QuickChip label="Download Redacted .CSV" selected={false} onPress={handleDownloadCsv} />
              )}
            </View>
          )}

          {exportsList.length > 0 && (
            <View style={s.stack}>
              <Text style={s.exportTitle}>Shared Passports ({exportsList.length})</Text>
              {exportsList.slice(0, 4).map((item) => (
                <View key={item.passport_id} style={s.rowBetween}>
                  <Text style={s.meta}>
                    {item.purpose} · {item.status.toUpperCase()}
                  </Text>
                  {item.status === "active" && (
                    <QuickChip
                      label="Revoke"
                      selected={false}
                      onPress={() => {
                        void handleRevoke(item.passport_id);
                      }}
                    />
                  )}
                </View>
              ))}
            </View>
          )}
        </View>
      )}
    </SectionCard>
  );
}

const s = StyleSheet.create({
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  chipWrap: { flexDirection: "row", flexWrap: "wrap", gap: 7 },
  stack: { gap: 8 },
  title: { fontSize: 15, fontWeight: "800", color: colors.text },
  note: { fontSize: 12, color: colors.textSecondary, lineHeight: 17 },
  meta: { fontSize: 12, color: colors.textMuted },
  err: { fontSize: 12, color: colors.coral, fontWeight: "600" },
  warn: { fontSize: 12, color: colors.amber, fontWeight: "600", lineHeight: 17 },
  grid: { flexDirection: "row", gap: 8 },
  box: {
    flex: 1,
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.sm,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 8,
    gap: 2,
  },
  boxLabel: { fontSize: 11, fontWeight: "700", color: colors.textSecondary },
  boxVal: { fontSize: 14, fontWeight: "800", color: colors.text },
  input: {
    flex: 1,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.sm,
    paddingHorizontal: 10,
    paddingVertical: 6,
    fontSize: 13,
    backgroundColor: colors.white,
    color: colors.text,
  },
  exportBox: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.sm,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 10,
    gap: 6,
  },
  exportTitle: { fontSize: 12, fontWeight: "800", color: colors.navy },
});
