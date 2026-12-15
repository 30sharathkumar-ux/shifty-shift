import React, { useCallback, useEffect, useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";

import { changeKey } from "../ingestion/reconciliation";
import { ExtractionReview } from "./ExtractionReview";
import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip, SectionCard } from "../components/QuickPrimitives";
import { statementFitsConsent, statementMimeType } from "../ingestion/bankPreview";
import { colors } from "../theme/tokens";
import type {
  BankAccess, BankChannel, BankPeriod, DocumentFile, IngestionJob, StatementPreview, TransactionCandidate,
} from "../types/api";

const open = (job: IngestionJob) => ["queued", "running", "retry"].includes(job.status);
const operationKey = () => `bank-${Date.now()}-${Math.random().toString(36).slice(2)}`;
const kindLabel = (kind: string, expense?: string | null) =>
  kind === "payout_receipt" ? "Gig payout received"
    : kind === "expense" ? (expense === "work_related" ? "Work expense" : "Personal expense")
      : kind.replace(/_/g, " ");

export function BankInbox({ token, onPosted }: { token: string; onPosted: () => Promise<void> }) {
  const [channel, setChannel] = useState<BankChannel | null>(null);
  return <SectionCard>
    <Text style={s.title}>Bank evidence</Text>
    <View style={s.wrap}>
      <QuickChip label="Bank statement" selected={channel === "bank_statement"}
        onPress={() => setChannel(channel === "bank_statement" ? null : "bank_statement")} />
      <QuickChip label="Simulated Account Aggregator" selected={channel === "aa_fixture"}
        onPress={() => setChannel(channel === "aa_fixture" ? null : "aa_fixture")} />
    </View>
    {channel && <BankChannelPanel key={`${token}:${channel}`} channel={channel} token={token} onPosted={onPosted} />}
  </SectionCard>;
}

function BankChannelPanel({ channel, token, onPosted }: {
  channel: BankChannel; token: string; onPosted: () => Promise<void>;
}) {
  const simulated = channel === "aa_fixture";
  const [period, setPeriod] = useState<BankPeriod>({ from_date: "2026-12-01", to_date: "2026-12-31" });
  const [access, setAccess] = useState<BankAccess | null>(null);
  const [jobs, setJobs] = useState<IngestionJob[]>([]);
  const [candidates, setCandidates] = useState<TransactionCandidate[]>([]);
  const [selected, setSelected] = useState<{ file: DocumentFile; preview: StatementPreview; key: string }>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const id = access?.connection.id;
  const granted = access?.consent_status === "granted";
  const inProgress = jobs.some(open);

  const refresh = useCallback(async () => {
    const current = await api.bankAccess(token, channel);
    const connectionId = current?.connection.id;
    const [recent, pending] = connectionId ? await Promise.all([
      api.listJobs(token, connectionId),
      api.listCandidates(token, { connection_id: connectionId, review_state: "pending", limit: 100 }),
    ]) : [[], []];
    setAccess(current);
    setJobs(recent);
    setCandidates(pending);
  }, [token, channel]);

  useEffect(() => {
    refresh().catch(() => setError("Could not load bank intake status."));
  }, [refresh]);

  useEffect(() => {
    if (!inProgress || busy) return;
    const timeout = setTimeout(() => {
      refresh().catch(() => setError("Could not refresh. Use Refresh to retry."));
    }, 1200);
    return () => clearTimeout(timeout);
  }, [jobs, busy, inProgress, refresh]);

  async function run(action: () => Promise<unknown>, success = "") {
    if (busy) return;
    setBusy(true);
    setMessage("");
    setError("");
    try {
      await action();
      await refresh();
      setMessage(success);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Bank intake failed.");
    } finally {
      setBusy(false);
    }
  }

  async function pick() {
    await run(async () => {
      const result = await DocumentPicker.getDocumentAsync({
        type: ["text/csv", "application/csv", "application/vnd.ms-excel", "application/pdf"],
        copyToCacheDirectory: true,
      });
      if (result.canceled) return;
      setSelected(undefined);
      const asset = result.assets[0];
      const mime = statementMimeType(asset.name);
      if (!mime) throw new Error("Select a fictional CSV or text PDF.");
      const limit = mime === "application/pdf" ? 4 * 1024 * 1024 : 64 * 1024;
      if ((asset.size ?? 0) > limit) throw new Error("The selected statement exceeds the upload limit.");
      const file = { fileUri: asset.uri, fileName: asset.name, mimeType: mime, webFile: asset.file };
      const preview = await api.previewStatement(token, file);
      setSelected({ file, preview, key: operationKey() });
    });
  }

  return <View style={s.stack}>
    <Text>{simulated ? "Offline AA simulation with fictional deposit records. No bank account is connected."
      : "Upload a fictional CSV or selectable-text PDF. Statement evidence is user-uploaded and unverified."}</Text>
    <Text accessibilityLiveRegion="polite">Consent {access?.consent_status ?? "not granted"}
      {access ? ` · ${access.date_range.from_date} through ${access.date_range.to_date}` : ""}</Text>
    {access?.connection.expires_at && <Text>Expires {new Date(access.connection.expires_at).toLocaleString()}</Text>}
    {(!access || access.consent_status === "revoked" || access.consent_status === "expired") && <>
      <Text>Transaction period for this consent</Text>
      <TextInput accessibilityLabel="Bank period start" style={s.input} value={period.from_date}
        onChangeText={from_date => setPeriod({ ...period, from_date })} placeholder="YYYY-MM-DD" />
      <TextInput accessibilityLabel="Bank period end" style={s.input} value={period.to_date}
        onChangeText={to_date => setPeriod({ ...period, to_date })} placeholder="YYYY-MM-DD" />
      <PrimaryButton disabled={busy} label={simulated ? "Request simulated consent" : "Allow statement import"}
        onPress={() => run(() => api.beginBankConsent(token, channel, period))} />
    </>}
    {id && access?.consent_status === "pending" && (
      <PrimaryButton label="Approve simulated consent" disabled={busy}
        onPress={() => run(() => api.approveMockConsent(token, id))} />
    )}
    {id && (granted || access?.consent_status === "pending") && (
      <PrimaryButton label="Revoke bank consent" tone="danger" disabled={busy}
        onPress={() => run(async () => {
          await api.revokeConsent(token, access.connection.consent_id);
          setSelected(undefined);
        }, "Consent revoked.")} />
    )}
    {simulated && <>
      <Text>Provider availability {access?.availability.replace("_", " ") ?? "not requested"}</Text>
      {id && granted && <PrimaryButton label="Retrieve simulated deposits"
        disabled={busy || inProgress || access.availability === "complete"}
        onPress={() => run(() => api.syncConnection(token, id, operationKey(), "normal"))} />}
    </>}
    {!simulated && <PrimaryButton disabled={busy} label="Choose bank statement" onPress={pick} />}
    {selected && <>
      <Text style={s.title}>Statement preview · {selected.preview.masked_account}</Text>
      <Text>Balance check {selected.preview.balance_status} · Credits ₹{selected.preview.total_credits}
        {" · "}Debits ₹{selected.preview.total_debits}</Text>
      <Text>Opening {selected.preview.opening_balance ?? "unavailable"} · Closing {selected.preview.closing_balance ?? "unavailable"}</Text>
      {selected.preview.issues.map(issue => <Text key={issue} style={s.error}>{issue}</Text>)}
      {selected.preview.rows.map(row => <View key={`${row.reference}:${row.direction}`} style={s.row}>
        <Text>{row.transaction_date} · {row.direction} ₹{row.amount} · {row.classification?.replace(/_/g, " ") ?? kindLabel(row.economic_type, row.expense_type)}</Text>
        <Text>{row.description} · Ref {row.reference}{row.value_date ? ` · Value ${row.value_date}` : ""}</Text>
        {row.available_balance != null && <Text>Available ₹{row.available_balance}</Text>}
        {row.balance != null && <Text>Running balance ₹{row.balance}</Text>}
      </View>)}
      {granted && !statementFitsConsent(selected.preview, access.date_range) && !selected.preview.issues.length &&
        <Text style={s.error}>Transaction dates fall outside the consent period.</Text>}
      {id && granted && <PrimaryButton label="Queue bank statement"
        disabled={busy || !statementFitsConsent(selected.preview, access.date_range)}
        onPress={() => run(async () => {
          await api.queueStatement(token, id, selected.key, selected.file, selected.preview.fingerprint);
          setSelected(undefined);
        }, "Statement queued. Review the candidates below.")} />}
      <PrimaryButton disabled={busy} label="Discard statement preview" onPress={() => setSelected(undefined)} />
    </>}
    <PrimaryButton disabled={busy} label="Refresh bank inbox" onPress={() => run(async () => {})} />
    {jobs[0] && <Text>Latest bank job {jobs[0].status}
      {jobs[0].error_category ? ` · ${jobs[0].error_category}` : ""}</Text>}
    {message && <Text accessibilityLiveRegion="polite">{message}</Text>}
    {error && <Text accessibilityLiveRegion="polite" style={s.error}>{error}</Text>}
    {candidates.map(candidate => <View key={candidate.id} style={s.row}>
      <Text style={s.title}>{candidate.extraction?.classification.replace(/_/g, " ") ?? kindLabel(candidate.economic_type, candidate.expense_type)} · ₹{candidate.amount}</Text>
      <Text>{candidate.bank?.origin === "simulated_aa" ? "Simulated AA" : "User-uploaded statement"}
        {" · "}{candidate.masked_account} · {candidate.direction} · {candidate.reference}</Text>
      <Text>{new Date(candidate.occurred_at).toLocaleDateString("en-IN", { timeZone: "Asia/Kolkata" })}
        {candidate.bank?.value_date ? ` · Value ${candidate.bank.value_date}` : ""}
        {candidate.bank?.available_balance ? ` · Available ₹${candidate.bank.available_balance}` : ""}</Text>
      {candidate.bank && <Text>{candidate.bank.description}</Text>}
      {candidate.validation_errors.length > 0 && <Text>Classification needs review.</Text>}
      <ExtractionReview row={candidate} token={token} disabled={busy || !granted}
          onConfirm={(body, choice) => run(async () => {
            if (choice) await api.resolveMatch(token, choice, changeKey());
            else await api.reviewCandidate(token, candidate.id, body);
            await onPosted();
          }, "Bank candidate confirmed.")} />
      <View style={s.wrap}>
        <PrimaryButton label="Reject bank candidate" disabled={busy}
          onPress={() => run(() => api.reviewCandidate(token, candidate.id, {
            schema_version: 1, decision: "reject", version: candidate.version,
          }))} />
      </View>
    </View>)}
  </View>;
}

const s = StyleSheet.create({
  stack: { gap: 10 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  title: { fontSize: 16, fontWeight: "700", color: colors.navy },
  row: { borderTopWidth: 1, borderColor: colors.border, paddingTop: 8, gap: 5 },
  input: { borderWidth: 1, borderColor: colors.border, padding: 10, borderRadius: 8 },
  error: { color: colors.coral },
});
