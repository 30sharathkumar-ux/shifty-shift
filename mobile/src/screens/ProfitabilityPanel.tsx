import React, { useEffect, useRef, useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip, SectionCard } from "../components/QuickPrimitives";
import { changeKey } from "../ingestion/reconciliation";
import { colors, radii } from "../theme/tokens";
import type {
  ActivityPeriod, IncomeSource, IncentiveContext, PlatformProfitability, ProfitabilityReport,
  WorkEntry, WorkSession, WorkSessionInput,
} from "../types/api";
import { activityMoney, recentActivityPeriod } from "./RecordedActivity";

const PAGE = 20;
const isoDate = /^\d{4}-\d{2}-\d{2}$/;
const hhmm = /^(?:[01]\d|2[0-3]):[0-5]\d$/;
const distance = /^(0|[1-9]\d{0,5})(?:\.\d{1,3})?$/;
const contexts: Record<IncentiveContext, string> = {
  unknown: "Conditions unknown", standard: "Standard pay", time_limited: "Time-limited incentive",
  target_based: "Target-based incentive", other: "Other known conditions",
};

const indiaTime = (instant: string) => new Date(instant).toLocaleTimeString("en-GB", {
  timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});
const nextDay = (value: string) => {
  const date = new Date(value + "T00:00:00Z");
  if (!Number.isFinite(date.getTime())) return value;
  date.setUTCDate(date.getUTCDate() + 1);
  return date.toISOString().slice(0, 10);
};
const money = (amount: string | null) => amount === null ? "Unavailable" : activityMoney(amount);

type Props = { token: string; sources: IncomeSource[] };

export function ProfitabilityPanel(props: Props) {
  const [tab, setTab] = useState<"sessions" | "compare">();
  return <SectionCard>
    <Text style={s.title}>Work sessions and profitability</Text>
    <View style={s.wrap}>
      <QuickChip label="Work sessions" selected={tab === "sessions"}
        onPress={() => setTab(tab === "sessions" ? undefined : "sessions")} />
      <QuickChip label="Compare historical platforms" selected={tab === "compare"}
        onPress={() => setTab(tab === "compare" ? undefined : "compare")} />
    </View>
    {tab === "sessions" && <Sessions {...props} />}
    {tab === "compare" && <Comparison {...props} />}
  </SectionCard>;
}

function Sessions({ token, sources }: Props) {
  const [rows, setRows] = useState<WorkSession[]>([]);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [form, setForm] = useState<WorkSession | "new">();
  const [removing, setRemoving] = useState<{ row: WorkSession; key: string }>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let current = true;
    void api.workSessions(token, { offset, limit: PAGE + 1 }).then(data => {
      if (current) setRows(data);
    }).catch(() => { if (current) setNotice("Could not load sessions."); });
    return () => { current = false; };
  }, [token, offset, revision]);

  function changed(message: string) {
    setNotice(message);
    setForm(undefined);
    setRemoving(undefined);
    setOffset(0);
    setRevision(value => value + 1);
  }

  async function remove() {
    if (!removing || busy) return;
    setBusy(true);
    try {
      await api.voidWorkSession(token, removing.row, removing.key);
      changed("Session removed. Its ledger entries are available to assign again.");
    } catch { setNotice("Could not remove the session. Open the latest record and retry."); }
    finally { setBusy(false); }
  }

  return <View style={s.stack}>
    {!!notice && <Text accessibilityLiveRegion="polite">{notice}</Text>}
    {!form && <PrimaryButton label="Log a work session" disabled={!sources.length} onPress={() => {
      setNotice(""); setRemoving(undefined); setForm("new");
    }} />}
    {form && <SessionForm key={form === "new" ? "new" : form.id} token={token} sources={sources}
      editing={form === "new" ? undefined : form} onCancel={() => setForm(undefined)}
      onSaved={() => changed("Work session confirmed.")} />}
    {!rows.length && !form && <Text>No confirmed work sessions.</Text>}
    {rows.slice(0, PAGE).map(row => <View key={row.id} style={s.line}>
      <Text style={s.title}>{sources.find(source => source.id === row.source_id)?.source_name || "Platform"} · {row.work_date}</Text>
      <Text>{row.started_at && row.ended_at ? indiaTime(row.started_at) + " to " + indiaTime(row.ended_at) + " India time"
        : "Work hours unknown"} · {row.distance_km === null ? "Distance unknown" : row.distance_km + " km"}</Text>
      <Text>{contexts[row.incentive_context]} · {row.entries.filter(entry => entry.status === "posted").length} active assignments</Text>
      <View style={s.wrap}>
        <QuickChip label="Edit session" selected={form !== "new" && form?.id === row.id}
          onPress={() => { setRemoving(undefined); setForm(row); }} />
        <QuickChip label="Remove session" selected={removing?.row.id === row.id}
          onPress={() => { setForm(undefined); setRemoving({ row, key: changeKey() }); }} />
      </View>
      {removing?.row.id === row.id && <View style={s.stack}>
        <Text>Remove this session and release its assigned ledger entries?</Text>
        <PrimaryButton label="Confirm session removal" disabled={busy} onPress={remove} />
        <QuickChip label="Cancel removal" selected={false} onPress={() => setRemoving(undefined)} />
      </View>}
    </View>)}
    <View style={s.wrap}>
      {offset > 0 && <QuickChip label="Previous sessions" selected={false} onPress={() => setOffset(offset - PAGE)} />}
      {rows.length > PAGE && <QuickChip label="Next sessions" selected={false} onPress={() => setOffset(offset + PAGE)} />}
    </View>
  </View>;
}

function SessionForm({ token, sources, editing, onSaved, onCancel }: Props & {
  editing?: WorkSession;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [sourceId, setSourceId] = useState(editing?.source_id || sources[0]?.id || "");
  const [date, setDate] = useState(editing?.work_date || recentActivityPeriod().end_date);
  const [start, setStart] = useState(editing?.started_at ? indiaTime(editing.started_at) : "");
  const [end, setEnd] = useState(editing?.ended_at ? indiaTime(editing.ended_at) : "");
  const [km, setKm] = useState(editing?.distance_km || "");
  const [reviewed, setReviewed] = useState(editing?.costs_reviewed ?? false);
  const [context, setContext] = useState<IncentiveContext>(editing?.incentive_context || "unknown");
  const [chosen, setChosen] = useState<WorkEntry[]>(editing?.entries.filter(item => item.status === "posted") || []);
  const [options, setOptions] = useState<WorkEntry[]>([]);
  const [page, setPage] = useState(0);
  const [looking, setLooking] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const sequence = useRef(0);
  const operation = useRef<{ signature: string; key: string } | undefined>(undefined);
  const valid = !!sourceId && isoDate.test(date) && ((!start && !end) || (hhmm.test(start) && hhmm.test(end) && start !== end))
    && (!km || distance.test(km));

  function resetOptions() {
    sequence.current++;
    setOptions([]); setPage(0); setChosen([]); setNotice(""); setLooking(false);
  }

  async function load(offset: number) {
    const generation = ++sequence.current;
    setLooking(true);
    setNotice("");
    try {
      const data = await api.workSessionOptions(token, sourceId, date, { offset, limit: PAGE + 1 }, editing?.id);
      if (generation === sequence.current) {
        setOptions(data); setPage(offset);
        if (!data.length) setNotice("No eligible ledger entries for this platform and day.");
      }
    } catch { if (generation === sequence.current) setNotice("Could not load ledger entries."); }
    finally { if (generation === sequence.current) setLooking(false); }
  }

  function toggle(item: WorkEntry) {
    setChosen(previous => previous.some(entry => entry.id === item.id)
      ? previous.filter(entry => entry.id !== item.id) : [...previous, item]);
  }

  async function save() {
    if (!valid || saving) return;
    const endDate = start && end && end < start ? nextDay(date) : date;
    const sameTimes = editing && editing.work_date === date
      && (editing.started_at ? indiaTime(editing.started_at) : "") === start
      && (editing.ended_at ? indiaTime(editing.ended_at) : "") === end;
    const data: WorkSessionInput = {
      source_id: sourceId, work_date: date,
      started_at: sameTimes ? editing.started_at : start ? date + "T" + start + ":00+05:30" : null,
      ended_at: sameTimes ? editing.ended_at : end ? endDate + "T" + end + ":00+05:30" : null,
      distance_km: km || null,
      costs_reviewed: reviewed, incentive_context: context, confirmed: true,
      earning_ids: chosen.filter(item => item.economic_type === "earning").map(item => item.id),
      expense_ids: chosen.filter(item => item.economic_type === "expense").map(item => item.id),
    };
    const signature = JSON.stringify(data);
    if (operation.current?.signature !== signature) operation.current = { signature, key: changeKey() };
    setSaving(true);
    try { await api.saveWorkSession(token, data, operation.current.key, editing); onSaved(); }
    catch { setNotice("Could not save the session. Check dates, overlapping shifts and existing ledger assignments."); }
    finally { setSaving(false); }
  }

  return <View style={s.line}>
    <Text style={s.title}>{editing ? "Correct work session" : "Confirm a completed work session"}</Text>
    <View style={s.wrap}>{sources.map(source => <QuickChip key={source.id} label={source.source_name}
      selected={sourceId === source.id} onPress={() => {
        if (sourceId !== source.id) { setSourceId(source.id); resetOptions(); }
      }} />)}</View>
    <View style={s.wrap}>
      <TextInput style={s.field} accessibilityLabel="Work date" value={date} placeholder="YYYY-MM-DD"
        onChangeText={value => { setDate(value); resetOptions(); }} />
      <TextInput style={s.field} accessibilityLabel="Shift start India time" value={start} onChangeText={setStart} placeholder="Start HH:MM" />
      <TextInput style={s.field} accessibilityLabel="Shift end India time" value={end} onChangeText={setEnd} placeholder="End HH:MM" />
      <TextInput style={s.field} accessibilityLabel="Distance in km" value={km} onChangeText={setKm}
        placeholder="Optional km" keyboardType="decimal-pad" />
    </View>
    <Text style={s.note}>Use India time. Leave both times blank when work hours are unknown.</Text>
    <Text style={s.title}>Incentive conditions</Text>
    <View style={s.wrap}>{(Object.keys(contexts) as IncentiveContext[]).map(value => <QuickChip key={value}
      label={contexts[value]} selected={context === value} onPress={() => setContext(value)} />)}</View>
    <QuickChip label="I reviewed work costs" selected={reviewed} onPress={() => setReviewed(!reviewed)} />
    <Text style={s.note}>Assign a cost only when it belongs to this session. Leave shared costs unassigned.</Text>
    <PrimaryButton label="Find ledger entries" disabled={looking || !sourceId || !isoDate.test(date)} onPress={() => load(0)} />
    {!!chosen.length && <Text>{chosen.filter(item => item.economic_type === "earning").length} earnings ·
      {" "}{chosen.filter(item => item.economic_type === "expense").length} work expenses selected</Text>}
    {[...new Map([...options.slice(0, PAGE), ...chosen].map(item => [item.id, item])).values()].map(item =>
      <QuickChip key={item.id} label={(item.category || item.economic_type) + " · " + activityMoney(item.amount) + " · " + item.id.slice(0, 8)}
        selected={chosen.some(value => value.id === item.id)} onPress={() => toggle(item)} />)}
    <View style={s.wrap}>
      {page > 0 && <QuickChip label="Previous ledger entries" selected={false} onPress={() => load(page - PAGE)} />}
      {options.length > PAGE && <QuickChip label="Next ledger entries" selected={false} onPress={() => load(page + PAGE)} />}
    </View>
    {!!notice && <Text accessibilityLiveRegion="polite">{notice}</Text>}
    <PrimaryButton label={editing ? "Confirm session correction" : "Confirm work session"}
      disabled={!valid || saving} onPress={save} />
    <QuickChip label="Cancel session edit" selected={false} onPress={onCancel} />
  </View>;
}

function PlatformSample({ row, matched = false }: { row: PlatformProfitability; matched?: boolean }) {
  const data = row.activity;
  return <View style={s.line}>
    <Text style={s.title}>{row.source_name}</Text>
    <Text>{data.sessions} sessions across {data.dates} dates · {data.sessions_with_earnings} with earnings</Text>
    <Text>Earned {money(data.gross_earned)} · Incentives {money(data.incentives)} · Platform deductions {money(data.platform_deductions)}</Text>
    <Text>Assigned work costs {money(data.assigned_operating_costs)} · Net after assigned costs {money(data.net_after_assigned_costs)}</Text>
    <Text>Net per hour {money(data.net_per_hour)} · Net per km {money(data.net_per_km)}</Text>
    <Text style={s.note}>{data.sessions_with_hours}/{data.sessions} with hours · {data.sessions_with_distance}/{data.sessions} with distance ·
      {" "}{data.sessions_with_reviewed_costs}/{data.sessions} with reviewed costs</Text>
    {data.minimum_session_net_per_hour !== null && <Text style={s.note}>
      Observed hourly range {money(data.minimum_session_net_per_hour)} to {money(data.maximum_session_net_per_hour)}
    </Text>}
    {!!data.incentive_contexts.length && <Text style={s.note}>{data.incentive_contexts.map(value => contexts[value]).join(" · ")}</Text>}
    <Text style={s.note}>Median received days relative to due date {data.median_days_after_due ?? "Unavailable"} · {data.payout_delay_samples} fully linked payouts</Text>
    {!matched && row.unassigned_earnings > 0 && <Text>Unassigned earnings {activityMoney(row.unassigned_gross)} · {row.unassigned_earnings} records</Text>}
  </View>;
}

function Comparison({ token, sources }: Props) {
  const [period, setPeriod] = useState(recentActivityPeriod);
  const [pair, setPair] = useState<string[]>([]);
  const [report, setReport] = useState<ProfitabilityReport>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  async function compare() {
    setBusy(true);
    setNotice("");
    setReport(undefined);
    try {
      setReport(await api.profitability(token, period, pair.length === 2 ? [pair[0], pair[1]] : undefined));
    } catch { setNotice("Could not load history. Check the dates and refresh."); }
    finally { setBusy(false); }
  }

  return <View style={s.stack}>
    <View style={s.wrap}>
      <TextInput style={s.field} accessibilityLabel="Profitability start date" value={period.start_date}
        onChangeText={start_date => setPeriod({ ...period, start_date })} placeholder="Start YYYY-MM-DD" />
      <TextInput style={s.field} accessibilityLabel="Profitability end date" value={period.end_date}
        onChangeText={end_date => setPeriod({ ...period, end_date })} placeholder="End YYYY-MM-DD" />
    </View>
    <Text>Select two platforms for a matched comparison, or view all of your recorded activity.</Text>
    <View style={s.wrap}>{sources.map(source => <QuickChip key={source.id} label={source.source_name}
      selected={pair.includes(source.id)}
      onPress={() => setPair(current => current.includes(source.id) ? current.filter(id => id !== source.id)
        : current.length < 2 ? [...current, source.id] : [current[1], source.id])} />)}</View>
    <PrimaryButton label="Show profitability history" onPress={compare}
      disabled={busy || pair.length === 1 || !isoDate.test(period.start_date) || !isoDate.test(period.end_date)} />
    {!!notice && <Text accessibilityLiveRegion="polite">{notice}</Text>}
    {report && <>
      <Text>{report.start_date} to {report.end_date} · India time</Text>
      <Text>Unallocated work costs {activityMoney(report.unallocated_operating_costs)} · {report.unallocated_cost_records} records</Text>
      {report.comparison && <View style={s.line}>
        <Text style={s.title}>Matched platform observations</Text>
        <Text>{report.comparison.matched_dates} shared dates · {report.comparison.windows.length} matching windows</Text>
        <Text style={s.note}>{report.comparison.sample === "insufficient"
          ? "Insufficient comparable observations. At least two shared dates are required for matched rates."
          : "Limited observational sample. Rates use the matched windows and recorded costs."}</Text>
        {report.comparison.windows.map((item, index) => <Text key={index} style={s.note}>
          {item.work_date} · {item.time_band} · {contexts[item.incentive_context]} ·
          {" "}{item.recorded_incentives ? "Recorded incentives" : "No incentives recorded"}
        </Text>)}
        {report.comparison.platforms.map(row => <PlatformSample key={row.source_id} row={row} matched />)}
      </View>}
      <Text style={s.title}>Recorded sessions by platform</Text>
      {report.platforms.map(row => <PlatformSample key={row.source_id} row={row} />)}
    </>}
  </View>;
}

const s = StyleSheet.create({
  title: { fontWeight: "700", color: colors.navy },
  note: { fontSize: 12, color: colors.textSecondary },
  stack: { gap: 8 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  line: { borderTopWidth: 1, borderColor: colors.border, paddingTop: 8, gap: 6 },
  field: { minWidth: 125, padding: 8, borderWidth: 1, borderColor: colors.border, borderRadius: radii.md },
});
