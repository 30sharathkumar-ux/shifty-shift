import React, { useState } from "react";
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import {
  AnimatedEntrance,
  AnimatedProgressBar,
  PulseDot,
  SparklineTrendChart,
  SpringPressable,
} from "../components/MotionPrimitives";
import {
  MicVectorIcon,
  ShiftShieldVectorIcon,
  WalletVectorIcon,
} from "../components/PaytmBrandLogo";
import { SectionCard, StatusPill } from "../components/QuickPrimitives";
import { ActivityCards, activityMoney, recentActivityPeriod, useRecordedActivity } from "./RecordedActivity";
import type { ActivityFilter } from "../types/api";
import { getStrings, localizeDynamicText } from "../i18n/translations";
import { colors, formatInr, getWorkerGreeting, radii, spacing } from "../theme/tokens";
import {
  DailyBriefingResponse,
  FinancialTrendsResponse,
  GigWorkerBFSIBundle,
  IncomeShockAnalysis,
  NetEarningsSummary,
  SafeToSpendResponse,
  SavingsGoal,
} from "../types/api";

const WORKER_AVATAR = require("../../assets/worker-avatar.jpg");

interface Props {
  summary: NetEarningsSummary | null;
  token: string;
  onOpenActivity: (filter: ActivityFilter) => void;
  safeToSpend?: SafeToSpendResponse | null;
  reserves?: SavingsGoal[];
  incomeShock: IncomeShockAnalysis | null;
  trends: FinancialTrendsResponse | null;
  briefing: DailyBriefingResponse | null;
  bfsiBundle: GigWorkerBFSIBundle | null;
  workerName: string;
  language?: string;
  onOpenSimulatorFromShock: (dropPct: string) => void;
  onDismissAlert: (alertId: string) => Promise<void>;
  onQuickNavigate: (
    target: "log_earning" | "log_expense" | "ask_ai" | "what_if" | "twin" | "talk" | "protect"
  ) => void;
}

export function HomeScreen({
  summary,
  token,
  onOpenActivity,
  safeToSpend,
  reserves = [],
  incomeShock,
  trends,
  briefing,
  bfsiBundle,
  workerName,
  language = "en",
  onOpenSimulatorFromShock,
  onDismissAlert,
  onQuickNavigate,
}: Props) {
  const [showMoreDetails, setShowMoreDetails] = useState(false);
  const t = getStrings(language).home;
  const [period] = useState(recentActivityPeriod);
  const activity = useRecordedActivity(token, period);

  if (!summary) {
    return (
      <View style={styles.emptyBox}>
        <Text style={styles.emptyTitle}>{t.welcomeTitle}</Text>
        <Text style={styles.emptyText}>{t.loadingSub}</Text>
      </View>
    );
  }

  const quickSafeIsShortfall = safeToSpend?.is_shortfall ?? false;
  const quickSafeEst = quickSafeIsShortfall ? safeToSpend?.estimated_shortfall : safeToSpend?.estimated_safe_to_spend;

  const totalReserveSaved = reserves.reduce((acc, r) => acc + (parseFloat(r.current_amount) || 0), 0);
  const totalReserveGoal = reserves.reduce((acc, r) => acc + (parseFloat(r.target_amount) || 0), 0);
  const reserveProgressPct =
    totalReserveGoal > 0 ? Math.min(100, Math.round((totalReserveSaved / totalReserveGoal) * 100)) : 0;

  const sparkValues = (trends?.points || [])
    .slice(-8)
    .map((pt) => parseFloat(pt.net_work_earnings) || 0);

  const shockDropPct = incomeShock?.percentage_change
    ? Math.abs(parseFloat(incomeShock.percentage_change) || 0)
    : 0;
  const isShockAlert = incomeShock?.status === "alert_triggered";
  const healthLabel = isShockAlert
    ? t.alert
    : incomeShock?.status === "stable"
      ? t.healthy
      : t.good;

  const greeting = getWorkerGreeting(language, workerName);

  return (
    <ScrollView contentContainerStyle={styles.container}>
      {/* Mockup Screen 2 Greeting Header + Circular Portrait Avatar */}
      <AnimatedEntrance delay={0} distance={10}>
        <View style={styles.greetingRow}>
          <View style={{ flex: 1 }}>
            <Text style={styles.helloText}>{greeting} 👋</Text>
            <Text style={styles.snapshotSub}>{t.snapshotSub}</Text>
          </View>
          <SpringPressable style={styles.avatarRing} onPress={() => onQuickNavigate("ask_ai")}>
            <Image source={WORKER_AVATAR} style={styles.avatarImg} />
          </SpringPressable>
        </View>
      </AnimatedEntrance>

      {/* Mockup Screen 2 Deep Navy Net Earnings Hero Card with Smooth Cyan Bezier Curve */}
      <AnimatedEntrance delay={45} distance={14}>
        <Pressable style={styles.heroCard} accessibilityRole="button" accessibilityLabel="Net work earnings"
          disabled={!activity.data} onPress={() => onOpenActivity({ ...period, metric: "net_work_earnings" })}>
          <View style={styles.heroGlowCyan} />
          <View style={styles.heroTopRow}>
            <Text style={styles.heroEyebrow}>Net work earnings</Text>
            <View style={styles.deltaPill}>
              <Text style={styles.deltaText}>
                {incomeShock?.percentage_change
                  ? `${Number(incomeShock.percentage_change) >= 0 ? "▲ +" : "▼ "}${incomeShock.percentage_change}%`
                  : t.activeBadge}
              </Text>
            </View>
          </View>

          <Text style={styles.heroAmount}>
            {activity.data ? activityMoney(activity.data.net_work_earnings.amount) : activity.error ? "Unavailable" : "Loading…"}
          </Text>
          <Text style={styles.heroSubLine}>
            {activity.data?.missing_inputs.includes("work_expenses") ? "Work expenses unknown" : "After recorded work costs"}
          </Text>
          <View style={{ marginTop: 6 }}>
            <Text style={styles.heroSubLine}>Recent recorded earnings trend</Text>
            <SparklineTrendChart values={sparkValues} lineColor="#00BAF2" height={64} />
          </View>
        </Pressable>
      </AnimatedEntrance>

      {activity.data && <ActivityCards data={activity.data} onOpen={onOpenActivity} />}
      {activity.error && <Text accessibilityLiveRegion="polite">{activity.error}</Text>}
      {/* Mockup Screen 2: Safe to Spend & Financial Health 2-Column Tiles */}
      <AnimatedEntrance delay={90} distance={12}>
        <View style={styles.twoCol}>
          <View style={{ flex: 1 }}>
            <SpringPressable style={styles.snapCard} onPress={() => onQuickNavigate("what_if")}>
              <View style={[styles.snapIconBox, { backgroundColor: "#EBF5FF" }]}>
                <WalletVectorIcon size={22} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.snapTitle}>{t.safeToSpend}</Text>
                <Text
                  style={[
                    styles.snapAmount,
                    quickSafeIsShortfall && { color: colors.coral },
                  ]}
                >
                  {quickSafeEst ? (quickSafeIsShortfall ? "-₹" : "₹") + formatInr(quickSafeEst).replace(".00", "") : "—"}
                </Text>
              </View>
            </SpringPressable>
          </View>

          <View style={{ flex: 1 }}>
            <SpringPressable style={styles.snapCard} onPress={() => onQuickNavigate("twin")}>
              <View style={[styles.snapIconBox, { backgroundColor: "#E0F2FE" }]}>
                <ShiftShieldVectorIcon size={22} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.snapTitle}>{t.financialHealth}</Text>
                <Text
                  style={[
                    styles.snapAmount,
                    { color: isShockAlert ? colors.coral : "#002970" },
                  ]}
                >
                  {healthLabel}
                </Text>
              </View>
            </SpringPressable>
          </View>
        </View>
      </AnimatedEntrance>

      {/* Mockup Screen 2: Income Shock Alert Card with Mini Red Sparkline */}
      {incomeShock && (
        <AnimatedEntrance delay={130} distance={12}>
          <SpringPressable
            style={[
              styles.shockBanner,
              !isShockAlert && styles.shockStableBanner,
            ]}
            onPress={() =>
              onOpenSimulatorFromShock(isShockAlert ? String(Math.round(shockDropPct)) : "35")
            }
          >
            <View
              style={[
                styles.shockTriangleBadge,
                !isShockAlert && { backgroundColor: "#DCFCE7" },
              ]}
            >
              <Text style={{ fontSize: 18 }}>{isShockAlert ? "⚠️" : "✅"}</Text>
            </View>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={styles.shockTitle}>
                {isShockAlert ? t.shockAlertTitle : t.paceRadarTitle}
              </Text>
              <Text style={[styles.shockSub, !isShockAlert && { color: colors.emerald }]}>
                {isShockAlert
                  ? `${Math.round(shockDropPct)}${t.dropEarnings}`
                  : incomeShock.status === "stable"
                    ? t.paceSteady
                    : t.simulateShock}
              </Text>
              <Text style={[styles.shockLink, !isShockAlert && { color: colors.primary }]}>
                {t.viewDetails}
              </Text>
            </View>
            <View style={{ width: 82 }}>
              <SparklineTrendChart
                values={
                  isShockAlert
                    ? [80, 72, 68, 54, 48, 38]
                    : [48, 54, 52, 60, 66, 72]
                }
                lineColor={isShockAlert ? "#DC2626" : "#059669"}
                height={40}
              />
            </View>
          </SpringPressable>
        </AnimatedEntrance>
      )}

      {/* Mockup Screen 2: Quick Actions (Talk, Plan, Protect, More) */}
      <AnimatedEntrance delay={165} distance={12}>
        <View style={styles.quickBlock}>
          <View style={styles.rowBetween}>
            <Text style={styles.quickHeading}>{t.quickActions}</Text>
            {summary.is_synthetic_profile && (
              <Text style={styles.demoTag}>{t.demoProfile}</Text>
            )}
          </View>
          <View style={styles.quickRow}>
            {[
              { key: "talk" as const, label: t.talk, badgeBg: "#E0F2FE", type: "mic" },
              { key: "twin" as const, label: t.plan, badgeBg: "#E0F2FE", type: "plan" },
              { key: "protect" as const, label: t.protect, badgeBg: "#E0F2FE", type: "protect" },
              { key: "more" as const, label: showMoreDetails ? t.less : t.more, badgeBg: "#EEF4FB", type: "more" },
            ].map((item) => (
              <View key={item.key} style={{ flex: 1 }}>
                <SpringPressable
                  style={styles.quickActionCol}
                  onPress={() => {
                    if (item.key === "more") {
                      setShowMoreDetails((v) => !v);
                    } else {
                      onQuickNavigate(item.key);
                    }
                  }}
                >
                  <View style={[styles.quickCircle, { backgroundColor: item.badgeBg }]}>
                    {item.type === "mic" ? (
                      <MicVectorIcon size={22} color="#0E62F5" />
                    ) : item.type === "protect" ? (
                      <ShiftShieldVectorIcon size={22} />
                    ) : item.type === "plan" ? (
                      <Text style={styles.quickGlyph}>📅</Text>
                    ) : (
                      <Text style={styles.quickDots}>•••</Text>
                    )}
                  </View>
                  <Text style={styles.quickLabel}>{item.label}</Text>
                </SpringPressable>
              </View>
            ))}
          </View>
        </View>
      </AnimatedEntrance>

      {/* Deep Intelligence Drawer (Proactive Briefing + 4-Pillar BFSI Bundle) */}
      {(showMoreDetails || (briefing && briefing.insights.length > 0)) && (
        <AnimatedEntrance delay={200} distance={12}>
          <View style={{ gap: 12 }}>
            {briefing && briefing.insights.length > 0 && (
              <SectionCard>
                <View style={styles.rowBetween}>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 7, flex: 1 }}>
                    <PulseDot color={colors.primary} />
                    <Text style={styles.sectionTitle}>{t.dailyBriefing}</Text>
                  </View>
                  <StatusPill label={`${briefing.insights.length} ${t.alertsTag}`} tone="info" />
                </View>
                <Text style={styles.metaBold}>{localizeDynamicText(briefing.headline, language)}</Text>
                {briefing.insights.slice(0, showMoreDetails ? 5 : 2).map((ins) => (
                  <View key={ins.code} style={styles.insightStrip}>
                    <View style={styles.rowBetween}>
                      <Text style={styles.insightTitle}>{localizeDynamicText(ins.title, language)}</Text>
                      {ins.metric_value && <StatusPill label={ins.metric_value} tone="warning" />}
                    </View>
                    <Text style={styles.metaText}>{localizeDynamicText(ins.message, language)}</Text>
                  </View>
                ))}
                {incomeShock?.alert_id && (
                  <Pressable onPress={() => onDismissAlert(incomeShock.alert_id!)}>
                    <Text style={styles.dismissText}>{t.dismissShock}</Text>
                  </Pressable>
                )}
              </SectionCard>
            )}

            {bfsiBundle && showMoreDetails && (
              <SectionCard>
                <View style={styles.rowBetween}>
                  <Text style={styles.sectionTitle}>{t.bfsiTitle}</Text>
                  <StatusPill label={t.bfsiPill} tone="info" />
                </View>
                <Text style={styles.trustLine}>{localizeDynamicText(bfsiBundle.trust_score_summary, language)}</Text>
                {bfsiBundle.pillars.map((p) => (
                  <View key={p.key} style={styles.pillarBox}>
                    <View style={styles.rowBetween}>
                      <Text style={styles.pillarName}>{localizeDynamicText(p.title, language)}</Text>
                      <StatusPill label={localizeDynamicText(p.status_badge, language)} tone="success" />
                    </View>
                    <Text style={styles.pillarMetric}>{localizeDynamicText(p.primary_metric, language)}</Text>
                    <Text style={styles.metaText}>{localizeDynamicText(p.summary, language)}</Text>
                  </View>
                ))}
                <AnimatedProgressBar
                  percent={reserveProgressPct}
                  fillColor={colors.primary}
                />
                <Text style={styles.metaText}>{bfsiBundle.disclaimer}</Text>
              </SectionCard>
            )}
          </View>
        </AnimatedEntrance>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.md, gap: 13, paddingBottom: 28 },
  emptyBox: { padding: 28, alignItems: "center", justifyContent: "center", gap: 8 },
  emptyTitle: { fontSize: 18, fontWeight: "800", color: colors.navy },
  emptyText: { fontSize: 13, color: colors.textSecondary, textAlign: "center" },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  greetingRow: { flexDirection: "row", alignItems: "center", gap: 12, paddingHorizontal: 2 },
  helloText: { fontSize: 22, fontWeight: "900", color: "#002970", letterSpacing: -0.4 },
  snapshotSub: { fontSize: 12, fontWeight: "600", color: colors.textMuted, marginTop: 1 },
  avatarRing: {
    width: 46,
    height: 46,
    borderRadius: 99,
    borderWidth: 2,
    borderColor: colors.paytmCyan,
    overflow: "hidden",
    backgroundColor: "#DBEAFE",
  },
  avatarImg: { width: "100%", height: "100%" },
  heroCard: {
    backgroundColor: "#002970",
    borderRadius: 22,
    padding: 18,
    overflow: "hidden",
    shadowColor: "#002970",
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.24,
    shadowRadius: 18,
    elevation: 6,
  },
  heroGlowCyan: {
    position: "absolute",
    top: -50,
    right: -35,
    width: 170,
    height: 170,
    borderRadius: 999,
    backgroundColor: "rgba(0, 186, 242, 0.22)",
  },
  heroTopRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  heroEyebrow: { color: "#BAE6FD", fontSize: 12, fontWeight: "700" },
  deltaPill: {
    backgroundColor: "#10B981",
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  deltaText: { color: colors.white, fontSize: 11, fontWeight: "800" },
  heroAmount: { color: colors.white, fontSize: 36, fontWeight: "900", marginTop: 4 },
  heroSubLine: { color: "#CBD5E1", fontSize: 12, fontWeight: "600", marginTop: 2 },
  twoCol: { flexDirection: "row", gap: 10 },
  snapCard: {
    backgroundColor: colors.white,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 13,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    shadowColor: "#002970",
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
  },
  snapIconBox: {
    width: 40,
    height: 40,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  snapTitle: { fontSize: 11, fontWeight: "700", color: colors.textMuted },
  snapAmount: { fontSize: 17, fontWeight: "900", color: "#002970", marginTop: 1 },
  shockBanner: {
    backgroundColor: "#FFF1F2",
    borderRadius: 18,
    borderWidth: 1,
    borderColor: "#FECDD3",
    padding: 13,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  shockStableBanner: {
    backgroundColor: "#F0FDF4",
    borderColor: "#BBF7D0",
  },
  shockTriangleBadge: {
    width: 38,
    height: 38,
    borderRadius: 12,
    backgroundColor: "#FFE4E6",
    alignItems: "center",
    justifyContent: "center",
  },
  shockTitle: { fontSize: 14, fontWeight: "800", color: colors.text },
  shockSub: { fontSize: 12, fontWeight: "700", color: "#DC2626" },
  shockLink: { fontSize: 11, fontWeight: "800", color: "#B91C1C", marginTop: 2 },
  quickBlock: { gap: 8, paddingTop: 2 },
  quickHeading: { fontSize: 14, fontWeight: "800", color: "#002970" },
  demoTag: { fontSize: 10, fontWeight: "700", color: colors.textMuted },
  quickRow: { flexDirection: "row", gap: 8 },
  quickActionCol: { alignItems: "center", gap: 6 },
  quickCircle: {
    width: 54,
    height: 54,
    borderRadius: 99,
    alignItems: "center",
    justifyContent: "center",
    borderWidth: 1,
    borderColor: "#D6E8FA",
  },
  quickGlyph: { fontSize: 21 },
  quickDots: { fontSize: 15, fontWeight: "900", color: "#002970", letterSpacing: 1 },
  quickLabel: { fontSize: 12, fontWeight: "700", color: colors.text },
  sectionTitle: { fontSize: 15, fontWeight: "800", color: "#002970" },
  metaBold: { fontSize: 13, fontWeight: "700", color: colors.text },
  metaText: { fontSize: 12, color: colors.textMuted, lineHeight: 17 },
  insightStrip: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.md,
    padding: 10,
    borderWidth: 1,
    borderColor: colors.border,
    gap: 4,
  },
  insightTitle: { fontSize: 13, fontWeight: "800", color: colors.navy, flex: 1 },
  dismissText: { fontSize: 12, fontWeight: "700", color: colors.primary, textAlign: "center" },
  trustLine: { fontSize: 11, fontWeight: "700", color: colors.emerald },
  pillarBox: {
    gap: 3,
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
  pillarName: { fontSize: 13, fontWeight: "800", color: colors.navy, flex: 1 },
  pillarMetric: { fontSize: 13, fontWeight: "900", color: colors.primary },
});
