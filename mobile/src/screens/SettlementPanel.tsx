import React, { useEffect, useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip, SectionCard } from "../components/QuickPrimitives";
import { allocationAmount, changeKey } from "../ingestion/reconciliation";
import { colors, radii } from "../theme/tokens";
import type {
  CanonicalTransaction, SettlementDraft, SettlementOption, SettlementPayment, SettlementRecord,
  SettlementStatement, SettlementUpdate,
} from "../types/api";
import { Details } from "./LedgerEvidence";
import { activityMoney } from "./RecordedActivity";

const PAGE = 20;
const label = (value: string) => value.replace(/_/g, " ");
const day = (date: string) => new Date(date).toLocaleDateString("en-IN", { timeZone: "Asia/Kolkata" });
const validDate = (value: string) => /^\d{4}-\d{2}-\d{2}$/.test(value);
const expectedAmount = (value: string) => {
  const match = /^(0|[1-9][0-9]{0,12})(?:\.([0-9]{1,2}))?$/.exec(value.trim());
  return match ? match[1] + "." + (match[2] || "").padEnd(2, "0") : null;
};

type Props = { token: string; onPosted: () => Promise<void> };

export function SettlementPanel(props: Props) {
  const [open, setOpen] = useState(false);
  return <SectionCard>
    <Text style={s.title}>Platform settlements</Text>
    <QuickChip label={open ? "Close settlements" : "Review settlements"} selected={open} onPress={() => setOpen(!open)} />
    {open && <Workspace key={props.token} {...props} />}
  </SectionCard>;
}

function Workspace({ token, onPosted }: Props) {
  const [rows, setRows] = useState<SettlementRecord[]>([]);
  const [options, setOptions] = useState<SettlementOption[]>([]);
  const [page, setPage] = useState(0);
  const [optionPage, setOptionPage] = useState(0);
  const [record, setRecord] = useState<SettlementRecord>();
  const [option, setOption] = useState<SettlementOption>();
  const [tracking, setTracking] = useState(false);
  const [date, setDate] = useState("");
  const [amount, setAmount] = useState("");
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let current = true;
    void api.settlements(token, { offset: page, limit: PAGE + 1 }).then(data => {
      if (current) setRows(data);
    }).catch(() => { if (current) setNotice("Could not load settlements."); });
    return () => { current = false; };
  }, [token, page]);

  useEffect(() => {
    if (!tracking) return;
    let current = true;
    void api.settlementOptions(token, { offset: optionPage, limit: PAGE + 1 }).then(data => {
      if (current) setOptions(data);
    }).catch(() => { if (current) setNotice("Could not load earnings."); });
    return () => { current = false; };
  }, [token, tracking, optionPage]);

  async function open(id: string) {
    setBusy(true);
    setNotice("");
    try { setRecord(await api.settlement(token, id)); }
    catch { setNotice("Could not open this settlement."); }
    finally { setBusy(false); }
  }

  function changed(updated: SettlementRecord) {
    setRecord(updated);
    setRows(previous => previous.some(item => item.id === updated.id)
      ? previous.map(item => item.id === updated.id ? updated : item) : [updated, ...previous]);
  }

  async function track() {
    const fixed = expectedAmount(amount);
    if (!option || !fixed || fixed === "0.00" || !validDate(date) || busy) return;
    setBusy(true);
    setNotice("");
    try {
      changed(await api.trackSettlement(token, { earning_id: option.earning_id, expected_amount: fixed, due_date: date }, key));
      setOption(undefined);
      setTracking(false);
    } catch { setNotice("Could not track the settlement. Check the amount and date and retry."); }
    finally { setBusy(false); }
  }

  return <View style={s.stack}>
    {!!notice && <Text accessibilityLiveRegion="polite">{notice}</Text>}
    <View style={s.wrap}>
      <QuickChip label={tracking ? "Close earnings picker" : "Track an earning"} selected={tracking}
        onPress={() => { setTracking(!tracking); setOption(undefined); }} />
    </View>
    {tracking && <>
      {options.slice(0, PAGE).map(item => <QuickChip key={item.earning_id}
        label={item.source_name + " · " + item.earned_date + " · " + activityMoney(item.expected_amount)}
        selected={option?.earning_id === item.earning_id} onPress={() => {
          setOption(item); setDate(item.due_date || ""); setAmount(item.expected_amount); setKey(changeKey());
        }} />)}
      {options.length === 0 && <Text>No eligible untracked earnings on this page.</Text>}
      <View style={s.wrap}>
        {optionPage > 0 && <QuickChip label="Previous earnings" selected={false} onPress={() => setOptionPage(optionPage - PAGE)} />}
        {options.length > PAGE && <QuickChip label="Next earnings" selected={false} onPress={() => setOptionPage(optionPage + PAGE)} />}
      </View>
      {option && <View style={s.stack}>
        <Text>{option.based_on_statement ? "Check the statement expectation and due date." : "Enter the expected payout and due date shown by your platform."}</Text>
        <Terms amount={amount} date={date}
          setAmount={value => { setAmount(value); setKey(changeKey()); }}
          setDate={value => { setDate(value); setKey(changeKey()); }} />
        <PrimaryButton label="Track settlement" disabled={busy || !validDate(date) || !expectedAmount(amount) ||
          expectedAmount(amount) === "0.00"} onPress={track} />
      </View>}
    </>}
    {!rows.length && !tracking && <Text>No settlements tracked.</Text>}
    {rows.slice(0, PAGE).map(item => <View key={item.id} style={s.line}>
      <Text style={s.title}>{item.source_name} · {activityMoney(item.expected)} · {label(item.status)}</Text>
      <Text>Due {item.due_date} · Net received {activityMoney(item.net_received)}</Text>
      <QuickChip label={record?.id === item.id ? "Close settlement details" : "Settlement details"}
        selected={record?.id === item.id} onPress={() => record?.id === item.id ? setRecord(undefined) : void open(item.id)} />
      {record?.id === item.id && <SettlementDetail key={item.id} token={token} row={record}
        onChange={changed} onPosted={onPosted} />}
    </View>)}
    <View style={s.wrap}>
      {page > 0 && <QuickChip label="Previous settlements" selected={false} onPress={() => setPage(page - PAGE)} />}
      {rows.length > PAGE && <QuickChip label="Next settlements" selected={false} onPress={() => setPage(page + PAGE)} />}
    </View>
  </View>;
}

function Terms({ amount, date, setAmount, setDate }: {
  amount: string; date: string; setAmount: (value: string) => void; setDate: (value: string) => void;
}) {
  return <View style={s.wrap}>
    <TextInput style={s.field} accessibilityLabel="Expected settlement amount" placeholder="Expected amount"
      keyboardType="decimal-pad" value={amount} onChangeText={setAmount} />
    <TextInput style={s.field} accessibilityLabel="Settlement due date" placeholder="Due YYYY-MM-DD"
      value={date} onChangeText={setDate} />
  </View>;
}

function SettlementDetail({ token, row, onChange, onPosted }: Props & {
  row: SettlementRecord; onChange: (row: SettlementRecord) => void;
}) {
  const [mode, setMode] = useState<"receipt" | "reversal" | "adjust">();
  const [pickerOffset, setPickerOffset] = useState(0);
  const [payments, setPayments] = useState<CanonicalTransaction[]>([]);
  const [statements, setStatements] = useState<SettlementStatement[]>([]);
  const [selected, setSelected] = useState<string>();
  const [amount, setAmount] = useState("");
  const [date, setDate] = useState("");
  const [key, setKey] = useState("");
  const [draft, setDraft] = useState<SettlementDraft>();
  const [evidence, setEvidence] = useState<string>();
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [release, setRelease] = useState<{ payment: SettlementPayment; action: "receipt" | "reversal"; key: string }>();

  async function prepare(next: "receipt" | "reversal" | "adjust", offset = 0) {
    setPickerOffset(offset);
    setPayments([]);
    setStatements([]);
    setMode(next);
    setSelected(undefined);
    setRelease(undefined);
    setDraft(undefined);
    setAmount(next === "adjust" ? row.expected : "");
    setDate(row.due_date);
    setKey(changeKey());
    setNotice("");
    setBusy(true);
    try {
      if (next === "adjust") setStatements(await api.settlementStatements(token, row.id, { limit: PAGE + 1, offset }));
      else {
        const candidates = await api.listTransactions(token, {
          economic_type: next === "receipt" ? "payout_receipt" : "reversal", limit: PAGE + 1, offset,
        });
        setPayments(candidates);
      }
    } catch { setNotice("Could not load source records."); }
    finally { setBusy(false); }
  }

  async function apply(update: SettlementUpdate, operationKey: string) {
    if (busy) return;
    setBusy(true);
    setNotice("");
    try {
      onChange(await api.updateSettlement(token, row.id, update, operationKey));
      setMode(undefined);
      setRelease(undefined);
    } catch { setNotice("Could not save the change. Check the link amounts, source consent, and latest settlement."); }
    finally { setBusy(false); }
  }

  async function preview() {
    setMode(undefined); setRelease(undefined); setNotice(""); setBusy(true);
    try { setDraft(await api.previewSettlementDraft(token, row.id)); setKey(changeKey()); }
    catch { setNotice("Could not prepare the draft. Refresh the settlement and retry."); }
    finally { setBusy(false); }
  }

  async function saveDraft() {
    if (!draft || busy) return;
    setBusy(true);
    try {
      const ticket = await api.saveSettlementDraft(token, row.id, draft, key);
      onChange(await api.settlement(token, row.id));
      setDraft(undefined);
      await onPosted();
      setNotice("Draft saved in Grievances · " + ticket.ticket_id);
    } catch { setNotice("Could not save this draft. Refresh and review the latest amounts."); }
    finally { setBusy(false); }
  }

  async function refresh() {
    setBusy(true); setNotice(""); setMode(undefined); setRelease(undefined); setDraft(undefined);
    try { onChange(await api.settlement(token, row.id)); }
    catch { setNotice("Could not refresh this settlement."); }
    finally { setBusy(false); }
  }

  const fixed = mode === "adjust" ? expectedAmount(amount) : allocationAmount(amount);
  const difference = row.difference.startsWith("-") ? "Received above expectation" : "Outstanding difference";
  const evidenceProps = { token, onPosted: async () => { await onPosted(); await refresh(); } };

  return <View style={s.stack}>
    <Text>Expected {activityMoney(row.expected)} · Received {activityMoney(row.received)}</Text>
    {row.reversals.length > 0 && <Text>Reversed {activityMoney(row.reversed_amount)} · Net received {activityMoney(row.net_received)}</Text>}
    <Text>{difference} {activityMoney(row.difference.replace(/^-/, ""))}</Text>
    <Text>Due {row.due_date} · As of {row.as_of_date}
      {row.days_past_due > 0 && " · " + row.days_past_due + " day(s) since due"}</Text>
    {row.history.some(item => item.action === "adjusted") &&
      <Text>Original expectation {activityMoney(row.original_expected)} · Due {row.original_due_date}</Text>}
    {row.grievance_id && <Text>Complaint draft {row.grievance_id} · See Grievances</Text>}
    <Text style={s.title}>Statement comparison</Text>
    {row.components.length ? row.components.map(item => <Text key={item.component}>
      {label(item.component)} · Original {activityMoney(item.expected)} · Revised {activityMoney(item.revised)} · Change {activityMoney(item.difference)}
    </Text>) : <Text>Comparable statement components are unavailable.</Text>}
    <View style={s.wrap}>
      <QuickChip label="Earning evidence" selected={evidence === row.earning_id}
        onPress={() => setEvidence(evidence === row.earning_id ? undefined : row.earning_id)} />
      <QuickChip label="Refresh settlement" selected={false} onPress={() => { if (!busy) void refresh(); }} />
    </View>
    {evidence === row.earning_id && <Details id={row.earning_id} {...evidenceProps} />}
    {(["receipt", "reversal"] as const).map(action => {
      const rows = action === "receipt" ? row.receipts : row.reversals;
      return rows.map(item => <View key={item.transaction_id} style={s.line}>
        <Text>{label(action)} · {activityMoney(item.amount)} · {day(item.posted_at)}</Text>
        <View style={s.wrap}>
          <QuickChip label="Payment evidence" selected={evidence === item.transaction_id}
            onPress={() => setEvidence(evidence === item.transaction_id ? undefined : item.transaction_id)} />
          <QuickChip label="Release settlement link" selected={release?.payment.transaction_id === item.transaction_id}
            onPress={() => { setMode(undefined); setDraft(undefined); setRelease({ payment: item, action, key: changeKey() }); }} />
        </View>
        {evidence === item.transaction_id && <Details id={item.transaction_id} {...evidenceProps} />}
      </View>);
    })}
    {!!notice && <Text accessibilityLiveRegion="polite">{notice}</Text>}
    {release && <View style={s.stack}>
      <Text>Release {activityMoney(release.payment.amount)} from this settlement?</Text>
      <PrimaryButton label="Confirm release" disabled={busy} onPress={() => apply({
        action: release.action, transaction_id: release.payment.transaction_id, amount: "0.00", version: row.version,
      }, release.key)} />
      <QuickChip label="Cancel release" selected={false} onPress={() => setRelease(undefined)} />
    </View>}
    <View style={s.wrap}>
      <QuickChip label="Link a receipt" selected={mode === "receipt"} onPress={() => { if (!busy) void prepare("receipt"); }} />
      <QuickChip label="Link a reversal" selected={mode === "reversal"} onPress={() => { if (!busy) void prepare("reversal"); }} />
      <QuickChip label="Correct settlement terms" selected={mode === "adjust"} onPress={() => { if (!busy) void prepare("adjust"); }} />
      {row.difference !== "0.00" && row.status !== "disputed" && row.status !== "reversed" &&
        <QuickChip label="Preview complaint draft" selected={!!draft} onPress={() => { if (!busy) void preview(); }} />}
    </View>
    {mode === "adjust" && <View style={s.stack}>
      {!!statements.length && <Text>Optional revised statement from Inbox. Selecting it uses the statement for this correction.</Text>}
      {statements.slice(0, PAGE).map(item => <QuickChip label={activityMoney(item.expected_amount) + " · " + day(item.observed_at)}
        key={item.candidate_id} selected={selected === item.candidate_id} onPress={() => {
          setSelected(item.candidate_id); setAmount(item.expected_amount); setDate(item.due_date || date); setKey(changeKey());
        }} />)}
      <Terms amount={amount} date={date}
        setAmount={value => { setSelected(undefined); setAmount(value); setKey(changeKey()); }}
        setDate={value => { setSelected(undefined); setDate(value); setKey(changeKey()); }} />
      <PrimaryButton label={fixed === "0.00" ? "Confirm cancellation" : "Save corrected terms"}
        disabled={busy || !fixed || !validDate(date)} onPress={() => fixed && apply({
          action: "adjust", version: row.version, due_date: date, expected_amount: fixed,
          reason: fixed === "0.00" ? "confirmed_cancellation" : selected ? "platform_update" : "entry_correction",
          ...(selected ? { statement_candidate_id: selected } : {}),
        }, key)} />
    </View>}
    {(mode === "receipt" || mode === "reversal") && <View style={s.stack}>
      {payments.slice(0, PAGE).filter(tx => mode === "receipt"
        ? tx.received_at && tx.category !== "Other income" && tx.currency === "INR"
        : tx.direction === "debit" && tx.currency === "INR").map(tx => <QuickChip label={activityMoney(tx.amount) + " · " + day(tx.received_at || tx.occurred_at) + " · " + tx.id.slice(0, 8)}
        key={tx.id} selected={selected === tx.id} onPress={() => { setSelected(tx.id); setAmount(""); setKey(changeKey()); }} />)}
      {!payments.length && <Text>No eligible {mode} records found.</Text>}
      {selected && <>
        <TextInput style={s.field} accessibilityLabel="Amount to link" keyboardType="decimal-pad" placeholder="Amount to link"
          value={amount} onChangeText={value => { setAmount(value); setKey(changeKey()); }} />
        <PrimaryButton label="Save payment link" disabled={busy || !fixed || fixed === "0.00"} onPress={() =>
          fixed && apply({ action: mode, transaction_id: selected, amount: fixed, version: row.version }, key)} />
      </>}
    </View>}
    {mode && <View style={s.wrap}>
      {pickerOffset > 0 && <QuickChip label="Previous source records" selected={false}
        onPress={() => { if (!busy) void prepare(mode, pickerOffset - PAGE); }} />}
      {(mode === "adjust" ? statements.length : payments.length) > PAGE && <QuickChip label="Next source records" selected={false}
        onPress={() => { if (!busy) void prepare(mode, pickerOffset + PAGE); }} />}
      <QuickChip label="Cancel settlement edit" selected={false} onPress={() => setMode(undefined)} />
    </View>}
    {draft && <View style={s.line}>
      <Text style={s.title}>{draft.subject}</Text>
      <Text>{draft.description}</Text>
      <Text>Evidence · Earning {draft.earning_id.slice(0, 8)} · {draft.receipt_ids.length} receipts · {draft.reversal_ids.length} reversals</Text>
      <Text>{draft.next_authorized_contact}</Text>
      <PrimaryButton label="Confirm and save local draft" disabled={busy} onPress={saveDraft} />
      <QuickChip label="Discard complaint preview" selected={false} onPress={() => setDraft(undefined)} />
    </View>}
  </View>;
}

const s = StyleSheet.create({
  title: { fontWeight: "700", color: colors.navy },
  stack: { gap: 8 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  line: { borderTopWidth: 1, borderColor: colors.border, paddingTop: 8, gap: 6 },
  field: { minWidth: 135, padding: 8, borderWidth: 1, borderColor: colors.border, borderRadius: radii.md },
});
