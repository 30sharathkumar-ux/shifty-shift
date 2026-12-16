import { initialPlan, matchingPlan, type PlanInputs } from "../planning";
import { ForecastPanel } from "./ForecastPanel";
import { OpportunityPanel } from "./OpportunityPanel";
import { SavingsRunwayPanel } from "./SavingsRunwayPanel";
import React, { useEffect, useState } from "react";
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";

import {
  AnimatedEntrance,
  AnimatedProgressBar,
  CountUpAmount,
  SpringPressable,
} from "../components/MotionPrimitives";
import {
  PrimaryButton,
  QuickChip,
  SectionCard,
  StatusPill,
} from "../components/QuickPrimitives";
import { WalletVectorIcon } from "../components/PaytmBrandLogo";
import { getStrings, localizeDynamicText } from "../i18n/translations";
import { colors, formatInr, radii, spacing } from "../theme/tokens";
import {
  DigitalTwinResponse,
  NetEarningsSummary,
  Obligation,
  SafeToSpendResponse,
  SavingsGoal,
  ScenarioComparison,
} from "../types/api";

interface Props {
  opportunityToken: string;
  summary?: NetEarningsSummary | null;
  defaultHorizonDays?: number;
  obligations: Obligation[];
  reserves: SavingsGoal[];
  safeToSpend: SafeToSpendResponse | null;
  scenarioResult: ScenarioComparison | null;
  digitalTwin: DigitalTwinResponse | null;
  initialSubTab?: "safe" | "whatif" | "twin" | "bills";
  prefillDropPct?: string;
  language?: string;
  onCalculateSafeToSpend: (payload: PlanInputs) => Promise<void>;
  onSimulateScenario: (payload: {
    available_cash: string;
    baseline_expected_income: string;
    period_days: number;
    income_drop_pct: string;
    days_off: number;
    unexpected_expense: string;
    delayed_payout_amount: string;
  }) => Promise<void>;
  onSimulateDigitalTwin: (payload: {
    opening_available_cash: string;
    fuel_cost_change_pct: string;
    demand_drop_pct?: string;
    days_off: number;
    repair_expense: string;
    delayed_payout_amount: string;
    payout_delay_days: number;
    new_recurring_expense: string;
  }) => Promise<void>;
  onToggleObligationStatus: (ob: Obligation) => Promise<void>;
  onAddObligation: (payload: {
    title: string;
    category: string;
    amount: string;
    due_date: string;
    is_essential: boolean;
  }) => Promise<void>;
  onDeleteObligation: (obligationId: string) => Promise<void>;
  onAddReserve: (payload: {
    goal_name: string;
    target_amount: string;
    current_amount: string;
  }) => Promise<void>;
}

export function PlanScreen({
  opportunityToken,
  summary,
  defaultHorizonDays = 14,
  obligations,
  reserves,
  safeToSpend: result,
  scenarioResult,
  digitalTwin,
  initialSubTab = "safe",
  prefillDropPct,
  language = "en",
  onCalculateSafeToSpend,
  onSimulateScenario,
  onSimulateDigitalTwin,
  onToggleObligationStatus,
  onAddObligation,
  onDeleteObligation,
  onAddReserve,
}: Props) {
  const [subTab, setSubTab] = useState<"safe" | "whatif" | "twin" | "bills">(initialSubTab);
  const t = getStrings(language).plan;

  // Digital Twin controls
  const [fuelChangePct, setFuelChangePct] = useState("15");
  const [demandDropPct, setDemandDropPct] = useState("0");
  const [twinDaysOff, setTwinDaysOff] = useState("3");
  const [twinRepair, setTwinRepair] = useState("0");
  const [twinDelayedAmt, setTwinDelayedAmt] = useState("0");
  const [twinRecurring, setTwinRecurring] = useState("0");

  // Add bill & reserve states
  const [showAdjustSafe, setShowAdjustSafe] = useState(false);
  const [showAddBill, setShowAddBill] = useState(false);
  const [newBillTitle, setNewBillTitle] = useState("");
  const [newBillCategory, setNewBillCategory] = useState("rent");
  const [newBillAmount, setNewBillAmount] = useState("");
  const [newBillDaysAhead, setNewBillDaysAhead] = useState("7");
  const [showAddReserve, setShowAddReserve] = useState(false);
  const [newReserveName, setNewReserveName] = useState("");
  const [newReserveTarget, setNewReserveTarget] = useState("");

  const [draft, setDraft] = useState<PlanInputs | null>(null);
  const inputs = draft ?? result ?? (summary ? initialPlan(summary, defaultHorizonDays) : {
    available_funds: "0.00", expected_income: "0.00", period_days: defaultHorizonDays,
  });
  const { available_funds: availableFunds, expected_income: expectedIncome, period_days: parsedDays } = inputs;
  const periodDays = String(parsedDays);
  const safeToSpend = matchingPlan(inputs, result);
  const plan = { available_funds: availableFunds, expected_income: expectedIncome, period_days: parsedDays };
  const edit = (change: Partial<PlanInputs>) => setDraft({ ...plan, ...change });

  // What-If modifiers
  const [incomeDropPct, setIncomeDropPct] = useState(prefillDropPct || "35");
  const [daysOff, setDaysOff] = useState("0");
  const [unexpectedExpense, setUnexpectedExpense] = useState("0");
  const [delayedPayout, setDelayedPayout] = useState("0");

  useEffect(() => {
    setSubTab(initialSubTab);
  }, [initialSubTab]);

  useEffect(() => {
    if (prefillDropPct) {
      setIncomeDropPct(prefillDropPct);
    }
  }, [prefillDropPct]);

  const handleCalculate = () => onCalculateSafeToSpend(plan);

  const handleRunScenario = async () => {
    const parsedDaysOff = Math.min(parsedDays, Math.max(0, parseInt(daysOff, 10) || 0));
    await onSimulateScenario({
      available_cash: availableFunds.trim() || "0",
      baseline_expected_income: expectedIncome.trim() || "0",
      period_days: parsedDays,
      income_drop_pct: incomeDropPct.trim() || "0",
      days_off: parsedDaysOff,
      unexpected_expense: unexpectedExpense.trim() || "0",
      delayed_payout_amount: delayedPayout.trim() || "0",
    });
  };

  const handleSaveNewBill = async () => {
    if (!newBillTitle.trim() || !newBillAmount.trim()) return;
    const daysAhead = Math.max(0, parseInt(newBillDaysAhead, 10) || 7);
    const due = new Date(Date.now() + daysAhead * 86400_000).toISOString().slice(0, 10);
    await onAddObligation({
      title: newBillTitle.trim(),
      category: newBillCategory,
      amount: newBillAmount.trim(),
      due_date: due,
      is_essential: true,
    });
    setNewBillTitle("");
    setNewBillAmount("");
    setShowAddBill(false);
  };

  const handleSaveNewReserve = async () => {
    if (!newReserveName.trim() || !newReserveTarget.trim()) return;
    await onAddReserve({
      goal_name: newReserveName.trim(),
      target_amount: newReserveTarget.trim(),
      current_amount: "0.00",
    });
    setNewReserveName("");
    setNewReserveTarget("");
    setShowAddReserve(false);
  };

  const applyPreset = async (preset: "drop35" | "repair2000" | "daysoff2" | "delay1500") => {
    let drop = "0";
    let off = "0";
    let exp = "0";
    let delay = "0";
    if (preset === "drop35") drop = "35";
    else if (preset === "repair2000") exp = "2000";
    else if (preset === "daysoff2") off = "2";
    else delay = "1500";
    setIncomeDropPct(drop);
    setDaysOff(off);
    setUnexpectedExpense(exp);
    setDelayedPayout(delay);
    await onSimulateScenario({
      available_cash: availableFunds.trim() || "0",
      baseline_expected_income: expectedIncome.trim() || "0",
      period_days: parsedDays,
      income_drop_pct: drop,
      days_off: parseInt(off, 10) || 0,
      unexpected_expense: exp,
      delayed_payout_amount: delay,
    });
  };

  const handleRunDigitalTwin = async () => {
    await onSimulateDigitalTwin({
      opening_available_cash: availableFunds.trim() || "0",
      fuel_cost_change_pct: fuelChangePct.trim() || "0",
      demand_drop_pct: demandDropPct,
      days_off: Math.min(30, Math.max(0, parseInt(twinDaysOff, 10) || 0)),
      repair_expense: twinRepair.trim() || "0",
      delayed_payout_amount: twinDelayedAmt.trim() || "0",
      payout_delay_days: parseFloat(twinDelayedAmt) > 0 ? 5 : 0,
      new_recurring_expense: twinRecurring.trim() || "0",
    });
  };

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <View style={styles.segmentBar}>
        {(
          [
            { key: "safe", label: t.tabSafe },
            { key: "whatif", label: t.tabWhatIf },
            { key: "twin", label: t.tabTwin },
            { key: "bills", label: `${t.tabBills} (${obligations.length})` },
          ] as const
        ).map((tab) => (
          <Pressable
            key={tab.key}
            style={[styles.segmentBtn, subTab === tab.key && styles.segmentActive]}
            onPress={() => setSubTab(tab.key)}
          >
            <Text style={[styles.segmentText, subTab === tab.key && styles.segmentTextActive]}>
              {tab.label}
            </Text>
          </Pressable>
        ))}
      </View>

      {subTab === "safe" && <OpportunityPanel key={opportunityToken} token={opportunityToken} />}
      {subTab === "safe" && (
        <>
          <SectionCard>
            <View style={styles.mintSpendBanner}>
              <View style={{ flex: 1, gap: 3 }}>
                <Text style={styles.mintSpendLabel}>
                  {safeToSpend?.is_shortfall ? t.shortfallLabel : t.availableToSpend} ({periodDays}d)
                </Text>
                {safeToSpend && <CountUpAmount
                  value={safeToSpend.is_shortfall ? safeToSpend.estimated_shortfall : safeToSpend.estimated_safe_to_spend}
                  prefix={safeToSpend?.is_shortfall ? "-₹ " : "₹ "}
                  style={[
                    styles.mintSpendAmount,
                    safeToSpend?.is_shortfall && { color: colors.coral },
                  ]}
                />}
                <Text style={styles.mintSpendSub}>
                  {safeToSpend
                    ? `${t.cash} ₹${formatInr(safeToSpend.available_funds)} + ${t.earn} ₹${formatInr(safeToSpend.expected_income)} - ${t.tabBills} ₹${formatInr(safeToSpend.known_essential_expenses)} - Reserve ₹${formatInr(safeToSpend.chosen_reserve)}`
                    : t.recalculate}
                </Text>
              </View>
              <View style={styles.walletCircle}>
                <WalletVectorIcon size={28} />
              </View>
            </View>

            <Pressable
              style={styles.rowBetween}
              onPress={() => setShowAdjustSafe((v) => !v)}
            >
              <Text style={styles.fieldLabel}>
                {t.cash} ₹{availableFunds} · {t.earn} ₹{expectedIncome} ({periodDays}d)
              </Text>
              <Text style={styles.addLink}>{showAdjustSafe ? t.hide : t.customize}</Text>
            </Pressable>

            {showAdjustSafe && (
              <View style={{ gap: 8 }}>
                <View style={styles.chipWrap}>
                  {["2000", "4500", "7500"].map((val) => (
                    <QuickChip
                      key={val}
                      label={`${t.cash} ₹${formatInr(val).replace(".00", "")}`}
                      selected={availableFunds === val + ".00"}
                      onPress={() => edit({ available_funds: val + ".00" })}
                    />
                  ))}
                </View>
                <View style={styles.chipWrap}>
                  {["0", "2000", "3000", "4500", "6500"].map((val) => (
                    <QuickChip
                      key={val}
                      label={`${t.earn} ₹${formatInr(val).replace(".00", "")}`}
                      selected={expectedIncome === val + ".00"}
                      onPress={() => edit({ expected_income: val + ".00" })}
                    />
                  ))}
                </View>
                <View style={styles.chipWrap}>
                  {["7", "14", "30"].map((d) => (
                    <QuickChip
                      key={d}
                      label={`${d} ${t.days}`}
                      selected={periodDays === d}
                      onPress={() => edit({ period_days: Number(d) })}
                    />
                  ))}
                </View>
                <PrimaryButton label={t.recalculate} onPress={handleCalculate} tone="primary" />
              </View>
            )}
          </SectionCard>

          <SectionCard>
            <View style={styles.rowBetween}>
              <Text style={styles.sectionTitle}>{t.yourExpenses}</Text>
              <Pressable onPress={() => setSubTab("bills")}>
                <Text style={styles.addLink}>{t.manageAll}</Text>
              </Pressable>
            </View>
            {obligations.slice(0, 4).map((ob) => {
              const icon =
                ob.category === "rent" ? "🏠" : ob.category === "emi" ? "💳" : "🍽️";
              const bg =
                ob.category === "rent"
                  ? "#FFEDD5"
                  : ob.category === "emi"
                    ? "#DBEAFE"
                    : "#F3E8FF";
              return (
                <View key={ob.id} style={styles.expenseIconRow}>
                  <View style={[styles.expenseCatBadge, { backgroundColor: bg }]}>
                    <Text style={{ fontSize: 16 }}>{icon}</Text>
                  </View>
                  <View style={{ flex: 1 }}>
                    <Text style={styles.billTitle}>{localizeDynamicText(ob.title, language)}</Text>
                    <Text style={styles.metaText}>{t.due}: {ob.due_date}</Text>
                  </View>
                  <Text style={styles.billAmount}>₹{formatInr(ob.amount).replace(".00", "")}</Text>
                </View>
              );
            })}
            <View style={styles.tipBanner}>
              <Text style={{ fontSize: 20 }}>💡</Text>
              <Text style={styles.tipText}>{t.tipText}</Text>
            </View>
            <PrimaryButton label={t.adjustPlan} onPress={() => setSubTab("whatif")} tone="navy" />
          </SectionCard>
        </>
      )}

      {subTab === "whatif" && (
        <SectionCard>
          <View style={styles.rowBetween}>
            <Text style={styles.sectionTitle}>{t.whatIfTitle}</Text>
            <StatusPill label={t.liveSimulator} tone="info" />
          </View>
          <Text style={styles.helperText}>{t.whatIfHelper}</Text>
          <Text style={styles.metaText}>
            {t.cash} ₹{availableFunds} · {t.earn} ₹{expectedIncome} ({periodDays}d)
          </Text>

          {[
            {
              key: "drop35" as const,
              icon: "↘️",
              bg: "#FEE2E2",
              title: t.drop35,
              active: incomeDropPct === "35",
            },
            {
              key: "daysoff2" as const,
              icon: "📅",
              bg: "#DCFCE7",
              title: t.daysOff2,
              active: daysOff === "2",
            },
            {
              key: "repair2000" as const,
              icon: "🔧",
              bg: "#DBEAFE",
              title: t.repair2000,
              active: unexpectedExpense === "2000",
            },
            {
              key: "delay1500" as const,
              icon: "🕒",
              bg: "#F3E8FF",
              title: t.delay1500,
              active: delayedPayout === "1500",
            },
          ].map((row) => (
            <SpringPressable
              key={row.key}
              style={[styles.whatIfPillRow, row.active && styles.whatIfPillActive]}
              onPress={() => applyPreset(row.key)}
            >
              <View style={[styles.whatIfIconBadge, { backgroundColor: row.bg }]}>
                <Text style={{ fontSize: 16 }}>{row.icon}</Text>
              </View>
              <Text style={styles.whatIfPillTitle}>{row.title}</Text>
              <Text style={{ color: colors.textMuted, fontSize: 16 }}>›</Text>
            </SpringPressable>
          ))}

          {scenarioResult ? (
            <AnimatedEntrance delay={20} distance={10}>
              <View style={styles.impactSkyBox}>
                <Text style={{ fontSize: 20 }}>📊</Text>
                <View style={{ flex: 1 }}>
                  <Text style={styles.impactSkyTitle}>
                    {scenarioResult.scenario_is_shortfall
                      ? `${t.shortfallLabel}: ₹${formatInr(scenarioResult.scenario_shortfall).replace(".00", "")}`
                      : `${t.netChange}: ₹${formatInr(scenarioResult.net_impact_delta).replace(".00", "")}`}
                  </Text>
                </View>
              </View>
            </AnimatedEntrance>
          ) : (
            <PrimaryButton label={t.runImpact} onPress={handleRunScenario} tone="navy" />
          )}

          <PrimaryButton label={t.seeDetailedPlan} onPress={() => setSubTab("twin")} tone="primary" />

          {scenarioResult && (
            <AnimatedEntrance delay={20} distance={12}>
              <View
                style={[
                  styles.resultCard,
                  scenarioResult.scenario_is_shortfall ? styles.shortfallCard : styles.safeCard,
                ]}
              >
                <View style={styles.compareRow}>
                  <View style={styles.compareBox}>
                    <Text style={styles.metaText}>{t.beforeBaseline}</Text>
                    <CountUpAmount
                      value={
                        scenarioResult.baseline_is_shortfall
                          ? scenarioResult.baseline_shortfall
                          : scenarioResult.baseline_projected_discretionary
                      }
                      prefix={scenarioResult.baseline_is_shortfall ? "-₹" : "₹"}
                      style={styles.compareVal}
                    />
                  </View>
                  <View style={styles.compareBox}>
                    <Text style={styles.metaText}>{t.afterScenario}</Text>
                    <CountUpAmount
                      value={
                        scenarioResult.scenario_is_shortfall
                          ? scenarioResult.scenario_shortfall
                          : scenarioResult.scenario_projected_discretionary
                      }
                      prefix={scenarioResult.scenario_is_shortfall ? "-₹" : "₹"}
                      style={[
                        styles.compareVal,
                        scenarioResult.scenario_is_shortfall && { color: colors.coral },
                      ]}
                    />
                  </View>
                </View>
                <Text style={styles.metaBold}>
                  {t.netChange}: ₹{formatInr(scenarioResult.net_impact_delta)}
                </Text>
                <Text style={styles.bodyText}>{scenarioResult.formula_explanation}</Text>
                <View style={styles.chipWrap}>
                  {scenarioResult.input_labels.map((lbl, idx) => (
                    <StatusPill
                      key={idx}
                      label={`${lbl.name}: ${lbl.value}${lbl.provenance === "hypothetical" ? " (test)" : ""}`}
                      tone={lbl.provenance === "hypothetical" ? "warning" : "neutral"}
                    />
                  ))}
                </View>
                {scenarioResult.warnings.map((w, idx) => (
                  <Text key={idx} style={styles.warningLine}>
                    • {w}
                  </Text>
                ))}
              </View>
            </AnimatedEntrance>
          )}
        </SectionCard>
      )}

      {subTab === "twin" && <ForecastPanel key={`fc-${opportunityToken}`} token={opportunityToken} />}
      {subTab === "twin" && (
        <SectionCard>
          <View style={styles.rowBetween}>
            <Text style={styles.sectionTitle}>{t.twinTitle}</Text>
            <StatusPill label={t.rangeForecast} tone="info" />
          </View>
          <Text style={styles.helperText}>{t.twinHelper}</Text>

          <View style={styles.chipWrap}>
            <QuickChip
              label="⛽ +15% Petrol"
              selected={fuelChangePct === "15"}
              onPress={() => setFuelChangePct((p) => (p === "15" ? "0" : "15"))}
            />
            <QuickChip
              label="🛌 3 Days Off"
              selected={twinDaysOff === "3"}
              onPress={() => setTwinDaysOff((p) => (p === "3" ? "0" : "3"))}
            />
            <QuickChip
              label="🔧 ₹3,000 Repair"
              selected={twinRepair === "3000"}
              onPress={() => setTwinRepair((p) => (p === "3000" ? "0" : "3000"))}
            />
            <QuickChip
              label="⏳ ₹1,500 Delayed"
              selected={twinDelayedAmt === "1500"}
              onPress={() => setTwinDelayedAmt((p) => (p === "1500" ? "0" : "1500"))}
            />
            <QuickChip
              label="➕ ₹400/wk Cost"
              selected={twinRecurring === "400"}
              onPress={() => setTwinRecurring((p) => (p === "400" ? "0" : "400"))}
            />
            <QuickChip
              label="📉 -50% Demand"
              selected={demandDropPct === "50"}
              onPress={() => setDemandDropPct((p) => (p === "50" ? "0" : "50"))}
            />
            <QuickChip
              label="🚫 No Income (100%)"
              selected={demandDropPct === "100"}
              onPress={() => setDemandDropPct((p) => (p === "100" ? "0" : "100"))}
            />
          </View>

          <Text style={styles.metaText}>
            Assumptions: Opening Cash ₹{availableFunds} · Fuel +{fuelChangePct}% · Demand -{demandDropPct}% · {twinDaysOff} days off · Repair ₹{twinRepair} · Delay ₹{twinDelayedAmt} · Voice: “Open Digital Twin”
          </Text>

          <PrimaryButton
            label={t.simulateTwin}
            onPress={handleRunDigitalTwin}
            tone="primary"
          />

          {digitalTwin && (() => {
            const maxBal = Math.max(
              ...digitalTwin.timeline.map((p) => Math.max(parseFloat(p.closing_high) || 0, 1)),
              1
            );
            const sampledDays = digitalTwin.timeline.filter(
              (d) => d.day_index === 1 || d.day_index % 3 === 0 || d.events.length > 0 || d.day_index === digitalTwin.horizon_days
            );
            return (
              <AnimatedEntrance delay={20} distance={12}>
                <View style={styles.twinResultBox}>
                  <View style={styles.compareRow}>
                    <View style={styles.compareBox}>
                      <Text style={styles.metaText}>{t.day30Expected}</Text>
                      <CountUpAmount
                        value={digitalTwin.ending_expected_balance}
                        style={styles.compareVal}
                      />
                      <Text style={styles.metaText}>
                        ₹{formatInr(digitalTwin.ending_low_balance)} – ₹
                        {formatInr(digitalTwin.ending_high_balance)}
                      </Text>
                    </View>
                    <View style={styles.compareBox}>
                      <Text style={styles.metaText}>{t.lowestPoint}</Text>
                      <CountUpAmount
                        value={digitalTwin.lowest_expected_balance}
                        style={[
                          styles.compareVal,
                          parseFloat(digitalTwin.lowest_expected_balance) < 0 && {
                            color: colors.coral,
                          },
                        ]}
                      />
                      <Text style={styles.metaText}>{digitalTwin.lowest_balance_date}</Text>
                    </View>
                  </View>

                  <Text style={styles.metaBold}>
                    Smoothed active-day income band: ₹{formatInr(digitalTwin.income_forecast.daily_low)} – ₹
                    {formatInr(digitalTwin.income_forecast.daily_high)}/day (method:{" "}
                    {digitalTwin.income_forecast.method})
                  </Text>
                  <View style={styles.chipWrap}>
                    <StatusPill
                      label={digitalTwin.is_hypothetical !== false ? "Hypothetical Simulation" : "Actual"}
                      tone="warning"
                    />
                    {digitalTwin.protection_status && (
                      <StatusPill
                        label={`Protection: ${digitalTwin.protection_status}`}
                        tone={digitalTwin.protection_status === "shortfall_risk" ? "danger" : "info"}
                      />
                    )}
                    {digitalTwin.forecast_model_name && (
                      <StatusPill label={`Forecast: ${digitalTwin.forecast_model_name}`} tone="neutral" />
                    )}
                  </View>
                  {digitalTwin.total_projected_net_earnings !== undefined && (
                    <Text style={styles.metaText}>
                      Projected Net Earnings: ₹{formatInr(digitalTwin.total_projected_net_earnings)} · Pending Settlements: ₹
                      {formatInr(digitalTwin.total_pending_settlements || "0")}
                    </Text>
                  )}
                  {!!digitalTwin.protection_summary && (
                    <Text style={styles.metaText}>{digitalTwin.protection_summary}</Text>
                  )}
                  <Text style={styles.metaText}>{digitalTwin.income_forecast.uncertainty_note}</Text>

                  <View style={styles.timelineWrap}>
                    <Text style={styles.metaBold}>{t.milestones}</Text>
                    {sampledDays.slice(0, 12).map((pt) => {
                      const val = parseFloat(pt.closing_expected) || 0;
                      const pct = Math.max(0, Math.round((Math.max(0, val) / maxBal) * 100));
                      return (
                        <View key={pt.day_index} style={styles.twinRow}>
                          <Text style={styles.twinDate}>
                            D{pt.day_index} {pt.label}
                          </Text>
                          <View style={{ flex: 1, gap: 2 }}>
                            <AnimatedProgressBar
                              percent={pct}
                              fillColor={val < 0 ? colors.coral : colors.primary}
                              height={6}
                              delay={40}
                            />
                            {pt.events.length > 0 && (
                              <Text style={styles.twinEvent}>{pt.events.join(" · ")}</Text>
                            )}
                          </View>
                          <Text
                            style={[
                              styles.twinBal,
                              val < 0 && { color: colors.coral },
                            ]}
                          >
                            ₹{formatInr(pt.closing_expected)}
                          </Text>
                        </View>
                      );
                    })}
                  </View>

                  {digitalTwin.warnings.map((w, idx) => (
                    <Text key={idx} style={styles.warningLine}>
                      • {w}
                    </Text>
                  ))}
                </View>
              </AnimatedEntrance>
            );
          })()}
        </SectionCard>
      )}

      {subTab === "bills" && (
        <>
          <SectionCard>
            <View style={styles.rowBetween}>
              <Text style={styles.sectionTitle}>{t.billsAndGoals} ({obligations.length})</Text>
              <Pressable onPress={() => setShowAddBill((p) => !p)}>
                <Text style={styles.addLink}>{showAddBill ? t.hide : t.addBill}</Text>
              </Pressable>
            </View>
            {showAddBill && (
              <View style={styles.inlineBox}>
                <Text style={styles.helperText}>
                  Tap a bill preset or say “Add rent bill 6000 due in 5 days” via Voice Mic:
                </Text>
                <View style={styles.chipWrap}>
                  {[
                    { title: "Room Rent", cat: "rent", amt: "5500", days: "5" },
                    { title: "Bike EMI", cat: "emi", amt: "2400", days: "7" },
                    { title: "Mobile Recharge", cat: "utility", amt: "399", days: "10" },
                    { title: "Electricity Bill", cat: "bill", amt: "850", days: "12" },
                  ].map((b) => (
                    <QuickChip
                      key={b.title}
                      label={`${b.title} ₹${b.amt}`}
                      selected={newBillTitle === b.title && newBillAmount === b.amt}
                      onPress={() => {
                        setNewBillTitle(b.title);
                        setNewBillCategory(b.cat);
                        setNewBillAmount(b.amt);
                        setNewBillDaysAhead(b.days);
                      }}
                    />
                  ))}
                </View>
                <PrimaryButton
                  label={`Save ${newBillTitle} (₹${newBillAmount} due in ${newBillDaysAhead}d)`}
                  onPress={handleSaveNewBill}
                  tone="primary"
                />
              </View>
            )}
            {obligations.map((ob) => (
              <View key={ob.id} style={styles.billRow}>
                <View style={{ flex: 1, gap: 4 }}>
                  <View style={styles.rowGap}>
                    <Text style={styles.billTitle}>{ob.title}</Text>
                    <StatusPill
                      label={ob.status.toUpperCase()}
                      tone={ob.status === "paid" ? "success" : "warning"}
                    />
                  </View>
                  <Text style={styles.metaText}>
                    Due {ob.due_date} · {ob.category.toUpperCase()} ·{" "}
                    {ob.is_essential ? "Essential" : "Optional"}
                  </Text>
                </View>
                <View style={styles.rightCol}>
                  <Text style={styles.billAmount}>₹{formatInr(ob.amount)}</Text>
                  <View style={styles.rowGap}>
                    <SpringPressable
                      style={styles.toggleBtn}
                      onPress={() => onToggleObligationStatus(ob)}
                    >
                      <Text style={styles.toggleBtnText}>
                        {ob.status === "paid" ? "Undo Paid" : "Mark Paid"}
                      </Text>
                    </SpringPressable>
                    <Pressable
                      style={styles.deleteBtn}
                      onPress={() => onDeleteObligation(ob.id)}
                    >
                      <Text style={styles.deleteBtnText}>Delete</Text>
                    </Pressable>
                  </View>
                </View>
              </View>
            ))}
          </SectionCard>

          <SectionCard>
            <View style={styles.rowBetween}>
              <Text style={styles.sectionTitle}>{t.emergencyGoals} ({reserves.length})</Text>
              <Pressable onPress={() => setShowAddReserve((p) => !p)}>
                <Text style={styles.addLink}>{showAddReserve ? t.hide : t.addGoal}</Text>
              </Pressable>
            </View>
            {showAddReserve && (
              <View style={styles.inlineBox}>
                <Text style={styles.helperText}>
                  Tap a reserve target or say “Set emergency reserve 5000” via Voice Mic:
                </Text>
                <View style={styles.chipWrap}>
                  {[
                    { name: "Emergency Buffer", amt: "3000" },
                    { name: "Rainy Week Buffer", amt: "5000" },
                    { name: "Repair Fund", amt: "7500" },
                  ].map((g) => (
                    <QuickChip
                      key={g.name}
                      label={`${g.name} ₹${g.amt}`}
                      selected={newReserveName === g.name && newReserveTarget === g.amt}
                      onPress={() => {
                        setNewReserveName(g.name);
                        setNewReserveTarget(g.amt);
                      }}
                    />
                  ))}
                </View>
                <PrimaryButton
                  label={`Save ${newReserveName} (₹${newReserveTarget})`}
                  onPress={handleSaveNewReserve}
                  tone="navy"
                />
              </View>
            )}
            {reserves.map((res, idx) => {
              const cur = parseFloat(res.current_amount) || 0;
              const tgt = parseFloat(res.target_amount) || 1;
              const pct = Math.min(100, Math.round((cur / tgt) * 100));
              return (
                <View key={res.id} style={styles.reserveItem}>
                  <View style={styles.rowBetween}>
                    <Text style={styles.billTitle}>{res.goal_name}</Text>
                    <Text style={styles.metaBold}>
                      ₹{formatInr(res.current_amount)} / ₹{formatInr(res.target_amount)} ({pct}%)
                    </Text>
                  </View>
                  <AnimatedProgressBar
                    percent={pct}
                    fillColor={colors.primary}
                    delay={100 + idx * 100}
                  />
                </View>
              );
            })}
          </SectionCard>
          <SavingsRunwayPanel token={opportunityToken} />
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: spacing.md, gap: 12, paddingBottom: 28 },
  segmentBar: {
    flexDirection: "row",
    backgroundColor: "#E2E8F0",
    borderRadius: radii.md,
    padding: 3,
    gap: 3,
  },
  segmentBtn: { flex: 1, paddingVertical: 8, borderRadius: 9, alignItems: "center" },
  segmentActive: { backgroundColor: colors.white },
  segmentText: { fontSize: 12, fontWeight: "700", color: colors.textSecondary },
  segmentTextActive: { color: colors.navy },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  rowGap: { flexDirection: "row", alignItems: "center", gap: 6, flexWrap: "wrap" },
  twoCol: { flexDirection: "row", gap: 10 },
  sectionTitle: { fontSize: 15, fontWeight: "800", color: colors.text },
  helperText: { fontSize: 12, color: colors.textSecondary, lineHeight: 18 },
  fieldLabel: { fontSize: 12, fontWeight: "700", color: colors.textSecondary },
  chipWrap: { flexDirection: "row", flexWrap: "wrap", gap: 7 },
  input: {
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.md,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: colors.text,
    backgroundColor: colors.white,
  },
  resultCard: { borderRadius: radii.md, padding: 14, borderWidth: 1, gap: 7, marginTop: 4 },
  safeCard: { backgroundColor: colors.emeraldBg, borderColor: colors.emeraldBorder },
  shortfallCard: { backgroundColor: colors.coralBg, borderColor: colors.coralBorder },
  resultAmount: { fontSize: 28, fontWeight: "800", color: colors.text },
  bodyText: { fontSize: 13, color: colors.text, lineHeight: 19 },
  metaText: { fontSize: 12, color: colors.textMuted },
  metaBold: { fontSize: 12, fontWeight: "700", color: colors.text },
  warningLine: { fontSize: 12, color: colors.amber, fontWeight: "600", lineHeight: 17 },
  compareRow: { flexDirection: "row", gap: 10 },
  compareBox: {
    flex: 1,
    backgroundColor: colors.white,
    borderRadius: radii.sm,
    padding: 10,
    borderWidth: 1,
    borderColor: colors.border,
  },
  compareVal: { fontSize: 18, fontWeight: "800", color: colors.text, marginTop: 2 },
  billRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingTop: 10,
    borderTopWidth: 1,
    borderTopColor: "#F1F5F9",
    gap: 8,
  },
  rightCol: { alignItems: "flex-end", gap: 5 },
  billTitle: { fontSize: 14, fontWeight: "700", color: colors.text },
  billAmount: { fontSize: 15, fontWeight: "800", color: colors.text },
  toggleBtn: {
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.sm,
    paddingHorizontal: 9,
    paddingVertical: 4,
    backgroundColor: colors.surfaceMuted,
  },
  toggleBtnText: { fontSize: 11, fontWeight: "700", color: colors.text },
  reserveItem: { gap: 6, paddingTop: 6, borderTopWidth: 1, borderTopColor: "#F1F5F9" },
  track: { height: 8, borderRadius: radii.pill, backgroundColor: "#E2E8F0", overflow: "hidden" },
  fillReserve: { height: 8, backgroundColor: colors.primary, borderRadius: radii.pill },
  addLink: { fontSize: 12, fontWeight: "800", color: colors.primary },
  inlineBox: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.md,
    padding: 10,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    gap: 8,
  },
  deleteBtn: {
    borderWidth: 1,
    borderColor: colors.coralBorder,
    borderRadius: radii.sm,
    paddingHorizontal: 8,
    paddingVertical: 4,
    backgroundColor: colors.coralBg,
  },
  deleteBtnText: { fontSize: 11, fontWeight: "700", color: colors.coral },
  twinResultBox: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.md,
    padding: 12,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    gap: 8,
    marginTop: 4,
  },
  timelineWrap: { gap: 6, paddingTop: 4, borderTopWidth: 1, borderTopColor: colors.border },
  twinRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  twinDate: { width: 68, fontSize: 11, fontWeight: "700", color: colors.textSecondary },
  twinEvent: { fontSize: 10, color: colors.amber, fontWeight: "600" },
  twinBal: { width: 78, fontSize: 11, fontWeight: "800", color: colors.text, textAlign: "right" },
  mintSpendBanner: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: "#DCFCE7",
    borderColor: "#86EFAC",
    borderWidth: 1,
    borderRadius: radii.lg,
    padding: 14,
    gap: 12,
  },
  mintSpendLabel: { fontSize: 12, fontWeight: "800", color: "#065F46" },
  mintSpendAmount: { fontSize: 30, fontWeight: "900", color: colors.navy },
  mintSpendSub: { fontSize: 11, color: "#047857", fontWeight: "600" },
  walletCircle: {
    width: 52,
    height: 52,
    borderRadius: 16,
    backgroundColor: colors.white,
    alignItems: "center",
    justifyContent: "center",
  },
  expenseIconRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: "#F1F5F9",
  },
  expenseCatBadge: {
    width: 38,
    height: 38,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  tipBanner: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    backgroundColor: "#F1F5F9",
    borderRadius: radii.md,
    padding: 10,
  },
  tipText: { flex: 1, fontSize: 12, color: colors.textSecondary, fontWeight: "600" },
  whatIfPillRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 8,
  },
  whatIfPillActive: {
    backgroundColor: "#EFF6FF",
    borderColor: colors.primary,
  },
  whatIfIconBadge: {
    width: 32,
    height: 32,
    borderRadius: 99,
    alignItems: "center",
    justifyContent: "center",
  },
  whatIfPillTitle: { flex: 1, fontSize: 14, fontWeight: "700", color: colors.navy },
  impactSkyBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    backgroundColor: "#E0F2FE",
    borderColor: "#7DD3FC",
    borderWidth: 1,
    borderRadius: radii.md,
    padding: 12,
  },
  impactSkyTitle: { fontSize: 13, fontWeight: "800", color: "#002970", lineHeight: 18 },
});
