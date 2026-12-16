import React, { useState } from "react";
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

const WORKER_AVATAR = require("../../assets/worker-avatar.jpg");

import {
  AnimatedEntrance,
  SpringPressable,
} from "../components/MotionPrimitives";
import { QuickChip, SectionCard, StatusPill, PrimaryButton } from "../components/QuickPrimitives";
import { getStrings, LANGUAGE_OPTIONS, normalizeLang } from "../i18n/translations";
import { colors, formatInr, radii, spacing } from "../theme/tokens";
import { CreditReadinessPanel } from "./CreditReadinessPanel";
import { InsuranceClaimsPanel } from "./InsuranceClaimsPanel";
import { TrustDashboardPanel } from "./TrustDashboardPanel";
import {
  AuditEvent,
  ConsentRecord,
  DemoProfileSummary,
  GigWorkerBFSIBundle,
  GrievanceTicket,
  PayoutStatusResponse,
  SamplePartnerIncentive,
} from "../types/api";

interface Props {
  token?: string;
  profiles: DemoProfileSummary[];
  activeWorkerId: string | null;
  consents: ConsentRecord[];
  auditEvents: AuditEvent[];
  sampleIncentives: SamplePartnerIncentive[];
  lastPayout: PayoutStatusResponse | null;
  grievances: GrievanceTicket[];
  bfsiBundle?: GigWorkerBFSIBundle | null;
  language?: string;
  onChangeLang?: (lang: string) => void;
  onSelectProfile: (profile: DemoProfileSummary) => void;
  onOpenOnboarding: () => void;
  onUpdatePreferences: (payload: {
    shock_drop_threshold_pct?: string;
    obligation_horizon_days?: number;
  }) => Promise<void>;
  onToggleConsent: (consent: ConsentRecord) => Promise<void>;
  onRequestSandboxPayout: (incentive: SamplePartnerIncentive) => Promise<void>;
  onFileGrievance: (payload: {
    category: string;
    subject: string;
    description: string;
    disputed_amount?: string;
  }) => Promise<void>;
  onResolveGrievance: (ticketId: string) => Promise<void>;
}

function getInitials(name?: string | null): string {
  if (!name) return "SS";
  const clean = name.replace(/\s*\(Demo\)\s*/i, "").trim();
  const parts = clean.split(/\s+/);
  return parts
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || "")
    .join("");
}

export function ProfileScreen({
  token,
  profiles,
  activeWorkerId,
  consents,
  auditEvents,
  sampleIncentives,
  lastPayout,
  grievances,
  bfsiBundle,
  language = "en",
  onChangeLang,
  onSelectProfile,
  onOpenOnboarding,
  onUpdatePreferences,
  onToggleConsent,
  onRequestSandboxPayout,
  onFileGrievance,
  onResolveGrievance,
}: Props) {
  const active = profiles.find((p) => p.worker.id === activeWorkerId);
  const t = getStrings(language).profile;
  const activeLang = normalizeLang(language);
  const [openSection, setOpenSection] = useState<
    "goals" | "accounts" | "settings" | "support" | null
  >(null);
  const toggleSection = (key: "goals" | "accounts" | "settings" | "support") => {
    setOpenSection((prev) => (prev === key ? null : key));
  };

  const grantedCount = consents.filter((c) => c.consent_status === "granted").length;
  const healthScore = Math.min(
    98,
    Math.max(
      45,
      45 +
        (bfsiBundle?.pillars.some((p) => p.status_badge.includes("ACTIVE")) ? 18 : 6) +
        (bfsiBundle?.pillars.some((p) => p.status_badge.includes("STRONG")) ? 15 : 8) +
        (bfsiBundle?.pillars.some((p) => p.status_badge.includes("ON TRACK")) ? 10 : 4) +
        (grantedCount === consents.length && consents.length > 0 ? 10 : 4)
    )
  );
  const healthWord = healthScore >= 75 ? t.healthGood : healthScore >= 60 ? t.healthFair : t.healthFocus;
  const savingsPillar = bfsiBundle?.pillars.find((p) => p.key === "savings");

  return (
    <ScrollView contentContainerStyle={styles.container}>
      {active && (
        <View style={styles.healthHeroCard}>
          <View style={styles.healthTopRow}>
            <View style={styles.healthAvatar}>
              <Image source={WORKER_AVATAR} style={styles.healthAvatarImg} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.healthWorkerName}>
                {(active.worker.name || active.worker.external_auth_id).replace(/\s*\(Demo\)\s*/i, "")}
              </Text>
              <Text style={styles.healthWorkerRole}>
                {active.worker.categories.map((c) => c.category).join(" · ") || "Delivery Partner"}
              </Text>
            </View>
            <SpringPressable style={styles.editPillBtn} onPress={onOpenOnboarding}>
              <Text style={styles.editPillText}>{t.edit}</Text>
            </SpringPressable>
          </View>

          <View style={styles.healthScoreBox}>
            <View style={{ flex: 1 }}>
              <Text style={styles.healthScoreLabel}>{t.financialHealth}</Text>
              <View style={{ flexDirection: "row", alignItems: "baseline", gap: 6 }}>
                <Text style={styles.healthScoreVal}>{healthScore}</Text>
                <Text style={styles.healthScoreMax}>{t.outOf100}  {healthWord}</Text>
              </View>
            </View>
            <View style={styles.healthCheckRing}>
              <Text style={styles.healthCheckIcon}>✓</Text>
            </View>
          </View>
        </View>
      )}

      {onChangeLang && (
        <SectionCard>
          <View style={styles.rowBetween}>
            <View style={{ flex: 1 }}>
              <Text style={styles.sectionTitle}>{t.appLanguage}</Text>
              <Text style={styles.metaText}>{t.languageSub}</Text>
            </View>
          </View>
          <View style={styles.rowGap}>
            {LANGUAGE_OPTIONS.map((opt) => (
              <QuickChip
                key={opt.code}
                label={opt.nativeLabel}
                selected={activeLang === opt.code}
                onPress={() => onChangeLang(opt.code)}
              />
            ))}
          </View>
        </SectionCard>
      )}

      {/* Mockup Screen 8 Grouped Menu List */}
      <SectionCard>
        {[
          {
            key: "goals" as const,
            icon: "🎯",
            title: t.myGoals,
            sub: savingsPillar ? savingsPillar.primary_metric : t.myGoalsSub,
          },
          {
            key: "accounts" as const,
            icon: "🏦",
            title: t.linkedAccounts,
            sub: t.linkedAccountsSub,
          },
          {
            key: "settings" as const,
            icon: "⚙️",
            title: t.settingsPersonas,
            sub: `${active?.worker.shock_drop_threshold_pct ?? "25"}% · ${profiles.length}`,
          },
          {
            key: "support" as const,
            icon: "❓",
            title: t.helpSupport,
            sub: `(${grievances.length}) · 1930`,
          },
        ].map((item, idx) => (
          <Pressable
            key={item.key}
            style={[styles.menuRow, idx > 0 && styles.menuRowBorder]}
            onPress={() => toggleSection(item.key)}
          >
            <View style={styles.menuIconCircle}>
              <Text style={{ fontSize: 16 }}>{item.icon}</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.menuTitle}>{item.title}</Text>
              <Text style={styles.metaText}>{item.sub}</Text>
            </View>
            <Text style={styles.menuChevron}>{openSection === item.key ? "⌄" : "›"}</Text>
          </Pressable>
        ))}
      </SectionCard>

      {openSection === "goals" && (
        <SectionCard>
          <View style={styles.rowBetween}>
            <Text style={styles.sectionTitle}>{t.alertPreferences}</Text>
            <StatusPill label={t.customizable} tone="info" />
          </View>
          <Text style={styles.helperText}>
            {savingsPillar?.summary || "Set emergency buffer goals in Plan or by saying 'Set emergency reserve 5000'."}
          </Text>
          <Text style={styles.prefLabel}>Alert when earnings drop by at least:</Text>
          <View style={styles.rowGap}>
            {[
              { pct: "20.00", label: "20% (Sensitive)" },
              { pct: "25.00", label: "25% (Default)" },
              { pct: "35.00", label: "35% (Major)" },
            ].map((opt) => (
              <QuickChip
                key={opt.pct}
                label={opt.label}
                selected={
                  Number(active?.worker.shock_drop_threshold_pct ?? "25") === Number(opt.pct)
                }
                onPress={() => onUpdatePreferences({ shock_drop_threshold_pct: opt.pct })}
              />
            ))}
          </View>
          <Text style={styles.prefLabel}>Upcoming bills check window:</Text>
          <View style={styles.rowGap}>
            {[7, 14, 30].map((days) => (
              <QuickChip
                key={days}
                label={`${days} Days`}
                selected={(active?.worker.obligation_horizon_days ?? 14) === days}
                onPress={() => onUpdatePreferences({ obligation_horizon_days: days })}
              />
            ))}
          </View>
        </SectionCard>
      )}

      {openSection === "settings" && (
        <>
          <SectionCard>
            <View style={styles.rowBetween}>
              <Text style={styles.sectionTitle}>{t.workerSwitcher}</Text>
              <StatusPill label={`${profiles.length}`} tone="info" />
            </View>
            <PrimaryButton
              label={t.createProfileBtn}
              onPress={onOpenOnboarding}
              tone="primary"
            />
            {profiles.map((p) => {
              const isSelected = p.worker.id === activeWorkerId;
              return (
                <SpringPressable
                  key={p.worker.id}
                  style={[styles.personaCard, isSelected && styles.personaSelected]}
                  onPress={() => onSelectProfile(p)}
                >
                  <View style={[styles.avatar, isSelected && styles.avatarSelected]}>
                    <Text style={[styles.avatarText, isSelected && styles.avatarTextSelected]}>
                      {getInitials(p.worker.name)}
                    </Text>
                  </View>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.personaName, isSelected && { color: colors.white }]}>
                      {p.worker.name || p.worker.external_auth_id}
                    </Text>
                    <Text style={[styles.personaMeta, isSelected && { color: "#CBD5E1" }]}>
                      Lang: {p.worker.preferred_language.toUpperCase()} ·{" "}
                      {p.worker.categories.map((c) => c.category).join(" & ")}
                    </Text>
                  </View>
                  {isSelected && <StatusPill label="ACTIVE" tone="success" />}
                </SpringPressable>
              );
            })}
          </SectionCard>

          <SectionCard>
            <Text style={styles.sectionTitle}>{t.dataConsent} ({consents.length})</Text>
            {consents.map((c) => (
              <View key={c.id} style={styles.listRow}>
                <View style={{ flex: 1, gap: 3 }}>
                  <View style={styles.rowGap}>
                    <Text style={styles.rowTitle}>{c.data_source}</Text>
                    <StatusPill
                      label={c.consent_status.toUpperCase()}
                      tone={c.consent_status === "granted" ? "success" : "danger"}
                    />
                  </View>
                  <Text style={styles.metaText}>{c.purpose}</Text>
                </View>
                <Pressable
                  style={c.consent_status === "granted" ? styles.revokeBtn : styles.grantBtn}
                  onPress={() => onToggleConsent(c)}
                >
                  <Text style={styles.chipBtnText}>
                    {c.consent_status === "granted" ? "Revoke" : "Re-grant"}
                  </Text>
                </Pressable>
              </View>
            ))}
          </SectionCard>
        </>
      )}

      {openSection === "accounts" && (
        <>
        <SectionCard>
          <View style={styles.rowBetween}>
            <Text style={styles.sectionTitle}>Paytm Partner Payout Adapter</Text>
            <StatusPill label="DEMO SANDBOX" tone="info" />
          </View>
          <Text style={styles.helperText}>
            Standalone architecture with a mock payout adapter. Live payouts require authorised Paytm
            partner credentials and approval.
          </Text>
          {sampleIncentives.map((inc) => (
            <View key={inc.incentive_id} style={styles.listRow}>
              <View style={{ flex: 1 }}>
                <Text style={styles.rowTitle}>{inc.title}</Text>
                <Text style={styles.metaText}>
                  {inc.partner_name} · ₹{formatInr(inc.amount)}
                </Text>
              </View>
              <SpringPressable
                style={styles.sandboxBtn}
                onPress={() => onRequestSandboxPayout(inc)}
              >
                <Text style={styles.sandboxBtnText}>Simulate</Text>
              </SpringPressable>
            </View>
          ))}
          {lastPayout && (
            <AnimatedEntrance key={lastPayout.provider_reference} delay={20} distance={10}>
              <View style={styles.sandboxResult}>
                <View style={styles.rowBetween}>
                  <StatusPill label={`STATE: ${lastPayout.state.toUpperCase()}`} tone="success" />
                  <Text style={styles.metaText}>{lastPayout.provider_mode}</Text>
                </View>
                <Text style={styles.rowTitle}>
                  {lastPayout.provider_reference} · ₹{formatInr(lastPayout.amount)}
                </Text>
                <View style={styles.stepTrack}>
                  {lastPayout.state_history.map((step, idx) => (
                    <View key={step} style={styles.stepItem}>
                      <View
                        style={[
                          styles.stepDot,
                          step === "failed" ? styles.stepDotFail : styles.stepDotOk,
                        ]}
                      />
                      <Text style={styles.stepLabel}>{step.replace(/_/g, " ")}</Text>
                      {idx < lastPayout.state_history.length - 1 && (
                        <Text style={styles.stepArrow}>→</Text>
                      )}
                    </View>
                  ))}
                </View>
                <Text style={styles.metaText}>{lastPayout.disclaimer}</Text>
              </View>
            </AnimatedEntrance>
          )}
        </SectionCard>
          {token ? <CreditReadinessPanel token={token} /> : null}
          {token ? <InsuranceClaimsPanel token={token} /> : null}
        </>
      )}

      {openSection === "support" && (
        <>
          {token ? <TrustDashboardPanel token={token} /> : null}
          <SectionCard>
            <View style={styles.rowBetween}>
              <Text style={styles.sectionTitle}>{t.grievanceCenter} ({grievances.length})</Text>
              <StatusPill label="24H / 1930 SLA" tone="info" />
            </View>
            <Text style={styles.helperText}>
              Report delayed payouts, platform fee disputes, or suspected scam calls by voice (“File grievance delayed payout 900”) or 1-tap preset below.
            </Text>
            <View style={styles.rowGap}>
              {[
                {
                  label: "⏳ Delayed Payout ₹900",
                  category: "payout_delay",
                  subject: "Delayed Partner Payout",
                  description: "Partner shift payout pending settlement beyond SLA.",
                  disputed_amount: "900.00",
                },
                {
                  label: "🚨 Report Scam Call",
                  category: "scam_report",
                  subject: "Suspicious UPI / OTP Scam Attempt",
                  description: "Caller requested OTP or verification fee to unblock payout wallet.",
                },
                {
                  label: "💸 Fee Dispute ₹120",
                  category: "fee_dispute",
                  subject: "Unexpected Platform Fee Deduction",
                  description: "Platform commission exceeded expected shift rate card.",
                  disputed_amount: "120.00",
                },
              ].map((preset) => (
                <QuickChip
                  key={preset.label}
                  label={preset.label}
                  onPress={() =>
                    onFileGrievance({
                      category: preset.category,
                      subject: preset.subject,
                      description: preset.description,
                      disputed_amount: preset.disputed_amount,
                    })
                  }
                />
              ))}
            </View>
            {grievances.map((g) => (
              <View key={g.ticket_id} style={styles.listRow}>
                <View style={{ flex: 1, gap: 3 }}>
                  <View style={styles.rowGap}>
                    <Text style={styles.rowTitle}>
                      {g.ticket_id} · {g.subject}
                    </Text>
                    <StatusPill
                      label={g.status.replace(/_/g, " ").toUpperCase()}
                      tone={
                        g.status === "resolved"
                          ? "success"
                          : g.status.includes("1930")
                            ? "danger"
                            : "warning"
                      }
                    />
                  </View>
                  <Text style={styles.metaText}>
                    {g.disputed_amount ? `₹${formatInr(g.disputed_amount)} · ` : ""}
                    {g.sla_window}
                  </Text>
                  {g.settlement_id && <>
                    <Text selectable style={styles.metaText}>{g.description}</Text>
                    <Text style={styles.metaText}>{g.next_authorized_contact}</Text>
                    {g.settlement_evidence && <Text selectable style={styles.metaText}>
                      {"Earning " + g.settlement_evidence.earning_id.slice(0, 8)}
                      {" · Receipts " + (g.settlement_evidence.receipt_ids.map(id => id.slice(0, 8)).join(", ") || "none")}
                      {" · Reversals " + (g.settlement_evidence.reversal_ids.map(id => id.slice(0, 8)).join(", ") || "none")}
                    </Text>}
                  </>}
                </View>
                {g.status !== "resolved" && (
                  <Pressable
                    style={styles.grantBtn}
                    onPress={() => onResolveGrievance(g.ticket_id)}
                  >
                    <Text style={styles.chipBtnText}>Resolve</Text>
                  </Pressable>
                )}
              </View>
            ))}
          </SectionCard>

          <SectionCard>
            <Text style={styles.sectionTitle}>{t.auditLog} ({auditEvents.length})</Text>
            {auditEvents.slice(0, 6).map((ev) => (
              <Text key={ev.id} style={styles.metaText}>
                • {ev.event_type} ({ev.resource_type})
              </Text>
            ))}
          </SectionCard>
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.md, gap: 12, paddingBottom: 28 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  rowGap: { flexDirection: "row", alignItems: "center", gap: 6, flexWrap: "wrap" },
  sectionTitle: { fontSize: 15, fontWeight: "800", color: colors.text },
  helperText: { fontSize: 12, color: colors.textSecondary, lineHeight: 18 },
  personaCard: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.md,
    padding: 12,
    backgroundColor: colors.surfaceMuted,
  },
  personaSelected: { backgroundColor: colors.navy, borderColor: colors.navy },
  avatar: {
    width: 40,
    height: 40,
    borderRadius: radii.pill,
    backgroundColor: colors.primaryLight,
    alignItems: "center",
    justifyContent: "center",
  },
  avatarSelected: { backgroundColor: colors.primary },
  avatarText: { fontSize: 14, fontWeight: "800", color: colors.primaryDark },
  avatarTextSelected: { color: colors.white },
  personaName: { fontSize: 14, fontWeight: "800", color: colors.text },
  personaMeta: { fontSize: 12, color: colors.textMuted, marginTop: 2 },
  listRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: "#F1F5F9",
    gap: 8,
  },
  rowTitle: { fontSize: 14, fontWeight: "700", color: colors.text },
  metaText: { fontSize: 12, color: colors.textMuted, lineHeight: 17 },
  prefLabel: { fontSize: 12, fontWeight: "700", color: colors.textSecondary, marginTop: 2 },
  sandboxBtn: {
    backgroundColor: colors.accentBlue,
    borderRadius: radii.sm,
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  sandboxBtnText: { color: colors.white, fontSize: 12, fontWeight: "700" },
  sandboxResult: {
    backgroundColor: colors.accentBlueSoft,
    borderRadius: radii.md,
    padding: 12,
    borderWidth: 1,
    borderColor: "#93C5FD",
    gap: 6,
  },
  stepTrack: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 6 },
  stepItem: { flexDirection: "row", alignItems: "center", gap: 4 },
  stepDot: { width: 8, height: 8, borderRadius: 99 },
  stepDotOk: { backgroundColor: colors.emerald },
  stepDotFail: { backgroundColor: colors.coral },
  stepLabel: { fontSize: 11, fontWeight: "700", color: colors.navy, textTransform: "capitalize" },
  stepArrow: { fontSize: 11, color: colors.textMuted, fontWeight: "700" },
  revokeBtn: {
    backgroundColor: colors.coral,
    borderRadius: radii.sm,
    paddingHorizontal: 11,
    paddingVertical: 7,
  },
  grantBtn: {
    backgroundColor: colors.emerald,
    borderRadius: radii.sm,
    paddingHorizontal: 11,
    paddingVertical: 7,
  },
  chipBtnText: { color: colors.white, fontSize: 12, fontWeight: "700" },
  healthHeroCard: {
    backgroundColor: colors.white,
    borderRadius: radii.xl,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    gap: 12,
    shadowColor: "#002970",
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.08,
    shadowRadius: 12,
  },
  healthTopRow: { flexDirection: "row", alignItems: "center", gap: 12 },
  healthAvatar: {
    width: 48,
    height: 48,
    borderRadius: 99,
    backgroundColor: colors.navy,
    alignItems: "center",
    justifyContent: "center",
  },
  healthAvatarText: { color: colors.paytmCyan, fontSize: 16, fontWeight: "900" },
  healthWorkerName: { fontSize: 16, fontWeight: "900", color: colors.navy },
  healthWorkerRole: { fontSize: 12, color: colors.textMuted, textTransform: "capitalize" },
  healthScoreBox: {
    backgroundColor: colors.primary,
    borderRadius: radii.lg,
    padding: 14,
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
  },
  healthScoreLabel: { color: "#BAE6FD", fontSize: 12, fontWeight: "700" },
  healthScoreVal: { color: colors.white, fontSize: 30, fontWeight: "900" },
  healthScoreMax: { color: "#E0F2FE", fontSize: 13, fontWeight: "700" },
  healthCheckRing: {
    width: 48,
    height: 48,
    borderRadius: 99,
    borderWidth: 3,
    borderColor: colors.paytmCyan,
    backgroundColor: "rgba(255,255,255,0.14)",
    alignItems: "center",
    justifyContent: "center",
  },
  healthCheckIcon: { color: colors.white, fontSize: 22, fontWeight: "900" },
  healthAvatarImg: { width: "100%", height: "100%", borderRadius: 99 },
  editPillBtn: {
    backgroundColor: colors.surfaceMuted,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.pill,
    paddingHorizontal: 14,
    paddingVertical: 6,
  },
  editPillText: { fontSize: 12, fontWeight: "800", color: colors.navy },
  menuRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    paddingVertical: 10,
  },
  menuRowBorder: { borderTopWidth: 1, borderTopColor: "#F1F5F9" },
  menuIconCircle: {
    width: 36,
    height: 36,
    borderRadius: 12,
    backgroundColor: "#EBF5FF",
    alignItems: "center",
    justifyContent: "center",
  },
  menuTitle: { fontSize: 14, fontWeight: "800", color: colors.navy },
  menuChevron: { fontSize: 20, color: colors.textMuted, fontWeight: "700" },
});
