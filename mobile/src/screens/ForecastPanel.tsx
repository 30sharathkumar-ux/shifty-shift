import React, { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";

import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip, SectionCard, StatusPill } from "../components/QuickPrimitives";
import { colors, formatInr, radii } from "../theme/tokens";
import type { ForecastOverviewResponse, ForecastResponse } from "../types/api";

export function ForecastPanel({ token }: { token: string }) {
  const [horizonDays, setHorizonDays] = useState<number>(14);
  const [overview, setOverview] = useState<ForecastOverviewResponse | null>(null);
  const [savedRun, setSavedRun] = useState<ForecastResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    if (!token) return;
    setLoading(true);
    setError("");
    void api
      .getForecastOverview(token, horizonDays)
      .then((res) => {
        if (active) setOverview(res);
      })
      .catch(() => {
        if (active) setError("Could not load income & expense forecast.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token, horizonDays]);

  const handleSaveSnapshot = async () => {
    if (!token) return;
    setSaving(true);
    setError("");
    try {
      const created = await api.createForecastRun(token, horizonDays);
      setSavedRun(created);
      const updated = await api.getForecastOverview(token, horizonDays);
      setOverview(updated);
    } catch {
      setError("Failed to save forecast snapshot.");
    } finally {
      setSaving(false);
    }
  };

  const preview = savedRun && savedRun.horizon_days === horizonDays ? savedRun : overview?.preview;
  const statusTone =
    preview?.status === "ready"
      ? "success"
      : preview?.status === "sparse_fallback"
      ? "warning"
      : "danger";

  return (
    <SectionCard>
      <View style={s.rowBetween}>
        <Text style={s.title}>Income &amp; Expense Forecast</Text>
        {preview && <StatusPill label={preview.model_name} tone={statusTone} />}
      </View>
      <Text style={s.note}>
        Walk-forward backtested baselines (no look-ahead leakage). Not guaranteed income.
      </Text>

      <View style={s.chipWrap}>
        {[7, 14, 30].map((d) => (
          <QuickChip
            key={d}
            label={`${d}-day horizon`}
            selected={horizonDays === d}
            onPress={() => setHorizonDays(d)}
          />
        ))}
      </View>

      {loading && <Text style={s.note}>Evaluating historical baselines…</Text>}
      {!!error && <Text style={s.err}>{error}</Text>}

      {preview && (
        <View style={s.stack}>
          <View style={s.rowBetween}>
            <Text style={s.meta}>
              Sample: {preview.sample_active_days} active / {preview.sample_calendar_days} days · {preview.model_version}
            </Text>
            <StatusPill label={preview.mode} tone="info" />
          </View>

          <View style={s.bandGrid}>
            <View style={s.bandBox}>
              <Text style={s.bandLabel}>Projected Income ({preview.horizon_days}d)</Text>
              <Text style={s.bandVal}>₹{formatInr(preview.income_band.horizon_expected)}</Text>
              <Text style={s.meta}>
                ₹{formatInr(preview.income_band.horizon_low)} – ₹{formatInr(preview.income_band.horizon_high)}
              </Text>
            </View>
            <View style={s.bandBox}>
              <Text style={s.bandLabel}>Work Costs ({preview.horizon_days}d)</Text>
              <Text style={s.bandVal}>₹{formatInr(preview.work_expense_band.horizon_expected)}</Text>
              <Text style={s.meta}>
                ₹{formatInr(preview.work_expense_band.horizon_low)} – ₹{formatInr(preview.work_expense_band.horizon_high)}
              </Text>
            </View>
          </View>

          {(Number(preview.pending_settlements_total) > 0 || Number(preview.scheduled_obligations_total) > 0) && (
            <Text style={s.meta}>
              Separate scheduled items: +₹{formatInr(preview.pending_settlements_total)} pending settlements · −₹
              {formatInr(preview.scheduled_obligations_total)} bills due
            </Text>
          )}

          {preview.model_disabled_reason && (
            <Text style={s.warn}>{preview.model_disabled_reason}</Text>
          )}

          {preview.baseline_comparisons.length > 0 && (
            <View style={s.table}>
              <Text style={s.tableTitle}>Backtest Comparison (Out-of-Sample)</Text>
              {preview.baseline_comparisons.map((m) => (
                <View key={m.model_name} style={s.tableRow}>
                  <Text style={[s.cellName, m.selected && s.selectedText]}>
                    {m.selected ? `✓ ${m.model_name}` : m.model_name}
                  </Text>
                  <Text style={s.cellVal}>MAE ₹{formatInr(m.mae)}</Text>
                  <Text style={s.cellVal}>Cov {m.interval_coverage_pct}%</Text>
                </View>
              ))}
            </View>
          )}

          <Text style={s.disclaimer}>{preview.disclaimer}</Text>

          <PrimaryButton
            label={saving ? "Saving snapshot…" : "Save Forecast Snapshot"}
            onPress={() => {
              if (!saving) void handleSaveSnapshot();
            }}
            tone="navy"
          />

          {overview && overview.recent_runs.length > 0 && (
            <Text style={s.meta}>
              Saved snapshots: {overview.recent_runs.length} (latest hash {overview.recent_runs[0].data_snapshot_hash.slice(0, 8)})
            </Text>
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
  warn: { fontSize: 12, color: colors.amber, fontWeight: "700", lineHeight: 17 },
  disclaimer: { fontSize: 11, color: colors.textMuted, fontStyle: "italic" },
  bandGrid: { flexDirection: "row", gap: 10 },
  bandBox: {
    flex: 1,
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 10,
    gap: 2,
  },
  bandLabel: { fontSize: 11, fontWeight: "700", color: colors.textSecondary },
  bandVal: { fontSize: 17, fontWeight: "800", color: colors.text },
  table: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.sm,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 8,
    gap: 4,
  },
  tableTitle: { fontSize: 11, fontWeight: "800", color: colors.navy },
  tableRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 6 },
  cellName: { flex: 1, fontSize: 12, color: colors.textSecondary },
  selectedText: { fontWeight: "800", color: colors.emerald },
  cellVal: { fontSize: 11, fontWeight: "600", color: colors.text },
});
