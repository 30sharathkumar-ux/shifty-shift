import React, { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip, SectionCard } from "../components/QuickPrimitives";
import { changeKey } from "../ingestion/reconciliation";
import { colors } from "../theme/tokens";
import type { CanonicalTransaction, CorrectionLabel, LedgerDetail, LedgerEvidenceTrace } from "../types/api";

const PAGE = 20;
const label = (value: string) => value.replace(/_/g, " ");
const day = (value: string) => new Date(value).toLocaleDateString("en-IN", { timeZone: "Asia/Kolkata" });
const amount = (value: string, currency: string) => currency === "INR" ? "₹" + value : currency + " " + value;

type Props = { token: string; onPosted: () => Promise<void> };

export function LedgerEvidence(props: Props) {
  const [open, setOpen] = useState(false);
  return <SectionCard>
    <Text style={styles.title}>Transaction evidence</Text>
    <QuickChip label={open ? "Close ledger evidence" : "Review ledger evidence"} selected={open}
      onPress={() => setOpen(!open)} />
    {open && <EvidenceList key={props.token} {...props} />}
  </SectionCard>;
}

function EvidenceList({ token, onPosted }: Props) {
  const [status, setStatus] = useState<CanonicalTransaction["status"]>("posted");
  const [offset, setOffset] = useState(0);
  const [rows, setRows] = useState<CanonicalTransaction[]>([]);
  const [focus, setFocus] = useState<string>();
  const [result, setResult] = useState("");
  const [generation, setGeneration] = useState(0);

  useEffect(() => {
    let current = true;
    setRows([]);
    setResult("Loading transactions…");
    void api.listTransactions(token, { status, offset, limit: PAGE + 1 }).then(data => {
      if (current) {
        setRows(data);
        setResult(data.length ? "" : "No transactions on this page.");
      }
    }).catch(() => { if (current) setResult("Could not load transactions."); });
    return () => { current = false; };
  }, [token, status, offset, generation]);

  function navigate(nextStatus: typeof status, page: number) {
    setStatus(nextStatus);
    setOffset(page);
    setFocus(undefined);
  }

  return <View style={styles.stack}>
    <View style={styles.wrap}>
      <QuickChip label="Posted" selected={status === "posted"} onPress={() => navigate("posted", 0)} />
      <QuickChip label="Voided" selected={status === "voided"} onPress={() => navigate("voided", 0)} />
      <QuickChip label="Refresh evidence list" selected={false} onPress={() => setGeneration(n => n + 1)} />
    </View>
    {!!result && <Text accessibilityLiveRegion="polite">{result}</Text>}
    {rows.slice(0, PAGE).map(row => <View key={row.id} style={styles.line}>
      {focus !== row.id && <Text>{day(row.occurred_at)} · {label(row.category || row.economic_type)} · {amount(row.amount, row.currency)}</Text>}
      <QuickChip label={focus === row.id ? "Close details" : "Evidence details"} selected={focus === row.id}
        onPress={() => setFocus(focus === row.id ? undefined : row.id)} />
      {focus === row.id && <Details token={token} id={row.id} onPosted={onPosted} />}
    </View>)}
    <View style={styles.wrap}>
      {offset > 0 && <QuickChip label="Previous transactions" selected={false} onPress={() => navigate(status, offset - PAGE)} />}
      {rows.length > PAGE && <QuickChip label="Next transactions" selected={false} onPress={() => navigate(status, offset + PAGE)} />}
    </View>
  </View>;
}

function Trace({ row, onRemove }: { row: LedgerEvidenceTrace; onRemove: (id: string) => void }) {
  const money = row.amounts;
  return <View style={styles.line}>
    <Text style={styles.title}>{label(row.source)} · {label(row.source_trust)}</Text>
    <Text>{label(row.provenance)} · {row.current ? "Current evidence" : "Previously linked"} · {label(row.freshness)}</Text>
    <Text>Recorded {day(row.observed_at)}{row.retain_until && " · Retention ends " + day(row.retain_until)}</Text>
    {row.removed_at && <Text>Details removed {day(row.removed_at)}</Text>}
    {row.connection_status && <Text>Connection {row.connection_status}</Text>}
    <Text>Extraction confidence {row.confidence_band ?? "unavailable"}
      {row.parser_confidence != null && " · Parser score " + row.parser_confidence}</Text>
    {money && <>
      <Text>Evidence amount {amount(money.amount, money.currency)} · {label(row.amount_basis ?? "source field")}</Text>
      {money.gross_amount != null && <Text>Base {amount(money.gross_amount, money.currency)}
        {" · Incentives " + amount(money.incentive_amount ?? "0.00", money.currency)}
        {" · Tips " + amount(money.tip_amount ?? "0.00", money.currency)}
        {" · Deductions " + amount(money.deduction_amount ?? "0.00", money.currency)}</Text>}
      {money.expected_payout != null && <Text>Expected payout {amount(money.expected_payout, money.currency)}</Text>}
    </>}
    {row.evidence_id && !row.removed_at && <QuickChip label="Remove source details" selected={false}
      onPress={() => row.evidence_id && onRemove(row.evidence_id)} />}
  </View>;
}

type Action = { kind: "remove"; evidenceId: string } |
  { kind: "correct"; label: CorrectionLabel | "original"; key: string };

export function Details({ id, token, onPosted }: Props & { id: string }) {
  const [detail, setDetail] = useState<LedgerDetail>();
  const [transactionId, setTransactionId] = useState(id);
  const [action, setAction] = useState<Action>();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [generation, setGeneration] = useState(0);

  useEffect(() => {
    let current = true;
    void api.transactionDetails(token, transactionId).then(data => { if (current) setDetail(data); })
      .catch(() => { if (current) setNotice("Could not load evidence."); });
    return () => { current = false; };
  }, [token, transactionId, generation]);

  async function apply() {
    if (!action || busy) return;
    setBusy(true);
    try {
      if (action.kind === "remove") {
        await api.removeEvidence(token, action.evidenceId);
        setDetail(await api.transactionDetails(token, transactionId));
        setNotice("Source details removed.");
      } else if (detail?.correction) {
        const change = await api.resolveMatch(token, {
          action: "correct", candidate_id: detail.correction.candidate_id,
          revision: detail.correction.revision, classification: action.label,
        }, action.key);
        setTransactionId(change.transaction_id);
        setDetail(await api.transactionDetails(token, change.transaction_id));
        await onPosted();
        setNotice("Correction saved. Ledger totals refreshed.");
      }
      setAction(undefined);
    } catch {
      setNotice("Could not verify the change. Refresh to check the latest evidence and consent.");
    } finally { setBusy(false); }
  }

  const tx = detail?.transaction;
  return <View style={styles.stack}>
    {!!notice && <Text accessibilityLiveRegion="polite">{notice}</Text>}
    <QuickChip label="Refresh details" selected={false} onPress={() => {
      setAction(undefined);
      setNotice("");
      setGeneration(n => n + 1);
    }} />
    {detail && tx && <>
      <Text style={styles.title}>{amount(tx.amount, tx.currency)} · {label(tx.category || tx.economic_type)}</Text>
      <Text>{tx.mode} · {tx.status} · {tx.review_state === "confirmed" ? "Confirmed" : "Historical posting"}</Text>
      <Text>Recorded provenance {label(tx.provenance)} · Stored verification label {label(tx.verification_status)}</Text>
      {detail.evidence.map(row => <Trace key={row.evidence_id ?? "ledger"} row={row}
        onRemove={evidenceId => { setNotice(""); setAction({ kind: "remove", evidenceId }); }} />)}
      {!!detail.audit.length && <View style={styles.line}>
        <Text style={styles.title}>Audit history</Text>
        {detail.audit.map((entry, index) => <Text key={index}>
          {day(entry.at)} · {entry.actor} · {label(entry.action)}
          {entry.classification && " · " + label(entry.classification)}
          {entry.previous_id && " · " + entry.previous_id.slice(0, 8) + " → " + entry.transaction_id?.slice(0, 8)}
        </Text>)}
      </View>}
      {detail.correction && <View style={styles.line}>
        <Text style={styles.title}>Correct classification</Text>
        <View style={styles.wrap}>{detail.correction.classifications.map(choice =>
          <QuickChip key={choice} label={choice === "original" ? "Restore original" : label(choice)} selected={false}
            onPress={() => { setNotice(""); setAction({ kind: "correct", label: choice, key: changeKey() }); }} />)}
        </View>
      </View>}
    </>}
    {action && <View style={styles.line}>
      <Text>{action.kind === "remove"
        ? "Permanently remove optional source details. The amount and audit history stay in your ledger."
        : "Set classification to " + label(action.label) + ". This replaces the posting and may update totals."}</Text>
      <PrimaryButton label={action.kind === "remove" ? "Confirm removal" : "Confirm correction"} disabled={busy} onPress={apply} />
      <QuickChip label="Cancel" selected={false} onPress={() => { if (!busy) setAction(undefined); }} />
    </View>}
  </View>;
}

const styles = StyleSheet.create({
  title: { fontWeight: "700", color: colors.navy },
  stack: { gap: 8 },
  line: { borderTopWidth: 1, borderColor: colors.border, paddingTop: 8, gap: 6 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
});
