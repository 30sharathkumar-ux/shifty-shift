import { initialPlan, type PlanInputs } from "./src/planning";
import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Platform,
  Pressable,
  SafeAreaView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { StatusBar } from "expo-status-bar";

import { API_BASE_URL, shiftShieldApi } from "./src/api/client";
import { AnimatedEntrance, SkeletonDashboard } from "./src/components/MotionPrimitives";
import {
  BellVectorIcon,
  MicVectorIcon,
  PaytmShiftShieldMark,
} from "./src/components/PaytmBrandLogo";
import { VoiceCommandDock } from "./src/components/VoiceCommandDock";
import { getStrings, LANGUAGE_OPTIONS, nextLanguage } from "./src/i18n/translations";
import { AskAiScreen } from "./src/screens/AskAiScreen";
import type { ActivityFilter } from "./src/types/api";
import { HomeScreen } from "./src/screens/HomeScreen";
import { IncomeLedgerScreen } from "./src/screens/IncomeLedgerScreen";
import { OnboardingScreen } from "./src/screens/OnboardingScreen";
import { PlanScreen } from "./src/screens/PlanScreen";
import { ProfileScreen } from "./src/screens/ProfileScreen";
import { SplashScreen } from "./src/screens/SplashScreen";
import { GmailFixtureScreen, gmailFixtureWeb } from "./src/screens/GmailFixtureScreen";
import { colors, radii } from "./src/theme/tokens";
import { SelectedSmsShare, type SharedDocument } from "./src/ingestion/SelectedSmsShare";
import type { AlertResult } from "./src/ingestion/bankAlerts";
import {
  AuditEvent,
  ConsentRecord,
  CopilotQueryResponse,
  DailyBriefingResponse,
  DemoProfileSummary,
  DigitalTwinResponse,
  Earning,
  Expense,
  ExpenseType,
  FinancialTrendsResponse,
  GigWorkerBFSIBundle,
  GrievanceTicket,
  IncomeShockAnalysis,
  IncomeSource,
  NetEarningsSummary,
  Obligation,
  PayoutStatusResponse,
  ProposedEarningEntry,
  ProposedExpenseEntry,
  SafeToSpendResponse,
  SamplePartnerIncentive,
  SavingsGoal,
  ScamShieldAnalyzeResponse,
  ScenarioComparison,
  WorkCategory,
} from "./src/types/api";

type TabKey = "Home" | "Income" | "Plan" | "Ask AI" | "Profile";

export default function App() {
  return gmailFixtureWeb ? <GmailFixtureScreen /> : <ShiftShieldApp />;
}

function ShiftShieldApp() {
  const [activeTab, setActiveTab] = useState<TabKey>("Home");
  const [profiles, setProfiles] = useState<DemoProfileSummary[]>([]);
  const [activeProfile, setActiveProfile] = useState<DemoProfileSummary | null>(null);
  const [summary, setSummary] = useState<NetEarningsSummary | null>(null);
  const [sources, setSources] = useState<IncomeSource[]>([]);
  const [earnings, setEarnings] = useState<Earning[]>([]);
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [obligations, setObligations] = useState<Obligation[]>([]);
  const [reserves, setReserves] = useState<SavingsGoal[]>([]);
  const [incomeShock, setIncomeShock] = useState<IncomeShockAnalysis | null>(null);
  const [trends, setTrends] = useState<FinancialTrendsResponse | null>(null);
  const [briefing, setBriefing] = useState<DailyBriefingResponse | null>(null);
  const [safeToSpend, setSafeToSpend] = useState<SafeToSpendResponse | null>(null);
  const [scenarioResult, setScenarioResult] = useState<ScenarioComparison | null>(null);
  const [digitalTwin, setDigitalTwin] = useState<DigitalTwinResponse | null>(null);
  const [copilotResponse, setCopilotResponse] = useState<CopilotQueryResponse | null>(null);
  const [scamResult, setScamResult] = useState<ScamShieldAnalyzeResponse | null>(null);
  const [consents, setConsents] = useState<ConsentRecord[]>([]);
  const [auditEvents, setAuditEvents] = useState<AuditEvent[]>([]);
  const [sampleIncentives, setSampleIncentives] = useState<SamplePartnerIncentive[]>([]);
  const [lastPayout, setLastPayout] = useState<PayoutStatusResponse | null>(null);
  const [bfsiBundle, setBfsiBundle] = useState<GigWorkerBFSIBundle | null>(null);
  const [grievances, setGrievances] = useState<GrievanceTicket[]>([]);
  const [speechModeNote, setSpeechModeNote] = useState<string | null>(null);
  const [lastTtsAudioBase64, setLastTtsAudioBase64] = useState<string | null>(null);
  const [lastTranscript, setLastTranscript] = useState<string | null>(null);
  const [voiceLang, setVoiceLang] = useState<string>("en");
  const [pendingVoiceUiAction, setPendingVoiceUiAction] = useState<Record<string, unknown> | null>(null);
  const [planSubTab, setPlanSubTab] = useState<"safe" | "whatif" | "twin" | "bills">("safe");
  const [incomeSubTab, setIncomeSubTab] = useState<"log" | "scan" | "csv" | "history" | "inbox">("history");
  const [activitySelection, setActivitySelection] = useState<{ filter: ActivityFilter; workerId: string }>();
  const [sharedSms, setSharedSms] = useState<AlertResult | null>(null);
  const [sharedDocument, setSharedDocument] = useState<SharedDocument | null>(null);
  const receiveDocument = useCallback((selection: SharedDocument) => {
    setSharedDocument(selection);
    setShowSplash(false);
    setShowOnboarding(false);
    setIncomeSubTab("scan");
    setActiveTab("Income");
  }, []);
  const receiveSmsShare = useCallback((result: AlertResult) => {
    setSharedSms(result);
    setShowSplash(false);
    setShowOnboarding(false);
    setIncomeSubTab("inbox");
    setActiveTab("Income");
  }, []);
  const [askSubTab, setAskSubTab] = useState<"copilot" | "scamshield">("copilot");
  const [incomeFocus, setIncomeFocus] = useState<"earning" | "expense">("earning");
  const [prefillDropPct, setPrefillDropPct] = useState<string>("35");
  const [showOnboarding, setShowOnboarding] = useState<boolean>(false);
  const [showSplash, setShowSplash] = useState<boolean>(true);
  const [voiceOverlayOpen, setVoiceOverlayOpen] = useState<boolean>(false);
  const [autoListenTrigger, setAutoListenTrigger] = useState<number>(0);
  const [isMicListening, setIsMicListening] = useState<boolean>(false);
  const [isMicProcessing, setIsMicProcessing] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const activeProfileRef = useRef<DemoProfileSummary | null>(activeProfile);
  const summaryRef = useRef<NetEarningsSummary | null>(summary);
  const copilotResponseRef = useRef<CopilotQueryResponse | null>(copilotResponse);
  const pendingVoiceUiActionRef = useRef<Record<string, unknown> | null>(pendingVoiceUiAction);

  useEffect(() => {
    activeProfileRef.current = activeProfile;
  }, [activeProfile]);

  useEffect(() => {
    summaryRef.current = summary;
  }, [summary]);

  useEffect(() => {
    copilotResponseRef.current = copilotResponse;
  }, [copilotResponse]);

  useEffect(() => {
    pendingVoiceUiActionRef.current = pendingVoiceUiAction;
  }, [pendingVoiceUiAction]);

  const workerLoad = useRef(0);
  const calculation = useRef(0);
  const loadWorkerData = useCallback(async (profile: DemoProfileSummary, quiet = false) => {
    const loadId = ++workerLoad.current;
    const planId = ++calculation.current;
    if (!quiet) setLoading(true);
    setError(null);
    try {
      const token = profile.access_token;
      const [
        sumData,
        srcData,
        earnData,
        expData,
        obData,
        resData,
        shockData,
        trendData,
        briefingData,
        consentData,
        auditData,
        incentiveData,
        bundleData,
        grievanceData,
      ] = await Promise.all([
        shiftShieldApi.getNetEarningsSummary(token),
        shiftShieldApi.listSources(token),
        shiftShieldApi.listEarnings(token),
        shiftShieldApi.listExpenses(token),
        shiftShieldApi.listObligations(token),
        shiftShieldApi.listReserves(token),
        shiftShieldApi.analyzeIncomeShock(token),
        shiftShieldApi.getFinancialTrends(token, 21),
        shiftShieldApi.getDailyBriefing(token),
        shiftShieldApi.listConsents(token),
        shiftShieldApi.listAuditEvents(token),
        shiftShieldApi.listSampleIncentives(token),
        shiftShieldApi.getBfsiBundle(token),
        shiftShieldApi.listGrievances(token),
      ]);
      if (loadId !== workerLoad.current) return;
      const inputs = initialPlan(sumData, profile.worker.obligation_horizon_days ?? 14);
      const stsData = await shiftShieldApi.calculateSafeToSpend(token, inputs);

      if (loadId !== workerLoad.current) return;
      if (quiet && activeProfileRef.current?.worker.id !== profile.worker.id) return;
      setSummary(sumData);
      if (planId === calculation.current) setSafeToSpend(stsData);
      setSources(srcData);
      setEarnings(earnData);
      setExpenses(expData);
      setObligations(obData);
      setReserves(resData);
      setIncomeShock(shockData);
      setTrends(trendData);
      setBriefing(briefingData);
      setConsents(consentData);
      setAuditEvents(auditData);
      setSampleIncentives(incentiveData);
      setBfsiBundle(bundleData);
      setGrievances(grievanceData);
    } catch (err) {
      if (loadId === workerLoad.current) {
        setError(err instanceof Error ? err.message : "Failed to load worker data");
      }
    } finally {
      if (loadId === workerLoad.current) setLoading(false);
    }
  }, []);

  const initializeApp = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await shiftShieldApi.listDemoProfiles();
      setProfiles(list);
      const preferred =
        list.find((p) => p.worker.external_auth_id === "demo-ravi") || list[0];
      if (preferred) {
        setActiveProfile(preferred);
        await loadWorkerData(preferred);
      } else {
        setLoading(false);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? `Backend unreachable at ${API_BASE_URL} (${err.message}). Start FastAPI with --host 0.0.0.0 --port 8002.`
          : `Backend unreachable at ${API_BASE_URL}`
      );
      setLoading(false);
    }
  }, [loadWorkerData]);

  useEffect(() => {
    initializeApp();
  }, [initializeApp]);

  const handleSelectProfile = async (profile: DemoProfileSummary) => {
    setActiveProfile(profile);
    setSafeToSpend(null);
    setScenarioResult(null);
    setDigitalTwin(null);
    setCopilotResponse(null);
    setScamResult(null);
    setLastPayout(null);
    setPendingVoiceUiAction(null);
    setLastTranscript(null);
    setVoiceLang(profile.worker.preferred_language || "en");
    await loadWorkerData(profile);
    setActiveTab("Home");
  };

  const handleAddEarning = async (payload: {
    source_id: string;
    gross_amount: string;
    deduction_amount: string;
  }) => {
    if (!activeProfile) return;
    await shiftShieldApi.createEarning(activeProfile.access_token, {
      ...payload,
      earned_at: new Date().toISOString(),
    });
    await loadWorkerData(activeProfile);
  };

  const handleAddExpense = async (payload: {
    category: string;
    amount: string;
    expense_type: ExpenseType;
  }) => {
    if (!activeProfile) return;
    await shiftShieldApi.createExpense(activeProfile.access_token, {
      ...payload,
      spent_at: new Date().toISOString(),
    });
    await loadWorkerData(activeProfile);
  };

  const handlePreviewCsv = async (sourceId: string, csvContent: string) => {
    if (!activeProfile) throw new Error("No active worker profile");
    return shiftShieldApi.previewCsvImport(activeProfile.access_token, sourceId, csvContent);
  };

  const handleCommitCsv = async (sourceId: string, csvContent: string) => {
    if (!activeProfile) throw new Error("No active worker profile");
    const res = await shiftShieldApi.commitCsvImport(
      activeProfile.access_token,
      sourceId,
      csvContent
    );
    await loadWorkerData(activeProfile);
    return res;
  };

  const handleCalculateSafeToSpend = async (payload: PlanInputs) => {
    if (!activeProfile) return;
    const id = ++calculation.current;
    setError(null);
    try {
      const result = await shiftShieldApi.calculateSafeToSpend(activeProfile.access_token, payload);
      if (id === calculation.current && result.worker_id === activeProfileRef.current?.worker.id) {
        setSafeToSpend(result);
      }
    } catch (err) {
      if (id === calculation.current) setError(err instanceof Error ? err.message : "Calculation failed");
    }
  };

  const handleToggleObligationStatus = async (ob: Obligation) => {
    if (!activeProfile) return;
    const nextStatus = ob.status === "paid" ? "upcoming" : "paid";
    await shiftShieldApi.updateObligationStatus(activeProfile.access_token, ob.id, nextStatus);
    setSafeToSpend(null);
    setScenarioResult(null);
    await loadWorkerData(activeProfile);
  };

  const handleAddSource = async (payload: {
    source_name: string;
    work_category: WorkCategory;
  }) => {
    if (!activeProfile) return;
    await shiftShieldApi.createSource(activeProfile.access_token, payload);
    await loadWorkerData(activeProfile);
  };

  const handleAddObligation = async (payload: {
    title: string;
    category: string;
    amount: string;
    due_date: string;
    is_essential: boolean;
  }) => {
    if (!activeProfile) return;
    await shiftShieldApi.createObligation(activeProfile.access_token, payload);
    setSafeToSpend(null);
    setScenarioResult(null);
    await loadWorkerData(activeProfile);
  };

  const handleDeleteObligation = async (obligationId: string) => {
    if (!activeProfile) return;
    await shiftShieldApi.deleteObligation(activeProfile.access_token, obligationId);
    setSafeToSpend(null);
    setScenarioResult(null);
    await loadWorkerData(activeProfile);
  };

  const handleAddReserve = async (payload: {
    goal_name: string;
    target_amount: string;
    current_amount: string;
  }) => {
    if (!activeProfile) return;
    await shiftShieldApi.createReserve(activeProfile.access_token, payload);
    setSafeToSpend(null);
    setScenarioResult(null);
    await loadWorkerData(activeProfile);
  };

  const handleCreateCustomProfile = async (payload: {
    name: string;
    external_auth_id: string;
    preferred_language: string;
    categories: WorkCategory[];
    initialSourceName: string;
    initialSourceCategory: WorkCategory;
    initialBillTitle?: string;
    initialBillAmount?: string;
    initialReserveTarget?: string;
  }) => {
    const onboarded = await shiftShieldApi.onboardWorker({
      name: payload.name,
      external_auth_id: payload.external_auth_id,
      preferred_language: payload.preferred_language,
      categories: payload.categories.map((c) => ({ category: c })),
    });
    const token = onboarded.access_token;

    await shiftShieldApi.createSource(token, {
      source_name: payload.initialSourceName,
      work_category: payload.initialSourceCategory,
    });

    if (payload.initialBillTitle && payload.initialBillAmount) {
      const due = new Date(Date.now() + 7 * 86400_000).toISOString().slice(0, 10);
      await shiftShieldApi.createObligation(token, {
        title: payload.initialBillTitle,
        category: "rent",
        amount: payload.initialBillAmount,
        due_date: due,
        is_essential: true,
      });
    }

    if (payload.initialReserveTarget) {
      await shiftShieldApi.createReserve(token, {
        goal_name: "Emergency Buffer",
        target_amount: payload.initialReserveTarget,
      });
    }

    const newSummary: DemoProfileSummary = {
      worker: onboarded.worker,
      access_token: token,
      token_type: onboarded.token_type,
      note: "Custom worker profile created in this session.",
    };
    setProfiles((prev) => [newSummary, ...prev]);
    setActiveProfile(newSummary);
    setSafeToSpend(null);
    setScenarioResult(null);
    setCopilotResponse(null);
    setScamResult(null);
    setLastPayout(null);
    setShowOnboarding(false);
    setActiveTab("Home");
    await loadWorkerData(newSummary);
  };

  const handleSimulateScenario = async (payload: {
    available_cash: string;
    baseline_expected_income: string;
    period_days: number;
    income_drop_pct: string;
    days_off: number;
    unexpected_expense: string;
    delayed_payout_amount: string;
  }) => {
    if (!activeProfile) return;
    const res = await shiftShieldApi.simulateScenario(activeProfile.access_token, payload);
    setScenarioResult(res);
  };

  const handleSimulateDigitalTwin = async (payload: {
    opening_available_cash: string;
    fuel_cost_change_pct: string;
    demand_drop_pct?: string;
    days_off: number;
    repair_expense: string;
    delayed_payout_amount: string;
    payout_delay_days: number;
    new_recurring_expense: string;
  }) => {
    if (!activeProfile) return;
    const res = await shiftShieldApi.simulateDigitalTwin(activeProfile.access_token, payload);
    setDigitalTwin(res);
  };

  const handleOpenSimulatorFromShock = (dropPct: string) => {
    setPrefillDropPct(dropPct);
    setPlanSubTab("whatif");
    setActiveTab("Plan");
  };

  const handleQuickNavigate = (
    target: "log_earning" | "log_expense" | "ask_ai" | "what_if" | "twin" | "talk" | "protect"
  ) => {
    if (target === "talk") {
      setVoiceOverlayOpen(true);
      setAutoListenTrigger((n) => n + 1);
    } else if (target === "protect") {
      setAskSubTab("scamshield");
      setActiveTab("Ask AI");
    } else if (target === "log_earning") {
      setIncomeSubTab("log");
      setIncomeFocus("earning");
      setActiveTab("Income");
    } else if (target === "log_expense") {
      setIncomeSubTab("log");
      setIncomeFocus("expense");
      setActiveTab("Income");
    } else if (target === "what_if") {
      setPlanSubTab("whatif");
      setActiveTab("Plan");
    } else if (target === "twin") {
      setPlanSubTab("twin");
      setActiveTab("Plan");
    } else {
      setAskSubTab("copilot");
      setActiveTab("Ask AI");
    }
  };

  const executePendingVoiceSave = async () => {
    const pendingCopilot = copilotResponseRef.current || copilotResponse;
    const pendingAction = pendingVoiceUiActionRef.current || pendingVoiceUiAction;
    if (
      pendingCopilot?.requires_confirmation &&
      (pendingCopilot.proposed_earnings.length > 0 || pendingCopilot.proposed_expenses.length > 0)
    ) {
      await handleConfirmProposedEntries(
        pendingCopilot.proposed_earnings,
        pendingCopilot.proposed_expenses
      );
      const doneMsg =
        voiceLang === "kn"
          ? "ಆಯಿತು ಗೆಳೆಯ, ಸೇವ್ ಮಾಡಿದೆ! ನಿಮ್ಮ ಆದಾಯ ಮತ್ತು ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ಅಪ್‌ಡೇಟ್ ಆಗಿದೆ."
          : voiceLang === "hi"
            ? "हो गया दोस्त, सेव कर दिया! आपकी कमाई और डैशबोर्ड अपडेट हो गए हैं।"
            : voiceLang === "ml"
              ? "ശരി സുഹൃത്തേ, സേവ് ചെയ്തു! നിങ്ങളുടെ വരുമാനവും ഡാഷ്‌ബോർഡും പുതുക്കിയിട്ടുണ്ട്."
              : "Done, saved it! Your earnings and dashboard are updated.";
      const cleared: CopilotQueryResponse = {
        ...pendingCopilot,
        requires_confirmation: false,
        proposed_earnings: [],
        proposed_expenses: [],
        reply_text: doneMsg,
      };
      copilotResponseRef.current = cleared;
      setCopilotResponse(cleared);
      return;
    }

    if (pendingAction?.type === "propose_obligation") {
      const dueDays = Number(pendingAction.due_days ?? 7);
      const dueDate = new Date(Date.now() + dueDays * 86400000).toISOString().slice(0, 10);
      await handleAddObligation({
        title: String(pendingAction.title || "Scheduled Bill"),
        category: String(pendingAction.category || "other"),
        amount: String(pendingAction.amount || "0.00"),
        due_date: dueDate,
        is_essential: Boolean(pendingAction.is_essential ?? true),
      });
      pendingVoiceUiActionRef.current = null;
      setPendingVoiceUiAction(null);
      setPlanSubTab("bills");
      setActiveTab("Plan");
      const billMsg =
        voiceLang === "kn"
          ? `ಆಯಿತು ಗೆಳೆಯ! ₹${pendingAction.amount} ಬಿಲ್ ಸೇರಿಸಲಾಗಿದೆ.`
          : voiceLang === "hi"
            ? `ठीक है दोस्त! ₹${pendingAction.amount} का बिल जोड़ दिया गया है।`
            : voiceLang === "ml"
              ? `ശരി സുഹൃത്തേ! ₹${pendingAction.amount} ബിൽ ചേർത്തു.`
              : `Got it! Added your ₹${pendingAction.amount} ${pendingAction.title} bill.`;
      setCopilotResponse((prev) =>
        prev
          ? {
              ...prev,
              requires_confirmation: false,
              reply_text: billMsg,
            }
          : null
      );
      return;
    }

    if (pendingAction?.type === "propose_reserve") {
      await handleAddReserve({
        goal_name: String(pendingAction.goal_name || "Emergency Buffer"),
        target_amount: String(pendingAction.target_amount || "0.00"),
        current_amount: "0.00",
      });
      pendingVoiceUiActionRef.current = null;
      setPendingVoiceUiAction(null);
      setPlanSubTab("bills");
      setActiveTab("Plan");
      const reserveMsg =
        voiceLang === "kn"
          ? `ಸೂಪರ್ ಗೆಳೆಯ! ₹${pendingAction.target_amount} ತುರ್ತು ನಿಧಿ ಗುರಿ ಸೇವ್ ಆಗಿದೆ.`
          : voiceLang === "hi"
            ? `बहुत बढ़िया दोस्त! ₹${pendingAction.target_amount} का इमरजेंसी फंड लक्ष्य सेट हो गया।`
            : voiceLang === "ml"
              ? `അടിപൊളി സുഹൃത്തേ! ₹${pendingAction.target_amount} കരുതൽ നിധി ലക്ഷ്യം സേവ് ചെയ്തു.`
              : `Awesome, set your ₹${pendingAction.target_amount} emergency reserve goal!`;
      setCopilotResponse((prev) =>
        prev
          ? {
              ...prev,
              requires_confirmation: false,
              reply_text: reserveMsg,
            }
          : null
      );
      return;
    }

    if (pendingAction?.type === "propose_grievance") {
      const prof = activeProfileRef.current || activeProfile;
      if (!prof) return;
      const ticket = await shiftShieldApi.fileGrievance(prof.access_token, {
        category: String(pendingAction.category || "payout_delay"),
        subject: String(pendingAction.subject || "Payout Dispute"),
        description: String(pendingAction.description || "Filed by voice"),
        disputed_amount: pendingAction.disputed_amount
          ? String(pendingAction.disputed_amount)
          : undefined,
      });
      pendingVoiceUiActionRef.current = null;
      setPendingVoiceUiAction(null);
      await loadWorkerData(prof);
      setActiveTab("Profile");
      const ticketMsg =
        voiceLang === "kn"
          ? `ನಿಮ್ಮ ದೂರು ${ticket.ticket_id} ಸುರಕ್ಷಿತವಾಗಿ ದಾಖಲಾಗಿದೆ.`
          : voiceLang === "hi"
            ? `आपकी शिकायत ${ticket.ticket_id} सुरक्षित दर्ज कर दी गई है।`
            : voiceLang === "ml"
              ? `നിങ്ങളുടെ പരാതി ${ticket.ticket_id} സുരക്ഷിതമായി രേഖപ്പെടുത്തിയിട്ടുണ്ട്.`
              : `Filed your ticket ${ticket.ticket_id} — we've logged it safely for you.`;
      setCopilotResponse((prev) =>
        prev
          ? {
              ...prev,
              requires_confirmation: false,
              reply_text: ticketMsg,
            }
          : null
      );
    }
  };

  const cancelPendingVoiceSave = () => {
    setPendingVoiceUiAction(null);
    const skipMsg =
      voiceLang === "kn"
        ? "ಪರವಾಗಿಲ್ಲ ಗೆಳೆಯ, ಬಿಟ್ಟಿದ್ದೇನೆ — ಏನೂ ಸೇವ್ ಆಗಿಲ್ಲ."
        : voiceLang === "hi"
          ? "कोई बात नहीं दोस्त, छोड़ दिया — कुछ भी सेव नहीं हुआ।"
          : voiceLang === "ml"
            ? "സാരമില്ല സുഹൃത്തേ, ഒഴിവാക്കി — ഒന്നും സേവ് ചെയ്തിട്ടില്ല."
            : "No worries, skipped it — nothing was saved.";
    setCopilotResponse((prev) =>
      prev
        ? {
            ...prev,
            requires_confirmation: false,
            proposed_earnings: [],
            proposed_expenses: [],
            reply_text: skipMsg,
          }
        : null
    );
  };

  const applyCopilotSideEffects = async (res: CopilotQueryResponse) => {
    const act = res.ui_action as Record<string, unknown> | null | undefined;
    if (!act || !act.type) return;

    if (act.type === "navigate") {
      const tab = String(act.tab || "Home") as TabKey;
      const sub = act.sub_tab ? String(act.sub_tab) : null;
      if (tab === "Plan" && (sub === "safe" || sub === "whatif" || sub === "twin" || sub === "bills")) {
        setPlanSubTab(sub);
      } else if (tab === "Income" && (sub === "log" || sub === "scan" || sub === "csv" || sub === "history")) {
        setIncomeSubTab(sub);
      } else if (tab === "Ask AI" && (sub === "copilot" || sub === "scamshield")) {
        setAskSubTab(sub);
      }
      setActiveTab(tab);
    } else if (act.type === "switch_language" && act.language) {
      setVoiceLang(String(act.language));
    } else if (act.type === "switch_profile" && act.profile_query) {
      const q = String(act.profile_query).toLowerCase();
      const matched = profiles.find(
        (p) =>
          (p.worker.name || "").toLowerCase().includes(q) ||
          p.worker.external_auth_id.toLowerCase().includes(q)
      );
      if (matched) {
        await handleSelectProfile(matched);
      }
    } else if (
      act.type === "propose_obligation" ||
      act.type === "propose_reserve" ||
      act.type === "propose_grievance"
    ) {
      pendingVoiceUiActionRef.current = act;
      setPendingVoiceUiAction(act);
    } else if (act.type === "confirm_pending") {
      await executePendingVoiceSave();
    } else if (act.type === "cancel_pending") {
      cancelPendingVoiceSave();
    }
  };

  const computeLiveCash = (sumData: NetEarningsSummary | null): string => {
    if (!sumData) return "0.00";
    const net = parseFloat(sumData.net_work_earnings) || 0;
    const house = parseFloat(sumData.recorded_household_expenses) || 0;
    const paidObs = parseFloat(sumData.recorded_financial_obligations_paid) || 0;
    const other = parseFloat(sumData.recorded_other_expenses) || 0;
    return Math.max(0, net - house - paidObs - other).toFixed(2);
  };

  const applyNewCopilotTurn = async (res: CopilotQueryResponse) => {
    const actType = (res.ui_action as Record<string, unknown> | null | undefined)?.type;
    if (actType === "confirm_pending") {
      await executePendingVoiceSave();
      return;
    }
    if (actType === "cancel_pending") {
      cancelPendingVoiceSave();
      return;
    }
    copilotResponseRef.current = res;
    setCopilotResponse(res);
    await applyCopilotSideEffects(res);
  };

  const handleAskCopilot = async (message: string, language?: string) => {
    const prof = activeProfileRef.current || activeProfile;
    if (!prof) return;
    setLastTranscript(message);
    const res = await shiftShieldApi.queryCopilot(prof.access_token, {
      message,
      language: language || voiceLang,
      available_cash: computeLiveCash(summaryRef.current || summary),
    });
    setLastTtsAudioBase64(null);
    await applyNewCopilotTurn(res);
  };

  const handleSendVoiceTranscript = async (transcript: string, languageHint?: string) => {
    const prof = activeProfileRef.current || activeProfile;
    if (!prof) return;
    setLastTranscript(transcript);
    const res = await shiftShieldApi.sendVoiceTranscript(prof.access_token, {
      transcript_text: transcript,
      language_hint: languageHint || voiceLang,
      available_cash: computeLiveCash(summaryRef.current || summary),
    });
    setSpeechModeNote(`${res.stt_provider_mode} / ${res.tts_provider_mode}`);
    setLastTtsAudioBase64(res.tts_audio_base64 ?? null);
    await applyNewCopilotTurn(res.copilot_response);
  };

  const handleSendVoiceAudio = async (payload: {
    fileUri?: string;
    fileName?: string;
    mimeType?: string;
    webFile?: Blob;
    languageHint?: string;
  }) => {
    const prof = activeProfileRef.current || activeProfile;
    if (!prof) return;
    const res = await shiftShieldApi.sendVoiceAudio(prof.access_token, {
      ...payload,
      language_hint: payload.languageHint || voiceLang,
      available_cash: computeLiveCash(summaryRef.current || summary),
    });
    setLastTranscript(res.transcript_text);
    setSpeechModeNote(`${res.stt_provider_mode} / ${res.tts_provider_mode}`);
    setLastTtsAudioBase64(res.tts_audio_base64 ?? null);
    await applyNewCopilotTurn(res.copilot_response);
  };

  const handleConfirmProposedEntries = async (
    proposedEarnings: ProposedEarningEntry[],
    proposedExpenses: ProposedExpenseEntry[]
  ) => {
    const prof = activeProfileRef.current || activeProfile;
    if (!prof) return;
    await shiftShieldApi.confirmCopilotEntries(prof.access_token, {
      confirmed: true,
      earnings: proposedEarnings,
      expenses: proposedExpenses,
    });
    copilotResponseRef.current = null;
    setCopilotResponse(null);
    await loadWorkerData(prof);
  };

  const handleAnalyzeScamMessage = async (messageText: string) => {
    if (!activeProfile) return;
    const res = await shiftShieldApi.analyzeScamMessage(activeProfile.access_token, messageText);
    setScamResult(res);
  };

  const handleToggleConsent = async (consent: ConsentRecord) => {
    if (!activeProfile) return;
    if (consent.consent_status === "granted") {
      await shiftShieldApi.revokeConsent(activeProfile.access_token, consent.id);
    } else {
      await shiftShieldApi.grantConsent(activeProfile.access_token, consent.id);
    }
    await loadWorkerData(activeProfile);
  };

  const handleRequestSandboxPayout = async (incentive: SamplePartnerIncentive) => {
    if (!activeProfile) return;
    const res = await shiftShieldApi.createSandboxPayout(activeProfile.access_token, {
      incentive_id: incentive.incentive_id,
      amount: incentive.amount,
      user_confirmed: true,
    });
    setLastPayout(res);
    const updatedAudits = await shiftShieldApi.listAuditEvents(activeProfile.access_token);
    setAuditEvents(updatedAudits);
  };

  const handleDismissAlert = async (alertId: string) => {
    if (!activeProfile) return;
    await shiftShieldApi.dismissShockAlert(activeProfile.access_token, alertId);
    const refreshed = await shiftShieldApi.analyzeIncomeShock(activeProfile.access_token);
    setIncomeShock(refreshed);
  };

  const handleUpdatePreferences = async (payload: {
    shock_drop_threshold_pct?: string;
    obligation_horizon_days?: number;
  }) => {
    if (!activeProfile) return;
    const updatedWorker = await shiftShieldApi.updateWorkerPreferences(
      activeProfile.access_token,
      payload
    );
    const updatedProfile = { ...activeProfile, worker: updatedWorker };
    setActiveProfile(updatedProfile);
    setProfiles((prev) =>
      prev.map((p) => (p.worker.id === updatedWorker.id ? updatedProfile : p))
    );
    await loadWorkerData(updatedProfile, true);
  };

  const t = getStrings(voiceLang);
  const activeLangBadge =
    LANGUAGE_OPTIONS.find((l) => l.code === voiceLang)?.nativeLabel || voiceLang.toUpperCase();

  return (
    <SafeAreaView style={styles.outerRoot}>
      <StatusBar style="dark" />
      <View style={styles.appShell}>
        <SelectedSmsShare onSelection={receiveSmsShare} onDocument={receiveDocument} />
        {showSplash ? (
          <SplashScreen
            language={voiceLang}
            onChangeLang={(lang) => setVoiceLang(lang)}
            onGetStarted={() => setShowSplash(false)}
            onVoiceStart={() => {
              setShowSplash(false);
              setVoiceOverlayOpen(true);
              setAutoListenTrigger((n) => n + 1);
            }}
          />
        ) : (
          <>
            <View style={styles.header}>
              <Pressable onPress={() => setActiveTab("Home")}>
                <PaytmShiftShieldMark size="sm" />
              </Pressable>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                <Pressable
                  style={styles.bellBtn}
                  onPress={() => {
                    setAskSubTab("scamshield");
                    setActiveTab("Ask AI");
                  }}
                >
                  <BellVectorIcon size={19} />
                  {(briefing?.insights.length || 0) > 0 && <View style={styles.bellBadgeDot} />}
                </Pressable>
                <Pressable
                  style={styles.switchChip}
                  onPress={() => setVoiceLang((curr) => nextLanguage(curr))}
                >
                  <Text style={styles.switchChipText}>{activeLangBadge} ⌄</Text>
                </Pressable>
              </View>
            </View>

            <View style={styles.content}>
          {showOnboarding ? (
            <OnboardingScreen
              language={voiceLang}
              onCreateProfile={handleCreateCustomProfile}
              onCancel={() => setShowOnboarding(false)}
            />
          ) : (
            <>
              {loading && <SkeletonDashboard />}
              {!loading && error && (
                <View style={styles.errorBox}>
                  <Text style={styles.errorText}>{error}</Text>
                  <Pressable style={styles.retryBtn} onPress={initializeApp}>
                    <Text style={styles.retryBtnText}>Retry Connection</Text>
                  </Pressable>
                </View>
              )}
              {!loading && activeTab === "Home" && (
                <AnimatedEntrance key="tab-home" delay={0} distance={10} style={{ flex: 1 }}>
                  <HomeScreen
                    key={activeProfile?.worker.id}
                    summary={summary}
                    token={activeProfile?.access_token ?? ""}
                    onOpenActivity={filter => {
                      if (!activeProfile) return;
                      setActivitySelection({ filter, workerId: activeProfile.worker.id });
                      setIncomeSubTab("history");
                      setActiveTab("Income");
                    }}
                    safeToSpend={safeToSpend}
                    reserves={reserves}
                    incomeShock={incomeShock}
                    trends={trends}
                    briefing={briefing}
                    bfsiBundle={bfsiBundle}
                    workerName={activeProfile?.worker.name || "Worker"}
                    language={voiceLang}
                    onOpenSimulatorFromShock={handleOpenSimulatorFromShock}
                    onDismissAlert={handleDismissAlert}
                    onQuickNavigate={handleQuickNavigate}
                  />
                </AnimatedEntrance>
              )}
              {!loading && activeTab === "Income" && (
                <AnimatedEntrance key="tab-income" delay={0} distance={10} style={{ flex: 1 }}>
                  <IncomeLedgerScreen
                    key={activeProfile?.worker.id}
                    inboxToken={activeProfile?.access_token ?? ""}
                    sharedDocument={sharedDocument}
                    clearSharedDocument={() => setSharedDocument(null)}
                    sharedSms={sharedSms}
                    clearSharedSms={() => setSharedSms(null)}
                    consents={consents}
                    onInboxPosted={async () => {
                      if (activeProfile) await loadWorkerData(activeProfile, true);
                    }}
                    language={voiceLang}
                    sources={sources}
                    earnings={earnings}
                    expenses={expenses}
                    trends={trends}
                    summary={summary}
                    initialSubTab={incomeSubTab}
                    activitySelection={activitySelection?.workerId === activeProfile?.worker.id ? activitySelection?.filter : undefined}
                    focusSection={incomeFocus}
                    onAddSource={handleAddSource}
                    onAddEarning={handleAddEarning}
                    onAddExpense={handleAddExpense}
                    onPreviewCsv={handlePreviewCsv}
                    onCommitCsv={handleCommitCsv}
                    onExtractDocument={(payload) => {
                      if (!activeProfile) throw new Error("No active profile");
                      return shiftShieldApi.extractDocument(activeProfile.access_token, payload);
                    }}
                    onConfirmExtracted={handleConfirmProposedEntries}
                    onExportSummary={async () => {
                      if (!activeProfile) throw new Error("No active profile");
                      return shiftShieldApi.exportSummary(activeProfile.access_token);
                    }}
                  />
                </AnimatedEntrance>
              )}
              {!loading && activeTab === "Plan" && (
                <AnimatedEntrance key="tab-plan" delay={0} distance={10} style={{ flex: 1 }}>
                  <PlanScreen
                    key={activeProfile?.worker.id}
                    opportunityToken={activeProfile?.access_token ?? ""}
                    language={voiceLang}
                    summary={summary}
                    defaultHorizonDays={activeProfile?.worker.obligation_horizon_days ?? 14}
                    obligations={obligations}
                    reserves={reserves}
                    safeToSpend={safeToSpend}
                    scenarioResult={scenarioResult}
                    digitalTwin={digitalTwin}
                    initialSubTab={planSubTab}
                    prefillDropPct={prefillDropPct}
                    onCalculateSafeToSpend={handleCalculateSafeToSpend}
                    onSimulateScenario={handleSimulateScenario}
                    onSimulateDigitalTwin={handleSimulateDigitalTwin}
                    onToggleObligationStatus={handleToggleObligationStatus}
                    onAddObligation={handleAddObligation}
                    onDeleteObligation={handleDeleteObligation}
                    onAddReserve={handleAddReserve}
                  />
                </AnimatedEntrance>
              )}
              {!loading && activeTab === "Ask AI" && (
                <AnimatedEntrance key="tab-askai" delay={0} distance={10} style={{ flex: 1 }}>
                  <AskAiScreen
                    preferredLanguage={voiceLang}
                    initialMode={askSubTab}
                    lastResponse={copilotResponse}
                    ttsAudioBase64={lastTtsAudioBase64}
                    scamResult={scamResult}
                    speechModeNote={speechModeNote}
                    onAskCopilot={handleAskCopilot}
                    onSendVoiceTranscript={handleSendVoiceTranscript}
                    onSendVoiceAudio={handleSendVoiceAudio}
                    onConfirmProposedEntries={handleConfirmProposedEntries}
                    onAnalyzeScamMessage={handleAnalyzeScamMessage}
                  />
                </AnimatedEntrance>
              )}
              {!loading && activeTab === "Profile" && (
                <AnimatedEntrance key="tab-profile" delay={0} distance={10} style={{ flex: 1 }}>
                  <ProfileScreen
                    token={activeProfile?.access_token}
                    language={voiceLang}
                    onChangeLang={(lang) => setVoiceLang(lang)}
                    profiles={profiles}
                    activeWorkerId={activeProfile?.worker.id ?? null}
                    consents={consents}
                    auditEvents={auditEvents}
                    sampleIncentives={sampleIncentives}
                    lastPayout={lastPayout}
                    grievances={grievances}
                    bfsiBundle={bfsiBundle}
                    onSelectProfile={handleSelectProfile}
                    onOpenOnboarding={() => setShowOnboarding(true)}
                    onUpdatePreferences={handleUpdatePreferences}
                    onToggleConsent={handleToggleConsent}
                    onRequestSandboxPayout={handleRequestSandboxPayout}
                    onFileGrievance={async (payload) => {
                      if (!activeProfile) return;
                      await shiftShieldApi.fileGrievance(activeProfile.access_token, payload);
                      await loadWorkerData(activeProfile);
                    }}
                    onResolveGrievance={async (ticketId) => {
                      if (!activeProfile) return;
                      await shiftShieldApi.resolveGrievance(activeProfile.access_token, ticketId);
                      await loadWorkerData(activeProfile);
                    }}
                  />
                </AnimatedEntrance>
              )}
            </>
          )}
        </View>

        {!loading && activeProfile && !showOnboarding && (
          <VoiceCommandDock
            overlayOpen={voiceOverlayOpen}
            onCloseOverlay={() => setVoiceOverlayOpen(false)}
            onOpenOverlay={() => setVoiceOverlayOpen(true)}
            autoListenTrigger={autoListenTrigger}
            activeLang={voiceLang}
            onChangeLang={(lang) => setVoiceLang(lang)}
            lastTranscript={lastTranscript}
            lastResponse={copilotResponse}
            ttsAudioBase64={lastTtsAudioBase64}
            pendingProposalLabel={
              pendingVoiceUiAction?.type === "propose_obligation"
                ? `Add ₹${pendingVoiceUiAction.amount} ${pendingVoiceUiAction.title} bill`
                : pendingVoiceUiAction?.type === "propose_reserve"
                  ? `Set ₹${pendingVoiceUiAction.target_amount} Emergency Reserve goal`
                  : pendingVoiceUiAction?.type === "propose_grievance"
                    ? `File ${pendingVoiceUiAction.subject}`
                    : copilotResponse?.requires_confirmation
                      ? (() => {
                          const earnLabels = copilotResponse.proposed_earnings.map((e) => {
                            const amt = Math.round(parseFloat(e.gross_amount) || 0);
                            const src = e.source_name && e.source_name !== "Unassigned Source" ? ` ${e.source_name}` : "";
                            return `₹${amt}${src}`;
                          });
                          const expLabels = copilotResponse.proposed_expenses.map((x) => {
                            const amt = Math.round(parseFloat(x.amount) || 0);
                            const specific =
                              x.description && x.description.includes(" (")
                                ? x.description.split(" (")[0].trim()
                                : x.category;
                            return `₹${amt} ${specific}`;
                          });
                          const items = [...earnLabels, ...expLabels];
                          return items.length > 0 ? `Save ${items.join(" & ")}` : "Save entry";
                        })()
                      : null
            }
            onSendVoiceTranscript={handleSendVoiceTranscript}
            onSendVoiceAudio={handleSendVoiceAudio}
            onConfirmPending={executePendingVoiceSave}
            onCancelPending={cancelPendingVoiceSave}
            onListeningChange={(listening, processing) => {
              setIsMicListening(listening);
              setIsMicProcessing(processing);
            }}
          />
        )}

        {/* 5-Slot Bottom Navigation Bar with Center Glowing Blue Mic Orb matching Mockup */}
        <View style={styles.tabBar}>
          {(
            [
              { key: "Home" as const, icon: "🏠", label: t.tabs.home },
              { key: "Income" as const, icon: "₹", label: t.tabs.income },
            ]
          ).map((tab) => {
            const isActive = activeTab === tab.key;
            return (
              <Pressable
                key={tab.key}
                style={[styles.tabItem, isActive && styles.tabItemActive]}
                onPress={() => setActiveTab(tab.key)}
              >
                <Text style={[styles.tabIcon, isActive && styles.tabIconActive]}>
                  {tab.icon}
                </Text>
                <Text style={[styles.tabText, isActive && styles.tabTextActive]}>
                  {tab.label}
                </Text>
              </Pressable>
            );
          })}

          <View style={styles.centerMicSlot}>
            <Pressable
              style={[
                styles.centerMicOrb,
                isMicListening && styles.centerMicListening,
                isMicProcessing && styles.centerMicBusy,
              ]}
              onPress={() => {
                setVoiceOverlayOpen(true);
                setAutoListenTrigger((n) => n + 1);
              }}
            >
              <MicVectorIcon size={24} color="#FFFFFF" />
            </Pressable>
          </View>

          {(
            [
              { key: "Plan" as const, icon: "📅", label: t.tabs.plan },
              { key: "Profile" as const, icon: "👤", label: t.tabs.profile },
            ]
          ).map((tab) => {
            const isActive = activeTab === tab.key;
            return (
              <Pressable
                key={tab.key}
                style={[styles.tabItem, isActive && styles.tabItemActive]}
                onPress={() => setActiveTab(tab.key)}
              >
                <Text style={[styles.tabIcon, isActive && styles.tabIconActive]}>
                  {tab.icon}
                </Text>
                <Text style={[styles.tabText, isActive && styles.tabTextActive]}>
                  {tab.label}
                </Text>
              </Pressable>
            );
          })}
        </View>
          </>
        )}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  outerRoot: {
    flex: 1,
    backgroundColor: "#D8E8FA",
    alignItems: "center",
    paddingVertical: Platform.OS === "web" ? 12 : 0,
    paddingHorizontal: Platform.OS === "web" ? 12 : 0,
  },
  appShell: {
    flex: 1,
    width: "100%",
    maxWidth: 430,
    backgroundColor: colors.bg,
    borderRadius: Platform.OS === "web" ? 28 : 0,
    overflow: "hidden",
    borderWidth: Platform.OS === "web" ? 2 : 0,
    borderColor: colors.white,
    shadowColor: "#002970",
    shadowOffset: { width: 0, height: 18 },
    shadowOpacity: 0.16,
    shadowRadius: 30,
    elevation: 10,
  },
  header: {
    backgroundColor: colors.white,
    paddingHorizontal: 16,
    paddingVertical: 11,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  bellBtn: {
    width: 34,
    height: 34,
    borderRadius: 99,
    backgroundColor: "#EFF6FF",
    alignItems: "center",
    justifyContent: "center",
  },
  bellBadgeDot: {
    position: "absolute",
    top: 6,
    right: 7,
    width: 8,
    height: 8,
    borderRadius: 99,
    backgroundColor: colors.coral,
  },
  brandRow: { flexDirection: "row", alignItems: "center", gap: 6 },
  brandMark: { fontSize: 13, fontWeight: "900", color: colors.navy, letterSpacing: 0.2 },
  brandSubCyan: { fontSize: 11, fontWeight: "800", color: colors.paytmCyan },
  headerProtectActive: {
    borderColor: colors.scamRed,
    backgroundColor: colors.coralBg,
  },
  greeting: { fontSize: 18, fontWeight: "800", color: colors.navy, marginTop: 1 },
  switchChip: {
    backgroundColor: colors.surfaceMuted,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  switchChipText: {
    fontSize: 11,
    fontWeight: "700",
    color: colors.textSecondary,
    textTransform: "capitalize",
  },
  content: { flex: 1 },
  center: { flex: 1, justifyContent: "center", alignItems: "center", gap: 10 },
  loadingText: { fontSize: 13, color: colors.textSecondary, fontWeight: "600" },
  errorBox: {
    margin: 16,
    padding: 14,
    backgroundColor: colors.coralBg,
    borderRadius: radii.md,
    borderWidth: 1,
    borderColor: colors.coralBorder,
  },
  errorText: { color: colors.coral, fontSize: 13, fontWeight: "600" },
  retryBtn: {
    marginTop: 10,
    backgroundColor: colors.coral,
    borderRadius: radii.sm,
    paddingVertical: 8,
    paddingHorizontal: 12,
    alignSelf: "flex-start",
  },
  retryBtnText: { color: colors.white, fontSize: 12, fontWeight: "700" },
  tabBar: {
    flexDirection: "row",
    backgroundColor: colors.white,
    borderTopWidth: 1,
    borderTopColor: colors.border,
  },
  tabItem: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingVertical: 8,
    borderTopWidth: 2,
    borderTopColor: "transparent",
    gap: 2,
  },
  tabItemActive: {
    borderTopColor: colors.primary,
    backgroundColor: "#EFF6FF",
  },
  tabIcon: { fontSize: 15, color: colors.textMuted, fontWeight: "700" },
  tabIconActive: { color: colors.primary },
  tabText: { fontSize: 11, color: colors.textMuted, fontWeight: "600" },
  tabTextActive: { color: colors.primaryDark, fontWeight: "800" },
  centerMicSlot: {
    width: 72,
    alignItems: "center",
    justifyContent: "center",
    marginTop: -18,
  },
  centerMicOrb: {
    width: 56,
    height: 56,
    borderRadius: 99,
    backgroundColor: colors.primary,
    borderWidth: 3.5,
    borderColor: colors.white,
    alignItems: "center",
    justifyContent: "center",
    shadowColor: colors.paytmCyan,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.45,
    shadowRadius: 14,
    elevation: 8,
  },
  centerMicListening: {
    backgroundColor: colors.coral,
    borderColor: "#FCA5A5",
  },
  centerMicBusy: {
    backgroundColor: colors.navy,
  },
  centerMicIcon: { fontSize: 22, color: colors.white },
});
