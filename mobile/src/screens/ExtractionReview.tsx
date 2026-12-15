import React, { useState } from "react";
import { StyleSheet, Switch, Text, View } from "react-native";
import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, QuickChip } from "../components/QuickPrimitives";
import { pendingChoice, type PendingChoice, type Observation } from "../ingestion/reconciliation";
import { MatchSummary } from "./ReconciliationPanel";
import { confirmation, correctionEffect } from "../ingestion/extractionReview";
import type { CandidateReview, CorrectionLabel, TransactionCandidate } from "../types/api";

const human = (s: string) => s.replace(/_/g, " ");

export function ExtractionReview({ row, token, disabled, onConfirm }: {
  row: TransactionCandidate; token: string; disabled: boolean; onConfirm: (body: CandidateReview, resolution?: PendingChoice) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [details, setDetails] = useState(false);
  const [label, setLabel] = useState<CorrectionLabel>();
  const [share, setShare] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [hint, setHint] = useState("");
  const item = row.extraction;
  const body = confirmation(row, label, share);
  const [review, setReview] = useState<{ row: Observation; revision: number }>();
  async function compare() {
    if (!body) return;
    setWaiting(true);
    setHint("");
    try {
      const view = await api.reconciliation(token, 0, row.id, body.correction);
      const conflict = view.conflicts.find(c => c.candidate_id === row.id);
      if (conflict) setReview({ row: conflict, revision: view.revision });
      else onConfirm(body);
    } catch {
      setHint("Could not compare existing transactions. Refresh and try again.");
    } finally { setWaiting(false); }
  }
  async function suggest() {
    setWaiting(true);
    try {
      const result = await api.suggestClassification(token, row.id);
      setHint(result ? `Suggested ${human(result.classification)} from “${result.cue}”. Verify before choosing.`
        : "No suggestion available. Check the original.");
    } catch {
      setHint("Suggestion unavailable. Check the original.");
    } finally { setWaiting(false); }
  }
  return <View style={s.block}>
    {item && <>
      <Text style={s.title}>{human(item.classification)} · {item.status} · {item.confidence_band === "abstain"
        ? "No automatic classification" : item.confidence_band === "review" ? "Verify evidence" : "Rule matched"}</Text>
      {item.counterparty && <Text>Counterparty · {item.counterparty}</Text>}
      {item.platform && item.platform !== item.counterparty && <Text>Platform · {item.platform}</Text>}
      {item.reference && !row.bank && <Text>Reference · {item.reference}</Text>}
      {!!item.reasons.length && <Text>{item.reasons.map(human).join(" · ")}</Text>}
      <View style={s.wrap}>
        <QuickChip label={details ? "Hide evidence" : "Show evidence"} selected={details} onPress={() => setDetails(!details)} />
        {!!item.corrections.length && !disabled && <QuickChip label={editing ? "Cancel correction" : "Correct classification"}
          selected={editing} onPress={() => { setReview(undefined); setEditing(!editing); setLabel(undefined); setShare(false); }} />}
      </View>
      {details && <>
        <Text>{item.contract} · {item.parser_version}</Text>
        {Object.entries(item.provenance).map(([key, value]) => <Text key={key}>{human(key)} · {human(value)}</Text>)}
      </>}
      {editing && !disabled && <>
        {item.can_suggest && <>
          <Text>Optional AI review sends only approved keywords, direction and label choices to the configured provider for this item.</Text>
          <PrimaryButton disabled={waiting} label="Allow once and suggest" onPress={suggest} />

        </>}
        <View style={s.wrap}>{item.corrections.map(value =>
          <QuickChip key={value} label={human(value)} selected={label === value} onPress={() => { setReview(undefined); setLabel(value); }} />)}
        </View>
        {label && <>
          <Text>{correctionEffect(label)}</Text>
          <View style={s.wrap}>
            <Switch accessibilityLabel="Allow evaluation" value={share} onValueChange={setShare} />
            <Text>Allow this correction for future classification evaluation</Text>
          </View>
        </>}
      </>}
    </>}
    {!!hint && <Text accessibilityLiveRegion="polite">{hint}</Text>}
    {review && body ? <>
      <Text style={s.title}>Compare before posting</Text>
      <Text>Link evidence to count this once, or keep separate if it is a different transaction.</Text>
      {review.row.matches.map(match => <View key={match.transaction_id} style={s.block}>
        <MatchSummary match={match} />
        {match.linkable && <PrimaryButton disabled={disabled} label="Link to this transaction"
          onPress={() => onConfirm(body, pendingChoice(review.row, review.revision, body, match))} />}
      </View>)}
      <PrimaryButton disabled={disabled} label="Keep separate and post"
        onPress={() => onConfirm(body, pendingChoice(review.row, review.revision, body))} />
      <QuickChip label="Refresh comparison" selected={false} onPress={() => setReview(undefined)} />
    </> : <PrimaryButton disabled={disabled || waiting || !body || (editing && !label)}
      label={label ? "Confirm as " + human(label) : row.bank ? "Confirm bank candidate" : "Confirm"}
      onPress={compare} />}
  </View>;
}

const s = StyleSheet.create({
  block: { gap: 8 },
  title: { fontWeight: "600" },
  wrap: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 8 },
});
