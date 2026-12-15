import React, { useCallback, useEffect, useRef, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";

import { shiftShieldApi as api } from "../api/client";
import { ExtractionReview } from "./ExtractionReview";
import { ReconciliationPanel } from "./ReconciliationPanel";
import { changeKey, type PendingChoice } from "../ingestion/reconciliation";
import { BankInbox } from "./BankInbox";
import { QuickChip, SectionCard } from "../components/QuickPrimitives";
import { colors as c } from "../theme/tokens";
import { approvedSelection, BANK_ALERT_SAMPLE, MAX_ALERT_LENGTH, parseBankAlert } from "../ingestion/bankAlerts";
import type { AlertResult, ParsedAlert } from "../ingestion/bankAlerts";
import type {
  ConnectionHealth, ConsentRecord, DataConnection, InboxSelection, IncomeSource,
  CandidateReview, IngestionJob, TransactionCandidate,
} from "../types/api";

interface Props {
  token: string;
  sources: IncomeSource[];
  sourceId: string;
  consents: ConsentRecord[];
  onSource: (id: string) => void;
  draft: InboxSelection | null;
  onClear: (sent: boolean) => void;
  onPosted: () => Promise<void>;
  sharedSms: AlertResult | null;
  clearSharedSms: () => void;
}

const alertErrors = {
  empty: "Paste a selected message.",
  too_large: "Select a single short alert.",
  private_code: "Private codes are excluded. Select a transaction alert.",
  balance_only: "A balance update has no transaction to review.",
  unsupported: "This text did not match a supported transaction alert.",
  invalid_details: "The alert needs a valid date and a positive INR amount.",
};
const open = (job: IngestionJob) => ["queued", "running", "retry"].includes(job.status);
const key = () => "inbox-" + Date.now() + "-" + Math.random().toString(36).slice(2);
const date = (iso: string) => new Date(iso).toLocaleDateString("en-IN", {
  timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric",
});
const jobLabel = {
  queued: "Queued", running: "Processing", retry: "Retry scheduled",
  succeeded: "Complete", dead_letter: "Failed", cancelled: "Stopped",
};

function Action({ label, onPress, muted = false, disabled = false }: {
  label: string; onPress: () => void; muted?: boolean; disabled?: boolean;
}) {
  return <Pressable accessibilityRole="button" disabled={disabled} onPress={onPress}
    style={({ pressed }) => [s.button, muted && s.light, { opacity: disabled ? 0.45 : pressed ? 0.7 : 1 }]}>
    <Text style={[s.buttonText, muted && { color: c.navy }]}>{label}</Text>
  </Pressable>;
}

export function InboxPanel({
  token, sources, sourceId, consents, onSource, draft, onClear, onPosted, sharedSms, clearSharedSms,
}: Props) {
  const source = sources.find(x => x.id === sourceId);
  const consent = consents.find(x => x.data_source === source?.source_name);
  const [connection, setConnection] = useState<DataConnection>();
  const [health, setHealth] = useState<ConnectionHealth>();
  const [rows, setRows] = useState<TransactionCandidate[]>([]);
  const [jobs, setJobs] = useState<IngestionJob[]>([]);
  const [message, setMessage] = useState("");
  const [alertResult, setAlertResult] = useState<AlertResult | null>(null);
  const [asExpense, setAsExpense] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [revoking, setRevoking] = useState(false);
  const [examples, setExamples] = useState(false);
  const sequence = useRef(0);
  const active = health?.status === "ready" && consent?.consent_status === "granted";
  const working = jobs.some(open);
  const parsedAlert = alertResult?.ok ? alertResult.alert : undefined;

  useEffect(() => {
    if (!sharedSms) return;
    setMessage("");
    setAsExpense(false);
    setAlertResult(sharedSms);
    clearSharedSms();
  }, [sharedSms, clearSharedSms]);

  const refresh = useCallback(async () => {
    const number = ++sequence.current;
    const all = await api.listConnections(token, { limit: 100 });
    const linked = all.find(item => item.consent_id === consent?.id);
    const [state, recent, pending] = linked ? await Promise.all([
      api.connectionHealth(token, linked.id), api.listJobs(token, linked.id),
      api.listCandidates(token, { connection_id: linked.id, review_state: "pending", limit: 100 }),
    ]) : [undefined, [], []];
    if (sequence.current !== number) return;
    setConnection(linked);
    setHealth(state);
    setJobs(recent);
    setRows(pending);
    setLoaded(true);
  }, [consent?.id, token]);

  useEffect(() => {
    refresh().catch(() => setError("Could not load this inbox. Try refreshing."));
    return () => { sequence.current++; };
  }, [refresh]);
  useEffect(() => {
    if (!working || busy) return;
    const timer = setTimeout(() => {
      refresh().catch(() => setError("Status unavailable. Refresh to try again."));
    }, 1800);
    return () => clearTimeout(timer);
  }, [jobs, busy, working, refresh]);

  async function run(task: () => Promise<unknown>, success = "") {
    if (busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await task();
      setNotice(success);
      await refresh();
    } catch (err) {
      const detail = String(err);
      setError(detail.includes("413") ? "Selection too large. Use up to 100 CSV rows or 2 KB of message text."
        : detail.includes("422") ? "Check the sample format, date and INR amount. Private codes and unrelated text are excluded."
        : detail.includes("409") ? "The entry or connection changed. Refresh and check its status."
        : "Could not verify the result. Refresh before trying again.");
    } finally { setBusy(false); }
  }

  function submit(selection: InboxSelection) {
    if (!connection) return;
    run(async () => {
      await api.submitSelection(token, connection.id, key(), selection);
      if (selection.kind === "sms") discardAlert();
      else onClear(true);
    }, "Selection queued for review.");
  }

  function discardAlert() {
    setMessage("");
    setAlertResult(null);
    setAsExpense(false);
  }

  function inspectAlert() {
    const parsed = parseBankAlert(message);
    // Once inspected, keep it only as an allowlisted preview or reason code.
    setMessage("");
    setAlertResult(parsed);
    setAsExpense(false);
  }

  function approveAlert(alert: ParsedAlert) {
    if (!active) return;
    const selected = approvedSelection(asExpense ? {
      ...alert, economic_type: "expense", category: "Other Expense",
    } : alert, sourceId);
    submit(selected);
  }

  function sync(scenario: "normal" | "transient" | "permanent") {
    if (connection) run(() => api.syncConnection(token, connection.id, key(), scenario));
  }

  function decide(row: TransactionCandidate, decision: "confirm" | "reject", review?: CandidateReview, choice?: PendingChoice) {
    run(async () => {
      if (choice) await api.resolveMatch(token, choice, changeKey());
      else await api.reviewCandidate(token, row.id, review ?? { schema_version: 1, version: row.version, decision });
      if (decision === "confirm") await onPosted();
    }, decision === "reject" ? "Entry rejected." : choice?.action === "link" ? "Evidence linked to one posting." : row.economic_type === "payout_receipt"
      ? "Receipt recorded separately from earnings." : "Entry added to the ledger.");
  }

  const latest = jobs[0];
  const failure = jobs.find(j => j.status === "dead_letter");
  const state = !loaded ? "Loading" : health?.status || "Disconnected";
  return <View style={s.stack}>
    <SectionCard>
      <View style={s.between}>
        <Text style={s.heading}>Import inbox</Text>
        <Text style={[s.badge, active && s.ready]}>{state.toUpperCase()}</Text>
      </View>
      <Text style={s.body}>Synthetic data only · Nothing is posted until you confirm it.</Text>
      <View style={s.wrap}>
        {sources.map(item => <QuickChip key={item.id} label={item.source_name}
          selected={item.id === sourceId} onPress={() => !busy && onSource(item.id)} />)}
      </View>
      {loaded && !connection && consent?.consent_status === "granted" &&
        <Action label="Connect demo source" disabled={busy} onPress={() => run(() =>
          api.createConnection(token, { provider: "synthetic", scope: "fixture_import",
            consent_id: consent.id, schema_version: 1 }))} />}
      {loaded && !active && (!consent || consent.consent_status !== "granted" || connection) &&
        <Text style={s.body}>Choose another active source or add a platform to get started.</Text>}
      {connection && active && <>
        <Text style={s.body}>{health?.last_synced_at ? "Last sync · " + date(health.last_synced_at)
          : "Ready for your first sync"}</Text>
        <View style={s.wrap}>
          <Action label={working ? "Processing…" : health?.has_more ? "Sync sample" : "Up to date"}
            disabled={busy || working || !health?.has_more} onPress={() => sync("normal")} />
          <Action label="Refresh" muted disabled={busy} onPress={() => run(async () => {})} />
        </View>
        <View style={s.between}>
          <Pressable onPress={() => setExamples(!examples)}><Text style={s.link}>Retry examples</Text></Pressable>
          <Pressable onPress={() => setRevoking(!revoking)}><Text style={s.danger}>Disconnect</Text></Pressable>
        </View>
        {examples && <View style={s.wrap}>
          <Action muted disabled={busy || working} label="Fail once" onPress={() => sync("transient")} />
          <Action muted disabled={busy || working} label="Permanent failure" onPress={() => sync("permanent")} />
        </View>}
        {revoking && <>
          <Text style={s.body}>Disconnecting stops queued imports and blocks confirmation. This connection cannot be reopened.</Text>
          <View style={s.wrap}>
            <Action label="Keep connected" muted onPress={() => setRevoking(false)} />
            <Action label="Stop imports" disabled={busy}
              onPress={() => run(() => api.revokeConnection(token, connection.id))} />
          </View>
        </>}
      </>}
      {!!notice && <Text accessibilityLiveRegion="polite" style={s.link}>{notice}</Text>}
      {!!error && <Pressable onPress={() => run(async () => {})}>
        <Text accessibilityLiveRegion="polite" style={s.danger}>{error} Tap to refresh.</Text>
      </Pressable>}
    </SectionCard>

    {draft && <SectionCard>
      <Text style={s.title}>{draft.kind === "csv" ? "CSV preview" : "Document preview"}</Text>
      <Text style={s.body}>Send the selected financial fields to {source?.source_name}. Original files and notes stay out of the queue.</Text>
      <View style={s.wrap}>
        <Action label="Queue for review" disabled={!active || busy} onPress={() => submit(draft)} />
        <Action muted label="Cancel" onPress={() => onClear(false)} />
      </View>
    </SectionCard>}

    {latest && <View style={s.activity} accessibilityLiveRegion="polite">
      <Text style={s.title}>{latest.kind.toUpperCase()} · {jobLabel[latest.status]}</Text>
      <Text style={s.body}>Attempts {latest.attempts}/3 · {latest.processed} processed</Text>
      {failure && <Text style={s.danger}>{failure.id === latest.id ? "Failed" : "Previous failed"} {failure.kind} · {failure.error_category?.replace(/_/g, " ")}. Automatic retries stopped.</Text>}
    </View>}

    {connection && <SectionCard>
      <View style={s.between}>
        <Text style={s.heading}>Needs review</Text><Text style={s.badge}>{rows.length}</Text>
      </View>
      {!rows.length && <Text style={s.body}>{working ? "Checking the selected data…" : "No entries waiting for review."}</Text>}
      {rows.map(row => <View key={row.id} style={s.entry}>
        <View style={s.between}>
          <Text style={s.title}>{row.category || row.economic_type.replace(/_/g, " ")}</Text>
          <Text style={s.amount}>₹{row.amount}</Text>
        </View>
        <Text style={s.body}>{date(row.occurred_at)} · {row.expense_type?.replace(/_/g, " ") || row.direction}</Text>
        {row.breakdown && <Text style={s.body}>Gross ₹{row.breakdown.gross_amount} · Incentives incl. bonus ₹{row.breakdown.incentive_amount} · Tips ₹{row.breakdown.tip_amount} · Deductions ₹{row.breakdown.deduction_amount}</Text>}
        {row.breakdown?.settlement && (
          <Text style={s.body}>
            Bonus included in incentives ₹{row.breakdown.settlement.bonus_amount}
            {" · "}Expected payout ₹{row.breakdown.settlement.expected_payout ?? "unspecified"}
            {row.breakdown.payout_at ? " · " + date(row.breakdown.payout_at) : ""}
          </Text>
        )}
        {row.economic_type === "payout_receipt" && <Text style={s.body}>This receipt adds no extra earnings.</Text>}
        {!!row.validation_errors.length && <Text style={s.danger}>Classification required</Text>}
        <ExtractionReview row={row} token={token} disabled={!active || busy}
          onConfirm={(body, choice) => decide(row, "confirm", body, choice)} />
        <View style={s.wrap}>
          <Action label="Reject" muted disabled={busy} onPress={() => decide(row, "reject")} />
        </View>
      </View>)}
    </SectionCard>}

    <SectionCard>
      <Text style={s.heading}>Selected SMS</Text>
      {parsedAlert ? <>
        <Text style={s.title}>{parsedAlert.issuer} · ₹{parsedAlert.amount}</Text>
        <Text style={s.body}>
          {date(parsedAlert.date + "T00:00:00+05:30")} · {parsedAlert.direction === "credit" ? "Money in" : "Money out"}
        </Text>
        {parsedAlert.economic_type === "transfer" && parsedAlert.direction === "debit" && (
          <View style={s.wrap}>
            <QuickChip label="Money movement" selected={!asExpense} onPress={() => setAsExpense(false)} />
            <QuickChip label="Other expense" selected={asExpense} onPress={() => setAsExpense(true)} />
          </View>
        )}
        <Text style={s.body}>
          {asExpense ? "Other expense" : parsedAlert.category || parsedAlert.economic_type.replace(/_/g, " ")}
        </Text>
        <Text style={s.body}>{active
          ? "Approve these fields to send them to the inbox for review."
          : "Connect an active demo source to send this preview."}</Text>
        <View style={s.wrap}>
          <Action label="Approve and queue" disabled={!active || busy || (parsedAlert.economic_type === "earning" && !sourceId)}
            onPress={() => approveAlert(parsedAlert)} />
          <Action label="Discard preview" muted disabled={busy} onPress={discardAlert} />
        </View>
      </> : <>
        <Text style={s.body}>Paste one fictional bank or UPI alert. Preview it on this device before sending any fields.</Text>
        {!!alertResult && !alertResult.ok && <Text accessibilityLiveRegion="polite" style={s.danger}>
          {alertErrors[alertResult.reason]}
        </Text>}
        <TextInput multiline accessibilityLabel="Selected fictional SMS" style={s.input}
          value={message} onChangeText={setMessage} maxLength={MAX_ALERT_LENGTH + 1}
          autoCorrect={false} spellCheck={false} placeholder="Paste an alert with an amount and date" />
        <View style={s.wrap}>
          <Action label="Preview locally" disabled={busy || !message.trim()} onPress={inspectAlert} />
          <Action label="Use sample" muted disabled={busy}
            onPress={() => { setMessage(BANK_ALERT_SAMPLE); setAlertResult(null); }} />
          {!!message && <Action label="Clear text" muted disabled={busy} onPress={discardAlert} />}
        </View>
      </>}
    </SectionCard>
    <ReconciliationPanel token={token} onPosted={onPosted} />
    <BankInbox token={token} onPosted={onPosted} />
  </View>;
}

const s = StyleSheet.create({
  stack: { gap: 14 },
  between: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8, flexWrap: "wrap" },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8, alignItems: "center" },
  heading: { fontSize: 18, fontWeight: "800", color: c.navy },
  title: { fontSize: 15, fontWeight: "700", color: c.text, textTransform: "capitalize" },
  amount: { fontSize: 20, fontWeight: "800", color: c.navy },
  body: { fontSize: 13, lineHeight: 19, color: c.textSecondary },
  link: { color: c.primary, fontWeight: "700", paddingVertical: 7 },
  danger: { color: c.coral, fontSize: 13, fontWeight: "600", paddingVertical: 7 },
  badge: { fontSize: 11, fontWeight: "800", color: c.navy, backgroundColor: c.primaryLight, borderRadius: 12, paddingHorizontal: 10, paddingVertical: 5 },
  ready: { color: "#056449", backgroundColor: c.emeraldBg },
  activity: { borderRadius: 14, padding: 14, gap: 4, backgroundColor: c.primaryLight },
  entry: { gap: 9, paddingTop: 14, borderTopWidth: 1, borderTopColor: c.border },
  button: { backgroundColor: c.primary, paddingVertical: 12, paddingHorizontal: 16, borderRadius: 12, alignItems: "center" },
  light: { backgroundColor: c.bg },
  buttonText: { color: c.white, fontWeight: "700", fontSize: 14 },
  input: { minHeight: 82, borderWidth: 1, borderColor: c.borderStrong, borderRadius: 12, padding: 12, fontSize: 15, color: c.text, backgroundColor: c.surfaceMuted },
});
