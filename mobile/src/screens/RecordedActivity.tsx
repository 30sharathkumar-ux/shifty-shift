import React, { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip, SectionCard } from "../components/QuickPrimitives";
import { colors, radii } from "../theme/tokens";
import type { ActivityEntry, ActivityFilter, ActivityMetric, ActivityPeriod, RecordedActivity } from "../types/api";
import { Details } from "./LedgerEvidence";

export const activityLabels: Record<ActivityMetric, string> = {
  earned_income: "Earned income",
  received_cash: "Received cash",
  work_costs: "Recorded work costs",
  net_work_earnings: "Net work earnings",
  personal_spending: "Personal spending",
  remaining_recorded_cash: "Remaining recorded cash",
};

const metrics = Object.keys(activityLabels) as ActivityMetric[];
const PAGE = 20;

export function recentActivityPeriod(): ActivityPeriod {
  // Kolkata is UTC+05:30 year-round. Shift the clock before taking calendar dates.
  const local = new Date(Date.now() + (5 * 60 + 30) * 60_000);
  const end_date = local.toISOString().slice(0, 10);
  local.setUTCDate(local.getUTCDate() - 29);
  return { start_date: local.toISOString().slice(0, 10), end_date };
}

export function activityMoney(value: string | null, currency = "INR"): string {
  if (value === null) return "Unknown";
  const [integer, fraction = "00"] = value.replace(/^-/, "").split(".");
  const last = integer.slice(-3);
  const leading = integer.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",");
  const printed = (leading ? leading + "," : "") + last + "." + fraction;
  return (value.startsWith("-") ? "−" : "") + (currency === "INR" ? "₹" : currency + " ") + printed;
}

export function useRecordedActivity(token: string, period: ActivityPeriod, generation = 0) {
  const { start_date, end_date } = period;
  const [state, setState] = useState<{ data?: RecordedActivity; error?: string }>({});
  useEffect(() => {
    let current = true;
    setState({});
    if (!token) return;
    void api.recordedActivity(token, { start_date, end_date }).then(data => {
      if (current) setState({ data });
    }).catch(() => { if (current) setState({ error: "Could not load the recorded activity." }); });
    return () => { current = false; };
  }, [token, start_date, end_date, generation]);
  const matchesPeriod = state.data?.start_date === start_date && state.data?.end_date === end_date;
  return { data: matchesPeriod ? state.data : undefined, error: state.error };
}

function workCostsNote(data: RecordedActivity) {
  if (!data.missing_inputs.includes("work_expenses")) return null;
  return "Work expenses unknown";
}

export function ActivityCards({ data, onOpen }: { data: RecordedActivity; onOpen: (filter: ActivityFilter) => void }) {
  return <View style={s.stack}>
    <Text style={s.note}>{data.start_date} to {data.end_date} · India time · Recorded activity</Text>
    <View style={s.cards}>
      {metrics.filter(metric => metric !== "net_work_earnings").map(metric => <Pressable key={metric}
        accessibilityRole="button" accessibilityLabel={activityLabels[metric]} style={s.card}
        onPress={() => onOpen({ start_date: data.start_date, end_date: data.end_date, metric })}>
        <Text style={s.label}>{activityLabels[metric]}</Text>
        <Text style={s.value}>{activityMoney(data[metric].amount, data.currency)}</Text>
        {metric === "work_costs" && data[metric].amount !== null && workCostsNote(data) &&
          <Text style={s.note}>{workCostsNote(data)}</Text>}
      </Pressable>)}
    </View>
    <Text style={s.note}>Recorded cash reflects tracked inflows and outflows in this period. Account coverage is unknown.</Text>
  </View>;
}

export function ActivityDrilldown({ token, initialFilter, onPosted }: {
  token: string;
  initialFilter?: ActivityFilter;
  onPosted: () => Promise<void>;
}) {
  const [period, setPeriod] = useState<ActivityPeriod>(() => initialFilter
    ? { start_date: initialFilter.start_date, end_date: initialFilter.end_date }
    : recentActivityPeriod());
  const [filter, setFilter] = useState<ActivityFilter>(() => initialFilter || { ...period, metric: "earned_income" });
  const [open, setOpen] = useState(Boolean(initialFilter));
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<{ filter: ActivityFilter; offset: number; entries: ActivityEntry[] }>();
  const [selected, setSelected] = useState<string>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [generation, setGeneration] = useState(0);
  const { data } = useRecordedActivity(open ? token : "", filter, generation);
  const currentPage = page?.filter === filter && page.offset === offset ? page : undefined;
  const entries = currentPage?.entries ?? [];

  useEffect(() => {
    if (!open || !token) return;
    let current = true;
    setLoading(true);
    setPage(undefined);
    setSelected(undefined);
    setError("");
    void api.activityTransactions(token, filter, { offset, limit: PAGE + 1 }).then(data => {
      if (current) setPage({ filter, offset, entries: data });
    }).catch(() => {
      if (current) setError("Use an ordered date range of up to 366 days, or retry the request.");
    }).finally(() => {
      if (current) setLoading(false);
    });
    return () => { current = false; };
  }, [token, open, filter, offset, generation]);

  return <SectionCard>
    <Text style={s.label}>Activity drill-down</Text>
    <QuickChip label={open ? "Close activity drill-down" : "Review activity"} selected={open} onPress={() => setOpen(!open)} />
    {open && <>
      <View style={s.cards}>
        <TextInput accessibilityLabel="Activity start date" placeholder="Start YYYY-MM-DD" value={period.start_date}
          onChangeText={start_date => setPeriod({ ...period, start_date })} style={s.field} />
        <TextInput accessibilityLabel="Activity end date" placeholder="End YYYY-MM-DD" value={period.end_date}
          onChangeText={end_date => setPeriod({ ...period, end_date })} style={s.field} />
      </View>
      <PrimaryButton label="Apply activity dates" onPress={() => {
        setFilter({ ...period, metric: filter.metric });
        setOffset(0);
      }} />
      <View style={s.cards}>{metrics.map(metric =>
        <QuickChip label={activityLabels[metric]} key={metric} selected={metric === filter.metric}
          onPress={() => { setFilter({ ...filter, metric }); setOffset(0); }} />)}
      </View>
      <Text style={s.note}>{activityLabels[filter.metric]} · {filter.start_date} to {filter.end_date} · India time</Text>
      {data && <>
        <Text style={s.value}>{activityMoney(data[filter.metric].amount, data.currency)}</Text>
        {filter.metric === "earned_income" && data.base_earnings !== null &&
          <Text style={s.note}>Base {activityMoney(data.base_earnings)} · Incentives {activityMoney(data.incentives)} · Tips {activityMoney(data.tips)}</Text>}
        {(filter.metric === "work_costs" || filter.metric === "net_work_earnings") &&
          <Text style={s.note}>Platform deductions {activityMoney(data.recorded_platform_deductions)} · Work expenses {activityMoney(data.recorded_work_expenses)}</Text>}
        {filter.metric === "remaining_recorded_cash" && data.cash_adjustments !== null &&
          <Text style={s.note}>Net refunds, reversals and financing {activityMoney(data.cash_adjustments)}</Text>}
      </>}
      {loading ? <Text>Loading activity…</Text> : error ? <Text accessibilityLiveRegion="polite">{error}</Text>
        : currentPage && entries.length === 0 ? <Text>No contributing records in this period.</Text> : null}
      {entries.slice(0, PAGE).map(row => <View key={row.transaction_id} style={s.entry}>
        <Text>{row.date} · {row.category || row.economic_type.replace(/_/g, " ")} · {activityMoney(row.contribution)}</Text>
        <QuickChip label={row.transaction_id === selected ? "Close evidence" : "View source evidence"}
          selected={row.transaction_id === selected}
          onPress={() => setSelected(selected === row.transaction_id ? undefined : row.transaction_id)} />
        {row.transaction_id === selected && <Details token={token} id={row.transaction_id} onPosted={async () => {
          await onPosted();
          setGeneration(value => value + 1);
        }} />}
      </View>)}
      <View style={s.cards}>
        {offset > 0 && <QuickChip label="Previous activity" selected={false} onPress={() => setOffset(offset - PAGE)} />}
        {entries.length > PAGE && <QuickChip label="Next activity" selected={false} onPress={() => setOffset(offset + PAGE)} />}
      </View>
    </>}
  </SectionCard>;
}

const s = StyleSheet.create({
  stack: { gap: 8 },
  cards: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  card: { flexGrow: 1, flexBasis: "44%", padding: 12, gap: 4, borderRadius: radii.md, backgroundColor: colors.white,
    borderColor: colors.border, borderWidth: 1 },
  label: { fontWeight: "700", color: colors.navy },
  value: { fontWeight: "700", fontSize: 19, color: colors.navy },
  note: { fontSize: 12, color: colors.textSecondary },
  field: { flex: 1, borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, padding: 8, minWidth: 120 },
  entry: { borderTopWidth: 1, borderColor: colors.border, paddingTop: 8, gap: 6 },
});
