import React, { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { shiftShieldApi as api } from "../api/client";
import { QuickChip, SectionCard } from "../components/QuickPrimitives";
import { offerFreshnessAt } from "../opportunities";
import { colors } from "../theme/tokens";
import type { OfferReason, OpportunityFeed, OpportunityOffer, OpportunityView } from "../types/api";
import { activityMoney } from "./RecordedActivity";

const money = (value: string | null) => value === null ? "Unavailable" : activityMoney(value);
const mins = (value: number | null) => value === null ? "Unknown" : value + " min";
const stamp = (value: string) => new Date(value).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" });

const explanations: Record<OfferReason, string> = {
  expired: "This offer has expired.",
  not_yet_current: "This offer window has not opened.",
  conditions_unsafe: "Excluded for unsafe working conditions.",
  conditions_unknown: "Working conditions are unconfirmed.",
  switching_restricted: "The stated switching restriction prevents this comparison.",
  switching_unknown: "Switching eligibility is unknown.",
  gross_unknown: "Base pay is unknown.",
  work_costs_unknown: "Work costs are unknown.",
  switching_cost_unknown: "Switching cost is unknown.",
  work_time_unknown: "Work duration is unknown.",
  waiting_time_unknown: "Waiting time is unknown.",
  switching_time_unknown: "Switching time is unknown.",
  conditional_incentive_excluded: "The incentive is excluded until eligibility is established.",
  ineligible_incentive_excluded: "The stated incentive does not apply to this offer.",
  guaranteed_incentive_unknown: "The amount of the guaranteed incentive is unknown.",
};

export function OpportunityPanel({ token }: { token: string }) {
  const [view, setView] = useState<OpportunityView>();
  const [revision, setRevision] = useState(0);
  const [state, setState] = useState<{ requestedView: OpportunityView; feed: OpportunityFeed; loaded: number }>();
  const [error, setError] = useState("");
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    let active = true;
    setState(undefined);
    setError("");
    setElapsed(0);
    if (token && view) {
      void api.opportunities(token, view).then(feed => {
        if (active) setState({ requestedView: view, feed, loaded: performance.now() });
      }).catch(() => { if (active) setError("Could not load this view. Refresh to retry."); });
    }
    return () => { active = false; };
  }, [token, view, revision]);

  useEffect(() => {
    if (!state) return;
    const serverTime = Date.parse(state.feed.as_of) + elapsed;
    const deadlines = state.feed.offers.filter(offer => offer.freshness === "current")
      .map(offer => Date.parse(offer.terms.expires_at) - serverTime)
      .filter(remaining => remaining > 0);
    if (!deadlines.length) return;
    const timer = setTimeout(() => setElapsed(performance.now() - state.loaded), Math.min(...deadlines));
    return () => clearTimeout(timer);
  }, [state, elapsed]);

  const feed = state?.requestedView === view ? state?.feed : undefined;
  const history = feed?.history;
  return <SectionCard>
    <Text style={s.title}>GigFinder</Text>
    <View style={s.wrap}>
      <QuickChip label="Historical estimates" selected={view === "history"}
        onPress={() => setView(view === "history" ? undefined : "history")} />
      <QuickChip label="Simulated offers" selected={view === "simulation"}
        onPress={() => setView(view === "simulation" ? undefined : "simulation")} />
      {view && <QuickChip label="Refresh opportunities" selected={false} onPress={() => setRevision(value => value + 1)} />}
    </View>
    {view && !feed && !error && <Text>Loading opportunities…</Text>}
    {!!error && <Text accessibilityLiveRegion="polite">{error}</Text>}
    {feed && !feed.authorized_offers_available && <Text style={s.note}>Authorized offers are unavailable.</Text>}
    {feed?.fallback && <Text>The simulator is available to local demo profiles. Showing recorded history.</Text>}
    {history && <View style={s.stack}>
      <Text style={s.title}>Your recorded history</Text>
      <Text>{history.start_date} to {history.end_date} · India time</Text>
      <Text style={s.note}>Rates reflect confirmed sessions and assigned costs. Unallocated work costs {activityMoney(history.unallocated_operating_costs)}.</Text>
      {!history.platforms.some(platform => platform.activity.sessions) && <Text>No confirmed work sessions in this period.</Text>}
      {history.platforms.map(platform => <View key={platform.source_id} style={s.line}>
        <Text style={s.title}>{platform.source_name}</Text>
        <Text>Recorded net per hour {money(platform.activity.net_per_hour)}</Text>
        <Text>{platform.activity.sessions} sessions · {platform.activity.sessions_with_hours} with hours ·
          {" "}{platform.activity.sessions_with_reviewed_costs} with reviewed costs</Text>
      </View>)}
    </View>}
    {feed?.view === "simulation" && <>
      <Text style={s.title}>Fictional comparison</Text>
      <Text style={s.note}>Rates include work, waiting and switching time. These examples have no booking action.</Text>
      {feed.offers.map(offer => <Offer key={offer.terms.id} offer={offer} evaluatedAt={feed.as_of} elapsed={elapsed} />)}
    </>}
  </SectionCard>;
}

function Offer({ offer, evaluatedAt, elapsed }: { offer: OpportunityOffer; evaluatedAt: string; elapsed: number }) {
  const { terms, source, projection } = offer;
  const freshness = offerFreshnessAt(offer.freshness, terms.expires_at, evaluatedAt, elapsed);
  const liveWindow = freshness === "current";
  const reasons = [...new Set(liveWindow ? projection.reasons : [freshness, ...projection.reasons])];
  return <View style={s.line}>
    <Text style={s.title}>{terms.title}</Text>
    <Text>{source.kind === "simulated" ? "Simulated offer" : "Authorized offer"} · {source.label} ·
      {" "}{freshness === "expired" ? "Expired" : liveWindow ? "Current window" : "Scheduled"}</Text>
    <Text style={s.note}>Listed {stamp(terms.listed_at)} · Expires {stamp(terms.expires_at)} India time</Text>
    {terms.conditions === "ordinary" && <>
      <Text>Projected gross {money(projection.gross)} · Work costs {money(terms.work_cost)} · Switching cost {money(terms.switching_cost)}</Text>
      <Text>Work {mins(terms.work_minutes)} · Wait {mins(terms.waiting_minutes)} · Switch {mins(terms.switching_minutes)}</Text>
      {terms.incentive && <Text>Incentive {money(terms.incentive.amount)} · {terms.incentive.eligibility.replace(/_/g, " ")}</Text>}
      <Text style={s.amount}>Projected net {money(liveWindow ? projection.net : null)}</Text>
      <Text style={s.amount}>Projected net per hour {money(liveWindow ? projection.net_per_hour : null)}</Text>
    </>}
    {reasons.map(reason => <Text key={reason} style={s.note}>{explanations[reason]}</Text>)}
  </View>;
}

const s = StyleSheet.create({
  stack: { gap: 8 },
  line: { borderTopWidth: 1, borderColor: colors.border, paddingTop: 8, gap: 5 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  title: { fontWeight: "700", color: colors.navy },
  amount: { fontWeight: "700", color: colors.navy },
  note: { fontSize: 12, color: colors.textSecondary },
});
