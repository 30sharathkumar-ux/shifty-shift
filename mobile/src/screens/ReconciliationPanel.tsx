import React, { useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip, SectionCard } from "../components/QuickPrimitives";
import { colors } from "../theme/tokens";
import { allocationAmount, changeKey, type Group, type Match, type Resolution, type Workspace } from "../ingestion/reconciliation";

const day = (value: string) => new Date(value).toLocaleDateString("en-IN", { timeZone: "Asia/Kolkata" });
const human = (value: string) => value.replace(/_/g, " ");
const short = (id: string) => id.slice(0, 8);
const title = (g: Group) => `${human(g.category || g.economic_type)} · ₹${g.amount} · ${day(g.occurred_at)} · ${short(g.transaction_id)}`;

const detail = (row: Pick<Match, "counterparty" | "reference_suffix">) =>
  [row.counterparty, row.reference_suffix ? "Ref …" + row.reference_suffix : "No reference"].filter(Boolean).join(" · ");

export function MatchSummary({ match }: { match: Match }) {
  return <View style={s.stack}>
    <Text style={s.heading}>₹{match.amount} · {day(match.occurred_at)} · {short(match.transaction_id)}</Text>
    <Text>{detail(match)}</Text>
    <Text>{human(match.origin)} · {match.method} · {match.points} points</Text>
    <Text>{match.reasons.map(human).join(" · ")}</Text>
  </View>;
}

type Props = { token: string; onPosted: () => Promise<void> };

export function ReconciliationPanel(props: Props) {
  const [open, setOpen] = useState(false);
  return <SectionCard>
    <Text style={s.heading}>Reconciliation</Text>
    <Text>Review evidence, correct a match or allocate receipts to earnings.</Text>
    <QuickChip label={open ? "Close reconciliation" : "Review matches"} selected={open} onPress={() => setOpen(!open)} />
    {open && <WorkspacePanel key={props.token} {...props} />}
  </SectionCard>;
}

function WorkspacePanel({ token, onPosted }: Props) {
  const [data, setData] = useState<Workspace>();
  const [offset, setOffset] = useState(0);
  const [focus, setFocus] = useState("");
  const [busy, setBusy] = useState(false);
  const [earning, setEarning] = useState<Group>();
  const [receipt, setReceipt] = useState<Group>();
  const [amount, setAmount] = useState("");
  const [message, setMessage] = useState("");
  const [decision, setDecision] = useState<{ payload: Resolution; key: string; effect: string }>();
  const [log, setLog] = useState(false);

  async function load(start: number) {
    setBusy(true);
    setMessage("");
    try {
      const next = await api.reconciliation(token, start);
      if (data && data.revision !== next.revision) { setEarning(undefined); setReceipt(undefined); setAmount(""); }
      setData(next);
      setFocus("");
      setOffset(start);
      setDecision(undefined);
    } catch { setMessage("Review unavailable. Refresh and try again."); }
    finally { setBusy(false); }
  }
  React.useEffect(() => { void load(0); }, [token]);

  function stage(payload: Resolution, effect: string) {
    setDecision({ payload, effect, key: changeKey() });
    setMessage("");
  }

  async function apply() {
    if (!decision || busy) return;
    setBusy(true);
    try {
      await api.resolveMatch(token, decision.payload, decision.key);
      setDecision(undefined);
      setEarning(undefined); setReceipt(undefined); setAmount("");
      await onPosted();
      await load(0);
      setMessage("Decision saved. See decision history for details.");
    } catch {
      setMessage("Could not verify the change. Refresh to check the latest matches, consent and allocation limits.");
    } finally { setBusy(false); }
  }

  const fixed = allocationAmount(amount);
  return <View style={s.stack}>
    {!!message && <Text accessibilityLiveRegion="polite">{message}</Text>}
    {busy && <Text>Checking ledger…</Text>}
    {decision && <View style={s.item}>
      <Text style={s.heading}>Review change</Text>
      <Text>{decision.effect}</Text>
      <PrimaryButton disabled={busy} label="Confirm change" onPress={apply} />
      <QuickChip label="Cancel change" selected={false} onPress={() => setDecision(undefined)} />
    </View>}
    {!decision && !busy && <View style={s.wrap}>
      <QuickChip label="Refresh matches" selected={false} onPress={() => load(offset)} />
      {offset > 0 && <QuickChip label="Previous" selected={false} onPress={() => load(offset - 25)} />}
      {data?.more && <QuickChip label="Next" selected={false} onPress={() => load(offset + 25)} />}
      <QuickChip label="Decision history" selected={log} onPress={() => setLog(!log)} />
    </View>}
    {data && !busy && !decision && (log ? <>
      {!data.history.length && <Text>No decisions on this page.</Text>}
      {data.history.map(change => <View style={s.item} key={change.revision}>
        <Text>#{change.revision} · {change.action} · {day(change.created_at)}
          {change.amount && " · ₹" + change.amount}</Text>
        <Text>{change.previous_id && short(change.previous_id) + " → "}{short(change.transaction_id)}
          {" · "}{change.explanation.map(human).join(" · ")}</Text>
      </View>)}
    </> : <>
      {!!data.conflicts.length && <Text style={s.heading}>Possible duplicates</Text>}
      {data.conflicts.map(item => <Text key={item.candidate_id}>
        {human(item.origin)} · ₹{item.amount} · {day(item.occurred_at)} · {item.matches.length} possible.
        Open the pending entry and choose Confirm to compare.
      </Text>)}
      {(earning || receipt) && <View style={s.item}>
        <Text style={s.heading}>Allocate received money</Text>
        <Text>{earning ? title(earning) : "Select an earning below."}</Text>
        <Text>{receipt ? title(receipt) : "Select a receipt below."}</Text>
        {earning && receipt && <>
          <Text>Enter the total assigned to this pair. This replaces its previous allocation.</Text>
          <TextInput accessibilityLabel="Allocation in INR" style={s.input} keyboardType="decimal-pad"
            placeholder="0.00" value={amount} onChangeText={setAmount} />
          <PrimaryButton label="Review allocation" disabled={!fixed || fixed === "0.00"}
            onPress={() => fixed && stage({ action: "allocate", revision: data.revision,
              earning_id: earning.transaction_id, receipt_id: receipt.transaction_id, amount: fixed },
              `Assign ₹${fixed} from ${title(receipt)} to ${title(earning)}. This adds no new earnings.`)} />
        </>}
        <QuickChip label="Clear selection" selected={false} onPress={() => { setReceipt(undefined); setEarning(undefined); setAmount(""); }} />
      </View>}
      {data.allocations.map(pair => <View key={pair.earning_id + pair.receipt_id} style={s.item}>
        <Text>₹{pair.amount} · receipt {short(pair.receipt_id)} → earning {short(pair.earning_id)}</Text>
        <QuickChip label="Release allocation" selected={false}
          onPress={() => stage({ ...pair, action: "allocate", revision: data.revision, amount: "0.00" },
            `Release ₹${pair.amount} from receipt ${short(pair.receipt_id)} and earning ${short(pair.earning_id)}.`)} />
      </View>)}
      <Text style={s.heading}>Posted transactions</Text>
      {!data.groups.length && <Text>No eligible postings on this page.</Text>}
      {data.groups.map(group => <View key={group.transaction_id} style={s.item}>
        <Text style={s.heading}>{title(group)}</Text>
        <Text>{group.observations.length} available evidence records · {group.direction}</Text>
        {group.capacity != null && <>
          <Text>Allocated ₹{group.allocated} of ₹{group.capacity}</Text>
          {group.economic_type === "earning"
            ? <QuickChip label="Select earning" selected={earning?.transaction_id === group.transaction_id}
                onPress={() => { setEarning(group); setAmount(""); }} />
            : <QuickChip label="Select receipt" selected={receipt?.transaction_id === group.transaction_id}
                onPress={() => { setReceipt(group); setAmount(""); }} />}
        </>}
        {!!group.observations.length && <QuickChip label="Review evidence" selected={focus === group.transaction_id}
          onPress={() => setFocus(focus === group.transaction_id ? "" : group.transaction_id)} />}
        {focus === group.transaction_id && group.observations.map(row => <View key={row.candidate_id} style={s.item}>
          <Text>{human(row.origin)} · {day(row.occurred_at)} · {short(row.candidate_id)}</Text>
          <Text>{detail(row)}</Text>
          {group.allocated !== "0.00" ? <Text>Release the allocation before changing this posting.</Text> : <>
            {group.can_split && <PrimaryButton label="Split into separate posting" onPress={() =>
              stage({ action: "split", revision: data.revision, candidate_id: row.candidate_id },
                `Count this ₹${row.amount} observation separately. This creates an additional ${human(row.economic_type)}.`)} />}
            {row.matches.filter(m => m.linkable).map(m => <View key={m.transaction_id} style={s.stack}>
              <MatchSummary match={m} />
              <PrimaryButton label={group.can_split ? "Move evidence" : "Merge duplicate"} onPress={() =>
                stage({ action: group.can_split ? "relink" : "merge", revision: data.revision,
                  candidate_id: row.candidate_id, transaction_id: m.transaction_id },
                  `Move evidence to ${short(m.transaction_id)}. ${group.can_split ? "Both postings remain." : "This removes the duplicate posting of ₹" + row.amount + "."}`)} />
            </View>)}
            {!!group.corrections.length && <Text>Correct the posted classification</Text>}
            <View style={s.wrap}>{group.corrections.map(label => <QuickChip key={label} selected={false}
              label={label === "original" ? "Restore original" : human(label)}
              onPress={() => stage({ action: "correct", revision: data.revision, candidate_id: row.candidate_id,
                classification: label }, `Replace ${title(group)} with its ${human(label)} classification. Totals may change.`)} />)}</View>
          </>}
        </View>)}
      </View>)}
    </>)}
  </View>;
}

const s = StyleSheet.create({
  stack: { gap: 8 },
  item: { gap: 8, borderTopWidth: 1, borderColor: colors.border, paddingTop: 10 },
  heading: { fontSize: 15, fontWeight: "700", color: colors.navy },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  input: { borderColor: colors.border, borderWidth: 1, borderRadius: 8, padding: 10 },
});
