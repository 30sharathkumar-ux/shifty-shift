export type SupportedLang = "en" | "kn" | "hi" | "ml";

export const LANGUAGE_OPTIONS: Array<{ code: SupportedLang; nativeLabel: string; shortCode: string }> = [
  { code: "en", nativeLabel: "English", shortCode: "EN" },
  { code: "kn", nativeLabel: "ಕನ್ನಡ", shortCode: "KN" },
  { code: "hi", nativeLabel: "हिन्दी", shortCode: "HI" },
  { code: "ml", nativeLabel: "മലയാളം", shortCode: "ML" },
];

const LANG_ORDER: SupportedLang[] = ["en", "kn", "hi", "ml"];

export function normalizeLang(lang?: string | null): SupportedLang {
  const c = (lang || "en").trim().toLowerCase();
  if (c === "kn" || c === "hi" || c === "ml") return c;
  return "en";
}

export function nextLanguage(current?: string | null): SupportedLang {
  const norm = normalizeLang(current);
  return LANG_ORDER[(LANG_ORDER.indexOf(norm) + 1) % LANG_ORDER.length];
}

export interface AppStrings {
  tabs: {
    home: string;
    income: string;
    plan: string;
    profile: string;
  };
  splash: {
    tagline: string;
    subtitle: string;
    f1Title: string;
    f1Sub: string;
    f2Title: string;
    f2Sub: string;
    f3Title: string;
    f3Sub: string;
    getStarted: string;
    speakCopilot: string;
    footer: string;
  };
  home: {
    welcomeTitle: string;
    loadingSub: string;
    snapshotSub: string;
    netEarnings: string;
    activeBadge: string;
    gross: string;
    workCosts: string;
    safeToSpend: string;
    financialHealth: string;
    healthy: string;
    good: string;
    alert: string;
    shockAlertTitle: string;
    paceRadarTitle: string;
    dropEarnings: string;
    paceSteady: string;
    simulateShock: string;
    viewDetails: string;
    quickActions: string;
    demoProfile: string;
    talk: string;
    plan: string;
    protect: string;
    more: string;
    less: string;
    dailyBriefing: string;
    alertsTag: string;
    dismissShock: string;
    bfsiTitle: string;
    bfsiPill: string;
    inDays: string;
    duePrefix: string;
  };
  income: {
    tabOverview: string;
    tabPlatforms: string;
    tabScan: string;
    tabCsv: string;
    totalEarnings: string;
    thisWeekSub: string;
    gross: string;
    deductions: string;
    workCosts: string;
    netTakeHome: string;
    bySource: string;
    recentShifts: string;
    recentExpenses: string;
    logShiftTitle: string;
    voiceOneTap: string;
    pickPlatform: string;
    quickAddSource: string;
    close: string;
    tapGrossHint: string;
    saveEarningBtn: string;
    logCostTitle: string;
    workCostBadge: string;
    homeCostBadge: string;
    workCost: string;
    householdCost: string;
    saveCostBtn: string;
    scanTitle: string;
    reviewRequired: string;
    scanHelper: string;
    expenseReceipt: string;
    earningsScreenshot: string;
    uploadImage: string;
    extractScore: string;
    confirmSaveExtracted: string;
    csvTitle: string;
    dedupEnabled: string;
    pickCsv: string;
    loadSample: string;
    previewCsv: string;
    commitCsv: string;
    exportBtn: string;
    noFee: string;
    feePrefix: string;
  };
  plan: {
    tabSafe: string;
    tabWhatIf: string;
    tabTwin: string;
    tabBills: string;
    availableToSpend: string;
    shortfallLabel: string;
    customize: string;
    hide: string;
    recalculate: string;
    yourExpenses: string;
    manageAll: string;
    due: string;
    tipText: string;
    adjustPlan: string;
    whatIfTitle: string;
    liveSimulator: string;
    whatIfHelper: string;
    drop35: string;
    daysOff2: string;
    repair2000: string;
    delay1500: string;
    runImpact: string;
    seeDetailedPlan: string;
    beforeBaseline: string;
    afterScenario: string;
    netChange: string;
    twinTitle: string;
    rangeForecast: string;
    twinHelper: string;
    simulateTwin: string;
    day30Expected: string;
    lowestPoint: string;
    milestones: string;
    billsAndGoals: string;
    addBill: string;
    emergencyGoals: string;
    addGoal: string;
    days: string;
    cash: string;
    earn: string;
    markPaid: string;
    paid: string;
  };
  askAi: {
    modeCopilot: string;
    modeScam: string;
    titleCopilot: string;
    speakLive: string;
    stopListening: string;
    listeningNow: string;
    confirmSave: string;
    scamTitle: string;
    suspiciousDetected: string;
    highRisk: string;
    lowRisk: string;
    whySuspicious: string;
    dontPay: string;
    learnMore: string;
    analyzeBtn: string;
    autoSpeak: string;
    replayVoice: string;
  };
  profile: {
    edit: string;
    financialHealth: string;
    outOf100: string;
    healthGood: string;
    healthFair: string;
    healthFocus: string;
    appLanguage: string;
    languageSub: string;
    myGoals: string;
    myGoalsSub: string;
    linkedAccounts: string;
    linkedAccountsSub: string;
    settingsPersonas: string;
    helpSupport: string;
    alertPreferences: string;
    customizable: string;
    workerSwitcher: string;
    createProfileBtn: string;
    dataConsent: string;
    grievanceCenter: string;
    fileDispute: string;
    resolve: string;
    active: string;
    granted: string;
    revoked: string;
    days: string;
    paytmPayouts: string;
    triggerPayout: string;
    auditLog: string;
  };
  voice: {
    runningTask: string;
    speakingToYou: string;
    hearingYou: string;
    imListening: string;
    tapOrb: string;
    hintTrySaying: string;
    stopAudio: string;
    replaySarvam: string;
    yesSave: string;
    cancel: string;
    awaitingConfirm: string;
    statusSending: string;
    statusResumes: string;
    statusAutoSend: string;
    statusSpeakNaturally: string;
    statusPaused: string;
    autoBadge: string;
    mutedBadge: string;
    switchedLangMsg: string;
    chipLogSwiggy: string;
    chipBfsi: string;
    chipBriefing: string;
    chipTwin: string;
    chipGrievance: string;
    chipRent: string;
    chipScam: string;
  };
  onboarding: {
    title: string;
    badge: string;
    subtitle: string;
    langHeading: string;
    nameHeading: string;
    workHeading: string;
    platformHeading: string;
    billHeading: string;
    reserveHeading: string;
    createBtn: string;
    cancelBtn: string;
  };
}

export const STRINGS: Record<SupportedLang, AppStrings> = {
  en: {
    tabs: { home: "Home", income: "Income", plan: "Plan", profile: "Profile" },
    splash: {
      tagline: "Plan Smart. Work Secure.",
      subtitle: "Your voice-first AI financial copilot for India’s gig & daily-wage workforce",
      f1Title: "100% Voice",
      f1Sub: "AI assistant",
      f2Title: "ScamShield",
      f2Sub: "Trust & Safety",
      f3Title: "30d Twin",
      f3Sub: "Cash Forecast",
      getStarted: "Get Started  →",
      speakCopilot: "Speak with Copilot (EN · ಕನ್ನಡ · हिन्दी · മലയാളം)",
      footer: "Zero manual typing · Say, scan & plan in your language",
    },
    home: {
      welcomeTitle: "Welcome to ShiftShield",
      loadingSub: "Loading your multi-source gig ledger and financial snapshot...",
      snapshotSub: "Here’s your financial snapshot",
      netEarnings: "Net Earnings (Recorded)",
      activeBadge: "▲ Active",
      gross: "Gross",
      workCosts: "Work Costs",
      safeToSpend: "Safe to Spend",
      financialHealth: "Financial Health",
      healthy: "Healthy",
      good: "Good",
      alert: "Alert",
      shockAlertTitle: "Income Shock Alert",
      paceRadarTitle: "Income Pace Radar",
      dropEarnings: "% drop in earnings",
      paceSteady: "Pace steady vs baseline",
      simulateShock: "Simulate 35% shock",
      viewDetails: "View details →",
      quickActions: "Quick Actions",
      demoProfile: "Demo Profile",
      talk: "Talk",
      plan: "Plan",
      protect: "Protect",
      more: "More",
      less: "Less",
      dailyBriefing: "Daily Proactive Briefing",
      alertsTag: "ALERTS",
      dismissShock: "Dismiss Current Shock Alert",
      bfsiTitle: "Gig Worker 4-Pillar BFSI Bundle",
      bfsiPill: "PAYMENTS · CREDIT · SHIELD · SAVINGS",
      inDays: "day(s)",
      duePrefix: "Due in",
    },
    income: {
      tabOverview: "Overview",
      tabPlatforms: "Platforms",
      tabScan: "📸 Scan",
      tabCsv: "CSV",
      totalEarnings: "Total Earnings",
      thisWeekSub: "This week (Net)",
      gross: "Gross",
      deductions: "Deductions",
      workCosts: "Work Costs",
      netTakeHome: "Take-Home",
      bySource: "By Platform",
      recentShifts: "Recent Shifts",
      recentExpenses: "Recent Expenses",
      logShiftTitle: "Log Shift Earning",
      voiceOneTap: "VOICE / 1-TAP",
      pickPlatform: "1. Pick your platform or client",
      quickAddSource: "+ Quick Add Source",
      close: "Close",
      tapGrossHint: "2. Tap gross payout & platform fee (or log via Voice Mic)",
      saveEarningBtn: "Save Shift Earning",
      logCostTitle: "Log Cost (Work vs Home)",
      workCostBadge: "WORK COST",
      homeCostBadge: "HOUSEHOLD",
      workCost: "Work Cost",
      householdCost: "Household / Personal",
      saveCostBtn: "Save Cost",
      scanTitle: "Scan Receipt or Earnings Screenshot",
      reviewRequired: "REVIEW REQUIRED",
      scanHelper: "Upload a receipt or screenshot image to extract entries with a confidence score.",
      expenseReceipt: "⛽ Expense Receipt",
      earningsScreenshot: "📱 Earnings Screenshot",
      uploadImage: "📷 Upload Image",
      extractScore: "Extract & Score",
      confirmSaveExtracted: "Confirm & Save Extracted Entry",
      csvTitle: "Import CSV Payout Statement",
      dedupEnabled: "DEDUP ENABLED",
      pickCsv: "📁 Pick .CSV File",
      loadSample: "Load Sample",
      previewCsv: "Preview CSV & Check Duplicates",
      commitCsv: "Commit Ready Rows to Ledger",
      exportBtn: "📤 Export Summary",
      noFee: "No Fee (₹0)",
      feePrefix: "Fee ₹",
    },
    plan: {
      tabSafe: "This Week",
      tabWhatIf: "What if...?",
      tabTwin: "30d Twin",
      tabBills: "Expenses",
      availableToSpend: "Available to Spend",
      shortfallLabel: "Estimated Shortfall",
      customize: "Customize ▼",
      hide: "Hide ▲",
      recalculate: "Recalculate Safe-to-Spend",
      yourExpenses: "Your Expenses",
      manageAll: "Manage all →",
      due: "Due",
      tipText: "Tip: Your savings reserve can help cover unexpected shifts!",
      adjustPlan: "Adjust Plan →",
      whatIfTitle: "What if...?",
      liveSimulator: "LIVE SIMULATOR",
      whatIfHelper: "Explore scenarios and see the impact immediately — or ask by voice.",
      drop35: "Income drops 35%",
      daysOff2: "2 Days Off",
      repair2000: "₹2,000 Repair",
      delay1500: "Payout Delayed (₹1,500)",
      runImpact: "Run Selected Impact →",
      seeDetailedPlan: "See Detailed Plan →",
      beforeBaseline: "BEFORE (BASELINE)",
      afterScenario: "AFTER (SCENARIO)",
      netChange: "Net change",
      twinTitle: "30-Day Personal Financial Digital Twin",
      rangeForecast: "RANGE FORECAST",
      twinHelper: "Models your daily cash position over 30 days using smoothed income ranges and bill due dates.",
      simulateTwin: "Simulate 30-Day Digital Twin",
      day30Expected: "DAY 30 EXPECTED",
      lowestPoint: "LOWEST POINT",
      milestones: "30-Day Cash-Flow Key Milestones",
      billsAndGoals: "Scheduled Bills & Reserve Goals",
      addBill: "+ Add Bill Preset",
      emergencyGoals: "Emergency Reserve Goals",
      addGoal: "+ Add Reserve Goal",
      days: "Days",
      cash: "Cash",
      earn: "Earn",
      markPaid: "Mark Paid",
      paid: "Paid",
    },
    askAi: {
      modeCopilot: "🎙️ Voice Copilot",
      modeScam: "🛡️ ScamShield",
      titleCopilot: "Hands-Free AI Copilot",
      speakLive: "🎙️ Speak Live",
      stopListening: "⏹ Stop",
      listeningNow: "Listening...",
      confirmSave: "✓ Confirm & Save",
      scamTitle: "ScamShield Message Scanner",
      suspiciousDetected: "Suspicious Message Detected",
      highRisk: "High Risk",
      lowRisk: "Check Complete",
      whySuspicious: "Why this is suspicious?",
      dontPay: "Don't Pay",
      learnMore: "Learn More",
      analyzeBtn: "Scan Sample Message",
      autoSpeak: "🔊 Auto Speak",
      replayVoice: "🔊 Replay Voice",
    },
    profile: {
      edit: "Edit",
      financialHealth: "Your Financial Health",
      outOf100: "/ 100",
      healthGood: "Good",
      healthFair: "Fair",
      healthFocus: "Needs Focus",
      appLanguage: "App & Voice Language",
      languageSub: "Switch entire app & Sarvam voice instantly",
      myGoals: "My Goals",
      myGoalsSub: "Emergency reserves & buffer",
      linkedAccounts: "Linked Accounts",
      linkedAccountsSub: "Paytm Sandbox · QuickBite · CityRide",
      settingsPersonas: "Settings & Personas",
      helpSupport: "Help & Support",
      alertPreferences: "Alert & Goal Preferences",
      customizable: "CUSTOMIZABLE",
      workerSwitcher: "Worker Profile Switcher",
      createProfileBtn: "＋ Create My Own Worker Profile",
      dataConsent: "Your Data Consent",
      grievanceCenter: "Grievance & Dispute Center",
      fileDispute: "File Payout Dispute",
      resolve: "Mark Resolved",
      active: "ACTIVE",
      granted: "GRANTED",
      revoked: "REVOKED",
      days: "Days",
      paytmPayouts: "Paytm Sandbox Payouts",
      triggerPayout: "Trigger Demo Payout",
      auditLog: "Recent Audit Log",
    },
    voice: {
      runningTask: "Got it — running your task...",
      speakingToYou: "Speaking to you...",
      hearingYou: "Hearing you...",
      imListening: "I'm listening...",
      tapOrb: "Tap mic orb anytime to talk",
      hintTrySaying: "Try saying: “Today I earned ₹900 from Swiggy” or “Open income log”",
      stopAudio: "🔇 Stop Audio",
      replaySarvam: "🔊 Replay Sarvam Voice",
      yesSave: "✓ Yes Save",
      cancel: "✕ Cancel",
      awaitingConfirm: "Say 'Yes confirm' or tap:",
      statusSending: "Sending to Sarvam + Gemini...",
      statusResumes: "Auto-listening resumes right after speaking",
      statusAutoSend: "Auto-sending as soon as you finish speaking",
      statusSpeakNaturally: "Just speak naturally — no button needed",
      statusPaused: "Hands-free paused · Tap the glowing mic orb above",
      autoBadge: "🔊 Auto",
      mutedBadge: "🔇 Muted",
      switchedLangMsg: "Switched app & voice language to English",
      chipLogSwiggy: "🎙️ Log ₹900 Swiggy",
      chipBfsi: "🧩 BFSI Bundle",
      chipBriefing: "☀️ Daily Briefing",
      chipTwin: "🔮 30d Digital Twin",
      chipGrievance: "🚨 File Grievance",
      chipRent: "🏠 Add ₹6000 Rent",
      chipScam: "🛡️ Scam Check",
    },
    onboarding: {
      title: "Create Your ShiftShield Profile",
      badge: "VOICE SETUP",
      subtitle: "Pick your language & work style — zero manual typing needed.",
      langHeading: "1. Preferred Language",
      nameHeading: "2. Your Name",
      workHeading: "3. What work do you do?",
      platformHeading: "4. Primary App / Source",
      billHeading: "5. Key Monthly Bill (Optional)",
      reserveHeading: "6. Emergency Reserve Target",
      createBtn: "Create Profile & Open App →",
      cancelBtn: "Back to Demo",
    },
  },
  kn: {
    tabs: { home: "ಮುಖಪುಟ", income: "ಆದಾಯ", plan: "ಯೋಜನೆ", profile: "ಪ್ರೊಫೈಲ್" },
    splash: {
      tagline: "ಬುದ್ಧಿವಂತ ಯೋಜನೆ. ಸುರಕ್ಷಿತ ದುಡಿಮೆ.",
      subtitle: "ಭಾರತದ ಗಿಗ್ ಮತ್ತು ದಿನಗೂಲಿ ಕಾರ್ಮಿಕರಿಗಾಗಿ ಧ್ವನಿ-ಮೊದಲ ಎಐ ಆರ್ಥಿಕ ಸಹಾಯಕ",
      f1Title: "100% ಧ್ವನಿ",
      f1Sub: "ಎಐ ಸಹಾಯಕ",
      f2Title: "ಸ್ಕ್ಯಾಮ್‌ಶೀಲ್ಡ್",
      f2Sub: "ನಂಬಿಕೆ ಮತ್ತು ರಕ್ಷಣೆ",
      f3Title: "30 ದಿನದ ಟ್ವಿನ್",
      f3Sub: "ನಗದು ಮುನ್ಸೂಚನೆ",
      getStarted: "ಪ್ರಾರಂಭಿಸಿ  →",
      speakCopilot: "ಸಹಾಯಕರೊಂದಿಗೆ ಮಾತನಾಡಿ (ಕನ್ನಡ · EN · हिन्दी)",
      footer: "ಟೈಪಿಂಗ್ ಇಲ್ಲದೆ · ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಮಾತನಾಡಿ, ಸ್ಕ್ಯಾನ್ ಮಾಡಿ ಮತ್ತು ಯೋಜಿಸಿ",
    },
    home: {
      welcomeTitle: "ಶಿಫ್ಟ್‌ಶೀಲ್ಡ್‌ಗೆ ಸುಸ್ವಾಗತ",
      loadingSub: "ನಿಮ್ಮ ಆದಾಯ ಮತ್ತು ಆರ್ಥಿಕ ವಿವರಗಳನ್ನು ಲೋಡ್ ಮಾಡಲಾಗುತ್ತಿದೆ...",
      snapshotSub: "ಇಂದು ನಿಮ್ಮ ಆರ್ಥಿಕ ಸಾರಾಂಶ ಹೀಗಿದೆ",
      netEarnings: "ನಿವ್ವಳ ಗಳಿಕೆ (ದಾಖಲಾದದ್ದು)",
      activeBadge: "▲ ಸಕ್ರಿಯ",
      gross: "ಒಟ್ಟು",
      workCosts: "ಕೆಲಸದ ಖರ್ಚು",
      safeToSpend: "ಸುರಕ್ಷಿತ ಖರ್ಚು",
      financialHealth: "ಆರ್ಥಿಕ ಆರೋಗ್ಯ",
      healthy: "ಉತ್ತಮ",
      good: "ಚೆನ್ನಾಗಿದೆ",
      alert: "ಎಚ್ಚರಿಕೆ",
      shockAlertTitle: "ಆದಾಯ ಕುಸಿತ ಎಚ್ಚರಿಕೆ",
      paceRadarTitle: "ಆದಾಯ ವೇಗ ರೇಡಾರ್",
      dropEarnings: "% ಗಳಿಕೆ ಇಳಿಕೆ",
      paceSteady: "ಸಾಮಾನ್ಯ ವೇಗದಲ್ಲಿ ಸ್ಥಿರವಾಗಿದೆ",
      simulateShock: "35% ಇಳಿಕೆ ಪರೀಕ್ಷಿಸಿ",
      viewDetails: "ವಿವರ ನೋಡಿ →",
      quickActions: "ತ್ವರಿತ ಕ್ರಿಯೆಗಳು",
      demoProfile: "ಡೆಮೊ ಖಾತೆ",
      talk: "ಮಾತನಾಡಿ",
      plan: "ಯೋಜನೆ",
      protect: "ರಕ್ಷಣೆ",
      more: "ಇನ್ನಷ್ಟು",
      less: "ಕಡಿಮೆ",
      dailyBriefing: "ದೈನಂದಿನ ಮುನ್ನೆಚ್ಚರಿಕೆ ವರದಿ",
      alertsTag: "ಸೂಚನೆಗಳು",
      dismissShock: "ಈ ಎಚ್ಚರಿಕೆ ಮುಚ್ಚಿ",
      bfsiTitle: "ಗಿಗ್ ಕಾರ್ಮಿಕರ 4-ಹಂತದ ಸುರಕ್ಷಾ ಪ್ಯಾಕೇಜ್",
      bfsiPill: "ಪಾವತಿ · ಸಾಲ · ರಕ್ಷಣೆ · ಉಳಿತಾಯ",
      inDays: "ದಿನಗಳಲ್ಲಿ",
      duePrefix: "ಬಾಕಿ ಅವಧಿ:",
    },
    income: {
      tabOverview: "ಸಾರಾಂಶ",
      tabPlatforms: "ವೇದಿಕೆಗಳು",
      tabScan: "📸 ಸ್ಕ್ಯಾನ್",
      tabCsv: "ಸಿಎಸ್‌ವಿ",
      totalEarnings: "ಒಟ್ಟು ಗಳಿಕೆ",
      thisWeekSub: "ಈ ವಾರ (ನಿವ್ವಳ)",
      gross: "ಒಟ್ಟು ಆದಾಯ",
      deductions: "ಕಡಿತಗಳು",
      workCosts: "ಕೆಲಸದ ಖರ್ಚು",
      netTakeHome: "ಕೈಸೇರುವ ಹಣ",
      bySource: "ವೇದಿಕೆಗಳ ಪ್ರಕಾರ",
      recentShifts: "ಇತ್ತೀಚಿನ ಶಿಫ್ಟ್‌ಗಳು",
      recentExpenses: "ಇತ್ತೀಚಿನ ಖರ್ಚುಗಳು",
      logShiftTitle: "ಶಿಫ್ಟ್ ಆದಾಯ ದಾಖಲಿಸಿ",
      voiceOneTap: "ಧ್ವನಿ / 1-ಟ್ಯಾಪ್",
      pickPlatform: "1. ನಿಮ್ಮ ಆ್ಯಪ್ ಅಥವಾ ವೇದಿಕೆ ಆಯ್ಕೆಮಾಡಿ",
      quickAddSource: "+ ಹೊಸ ವೇದಿಕೆ ಸೇರಿಸಿ",
      close: "ಮುಚ್ಚಿ",
      tapGrossHint: "2. ಒಟ್ಟು ಮೊತ್ತ ಮತ್ತು ಶುಲ್ಕ ಆಯ್ಕೆಮಾಡಿ (ಅಥವಾ ಧ್ವನಿಯಲ್ಲಿ ಹೇಳಿ)",
      saveEarningBtn: "ಶಿಫ್ಟ್ ಆದಾಯ ಸೇವ್ ಮಾಡಿ",
      logCostTitle: "ಖರ್ಚು ದಾಖಲಿಸಿ (ಕೆಲಸ / ಮನೆ)",
      workCostBadge: "ಕೆಲಸದ ಖರ್ಚು",
      homeCostBadge: "ಮನೆ ಖರ್ಚು",
      workCost: "ಕೆಲಸದ ಖರ್ಚು",
      householdCost: "ಮನೆ / ವೈಯಕ್ತಿಕ ಖರ್ಚು",
      saveCostBtn: "ಖರ್ಚು ಸೇವ್ ಮಾಡಿ",
      scanTitle: "ರಸೀದಿ ಅಥವಾ ಗಳಿಕೆ ಸ್ಕ್ರೀನ್‌ಶಾಟ್ ಸ್ಕ್ಯಾನ್ ಮಾಡಿ",
      reviewRequired: "ಪರಿಶೀಲನೆ ಅಗತ್ಯ",
      scanHelper: "ರಸೀದಿ ಅಥವಾ ಪಾವತಿ ಚಿತ್ರವನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡಿ ವಿವರಗಳನ್ನು ಪಡೆಯಿರಿ.",
      expenseReceipt: "⛽ ಖರ್ಚು ರಸೀದಿ",
      earningsScreenshot: "📱 ಗಳಿಕೆ ಸ್ಕ್ರೀನ್‌ಶಾಟ್",
      uploadImage: "📷 ಚಿತ್ರ ಅಪ್‌ಲೋಡ್",
      extractScore: "ವಿವರ ತೆಗೆಯಿರಿ",
      confirmSaveExtracted: "ಪರಿಶೀಲಿಸಿ ಮತ್ತು ಸೇವ್ ಮಾಡಿ",
      csvTitle: "ಸಿಎಸ್‌ವಿ ಪಾವತಿ ಪಟ್ಟಿ ಆಮದು",
      dedupEnabled: "ನಕಲು ತಡೆ ಸಕ್ರಿಯ",
      pickCsv: "📁 ಸಿಎಸ್‌ವಿ ಫೈಲ್ ಆಯ್ಕೆ",
      loadSample: "ಮಾದರಿ ಲೋಡ್ ಮಾಡಿ",
      previewCsv: "ಪೂರ್ವವೀಕ್ಷಣೆ ಮತ್ತು ಪರಿಶೀಲನೆ",
      commitCsv: "ಲೆಡ್ಜರ್‌ಗೆ ಸೇವ್ ಮಾಡಿ",
      exportBtn: "📤 ವರದಿ ಹಂಚಿಕೊಳ್ಳಿ",
      noFee: "ಶುಲ್ಕ ಇಲ್ಲ (₹0)",
      feePrefix: "ಶುಲ್ಕ ₹",
    },
    plan: {
      tabSafe: "ಈ ವಾರ",
      tabWhatIf: "ಹೀಗಾದರೆ...?",
      tabTwin: "30 ದಿನದ ಟ್ವಿನ್",
      tabBills: "ಖರ್ಚುಗಳು",
      availableToSpend: "ಖರ್ಚು ಮಾಡಬಹುದಾದ ಹಣ",
      shortfallLabel: "ಅಂದಾಜು ಕೊರತೆ",
      customize: "ಬದಲಾಯಿಸಿ ▼",
      hide: "ಮುಚ್ಚಿ ▲",
      recalculate: "ಮರುಲೆಕ್ಕಾಚಾರ ಮಾಡಿ",
      yourExpenses: "ನಿಮ್ಮ ಬಿಲ್‌ಗಳು",
      manageAll: "ಎಲ್ಲಾ ನೋಡಿ →",
      due: "ಕೊನೆಯ ದಿನಾಂಕ",
      tipText: "ಸಲಹೆ: ನಿಮ್ಮ ತುರ್ತು ಉಳಿತಾಯವು ಕಷ್ಟದ ದಿನಗಳಲ್ಲಿ ಸಹಾಯ ಮಾಡುತ್ತದೆ!",
      adjustPlan: "ಯೋಜನೆ ಸರಿಪಡಿಸಿ →",
      whatIfTitle: "ಮುಂದೇನಾಗಬಹುದು...?",
      liveSimulator: "ನೇರ ಪರೀಕ್ಷೆ",
      whatIfHelper: "ಪರಿಸ್ಥಿತಿಗಳನ್ನು ಪರೀಕ್ಷಿಸಿ ತಕ್ಷಣ ಪರಿಣಾಮ ನೋಡಿ — ಅಥವಾ ಧ್ವನಿಯಲ್ಲಿ ಕೇಳಿ.",
      drop35: "ಆದಾಯ 35% ಕಡಿಮೆಯಾದರೆ",
      daysOff2: "2 ದಿನ ರಜೆ ತೆಗೆದುಕೊಂಡರೆ",
      repair2000: "₹2,000 ವಾಹನ ದುರಸ್ತಿ",
      delay1500: "ಪಾವತಿ ವಿಳಂಬ (₹1,500)",
      runImpact: "ಪರಿಣಾಮ ಪರಿಶೀಲಿಸಿ →",
      seeDetailedPlan: "ವಿವರವಾದ ಯೋಜನೆ ನೋಡಿ →",
      beforeBaseline: "ಮೊದಲು (ಸಾಮಾನ್ಯ)",
      afterScenario: "ನಂತರ (ಪರಿಸ್ಥಿತಿ)",
      netChange: "ನಿವ್ವಳ ವ್ಯತ್ಯಾಸ",
      twinTitle: "30-ದಿನಗಳ ವೈಯಕ್ತಿಕ ಆರ್ಥಿಕ ಡಿಜಿಟಲ್ ಟ್ವಿನ್",
      rangeForecast: "ಅಂದಾಜು ವ್ಯಾಪ್ತಿ",
      twinHelper: "ಮುಂದಿನ 30 ದಿನಗಳ ದೈನಂದಿನ ನಗದು ಸ್ಥಿತಿ ಮತ್ತು ಬಿಲ್ ದಿನಾಂಕಗಳನ್ನು ತೋರಿಸುತ್ತದೆ.",
      simulateTwin: "30 ದಿನದ ಯೋಜನೆ ಲೆಕ್ಕಾಚಾರ ಮಾಡಿ",
      day30Expected: "30ನೇ ದಿನದ ನಿರೀಕ್ಷೆ",
      lowestPoint: "ಕನಿಷ್ಠ ಹಂತ",
      milestones: "30 ದಿನದ ಪ್ರಮುಖ ಹಂತಗಳು",
      billsAndGoals: "ನಿಗದಿತ ಬಿಲ್‌ಗಳು ಮತ್ತು ಗುರಿಗಳು",
      addBill: "+ ಹೊಸ ಬಿಲ್ ಸೇರಿಸಿ",
      emergencyGoals: "ತುರ್ತು ಉಳಿತಾಯ ಗುರಿಗಳು",
      addGoal: "+ ಉಳಿತಾಯ ಗುರಿ ಸೇರಿಸಿ",
      days: "ದಿನಗಳು",
      cash: "ನಗದು",
      earn: "ನಿರೀಕ್ಷಿತ ಆದಾಯ",
      markPaid: "ಪಾವತಿ ಆಯಿತು",
      paid: "ಪಾವತಿಸಲಾಗಿದೆ",
    },
    askAi: {
      modeCopilot: "🎙️ ಧ್ವನಿ ಸಹಾಯಕ",
      modeScam: "🛡️ ಸ್ಕ್ಯಾಮ್‌ಶೀಲ್ಡ್",
      titleCopilot: "ಹ್ಯಾಂಡ್ಸ್-ಫ್ರೀ ಎಐ ಸಹಾಯಕ",
      speakLive: "🎙️ ಮಾತನಾಡಿ",
      stopListening: "⏹ ನಿಲ್ಲಿಸಿ",
      listeningNow: "ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದೆ...",
      confirmSave: "✓ ಸೇವ್ ಮಾಡಿ",
      scamTitle: "ಮೋಸದ ಸಂದೇಶ ತಪಾಸಣೆ",
      suspiciousDetected: "ಅನುಮಾನಾಸ್ಪದ ಸಂದೇಶ ಪತ್ತೆಯಾಗಿದೆ",
      highRisk: "ಹೆಚ್ಚಿನ ಅಪಾಯ",
      lowRisk: "ಪರೀಕ್ಷೆ ಪೂರ್ಣ",
      whySuspicious: "ಇದು ಏಕೆ ಅನುಮಾನಾಸ್ಪದ?",
      dontPay: "ಹಣ ಕಟ್ಟಬೇಡಿ",
      learnMore: "ಹೆಚ್ಚು ತಿಳಿಯಿರಿ",
      analyzeBtn: "ಸಂದೇಶ ಪರೀಕ್ಷಿಸಿ",
      autoSpeak: "🔊 ಸ್ವಯಂ ಧ್ವನಿ",
      replayVoice: "🔊 ಮತ್ತೆ ಕೇಳಿ",
    },
    profile: {
      edit: "ತಿದ್ದುಪಡಿ",
      financialHealth: "ನಿಮ್ಮ ಆರ್ಥಿಕ ಆರೋಗ್ಯ",
      outOf100: "/ 100",
      healthGood: "ಉತ್ತಮ",
      healthFair: "ಸಾಧಾರಣ",
      healthFocus: "ಗಮನ ಅಗತ್ಯ",
      appLanguage: "ಆ್ಯಪ್ ಮತ್ತು ಧ್ವನಿ ಭಾಷೆ",
      languageSub: "ಇಡೀ ಆ್ಯಪ್ ಮತ್ತು ಸರ್ವಂ ಧ್ವನಿಯನ್ನು ತಕ್ಷಣ ಬದಲಾಯಿಸಿ",
      myGoals: "ನನ್ನ ಗುರಿಗಳು",
      myGoalsSub: "ತುರ್ತು ನಿಧಿ ಮತ್ತು ಉಳಿತಾಯ",
      linkedAccounts: "ಜೋಡಿಸಿದ ಖಾತೆಗಳು",
      linkedAccountsSub: "ಪೇಟಿಎಂ ಸ್ಯಾಂಡ್‌ಬಾಕ್ಸ್ · ಕ್ವಿಕ್‌ಬೈಟ್ · ಸಿಟಿರೈಡ್",
      settingsPersonas: "ಸೆಟ್ಟಿಂಗ್‌ಗಳು ಮತ್ತು ಖಾತೆಗಳು",
      helpSupport: "ಸಹಾಯ ಮತ್ತು ದೂರು ಕೇಂದ್ರ",
      alertPreferences: "ಎಚ್ಚರಿಕೆ ಮತ್ತು ಗುರಿ ಆಯ್ಕೆಗಳು",
      customizable: "ಬದಲಾಯಿಸಬಹುದು",
      workerSwitcher: "ಕಾರ್ಮಿಕರ ಪ್ರೊಫೈಲ್ ಬದಲಿಸಿ",
      createProfileBtn: "＋ ನನ್ನ ಸ್ವಂತ ಪ್ರೊಫೈಲ್ ರಚಿಸಿ",
      dataConsent: "ನಿಮ್ಮ ಡೇಟಾ ಅನುಮತಿಗಳು",
      grievanceCenter: "ದೂರು ಮತ್ತು ಪರಿಹಾರ ಕೇಂದ್ರ",
      fileDispute: "ಪಾವತಿ ದೂರು ದಾಖಲಿಸಿ",
      resolve: "ಪರಿಹರಿಸಲಾಗಿದೆ ಎಂದು ಗುರುತಿಸಿ",
      active: "ಸಕ್ರಿಯ",
      granted: "ಅನುಮತಿ ಇದೆ",
      revoked: "ರದ್ದಾಗಿದೆ",
      days: "ದಿನಗಳು",
      paytmPayouts: "ಪೇಟಿಎಂ ಡೆಮೊ ಪಾವತಿಗಳು",
      triggerPayout: "ಡೆಮೊ ಪಾವತಿ ಪಡೆಯಿರಿ",
      auditLog: "ಇತ್ತೀಚಿನ ದಾಖಲೆಗಳು",
    },
    voice: {
      runningTask: "ಆಯಿತು ಗೆಳೆಯ — ಕೆಲಸ ಮಾಡುತ್ತಿದ್ದೇನೆ...",
      speakingToYou: "ನಿಮ್ಮೊಂದಿಗೆ ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ...",
      hearingYou: "ನಿಮ್ಮ ಮಾತು ಕೇಳುತ್ತಿದೆ...",
      imListening: "ನಾನು ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ...",
      tapOrb: "ಮಾತನಾಡಲು ಮೈಕ್ ಮೇಲೆ ಟ್ಯಾಪ್ ಮಾಡಿ",
      hintTrySaying: "ಹೀಗೆ ಹೇಳಿ: “ಇಂದು ಸ್ವಿಗ್ಗಿಯಿಂದ ₹900 ಗಳಿಸಿದೆ” ಅಥವಾ “ಆದಾಯ ಲಾಗ್ ತೆರೆಯಿರಿ”",
      stopAudio: "🔇 ಧ್ವನಿ ನಿಲ್ಲಿಸಿ",
      replaySarvam: "🔊 ಮತ್ತೆ ಕೇಳಿ",
      yesSave: "✓ ಹೌದು ಸೇವ್ ಮಾಡಿ",
      cancel: "✕ ರದ್ದುಮಾಡಿ",
      awaitingConfirm: "‘ಹೌದು ಸೇವ್ ಮಾಡಿ’ ಎನ್ನಿ ಅಥವಾ ಒತ್ತಿ:",
      statusSending: "ಸರ್ವಂ + ಜೆಮಿನಿಗೆ ಕಳುಹಿಸಲಾಗುತ್ತಿದೆ...",
      statusResumes: "ಮಾತನಾಡಿದ ತಕ್ಷಣ ಮತ್ತೆ ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತದೆ",
      statusAutoSend: "ನೀವು ನಿಲ್ಲಿಸಿದ ತಕ್ಷಣ ಸ್ವಯಂ ಕಳುಹಿಸುತ್ತದೆ",
      statusSpeakNaturally: "ಸಹಜವಾಗಿ ಮಾತನಾಡಿ — ಬಟನ್ ಒತ್ತುವ ಅಗತ್ಯವಿಲ್ಲ",
      statusPaused: "ವಿರಾಮದಲ್ಲಿದೆ · ಮಾತನಾಡಲು ಮೇಲಿನ ಮೈಕ್ ಒತ್ತಿ",
      autoBadge: "🔊 ಸ್ವಯಂ",
      mutedBadge: "🔇 ಮೌನ",
      switchedLangMsg: "ಆ್ಯಪ್ ಮತ್ತು ಧ್ವನಿಯನ್ನು ಕನ್ನಡಕ್ಕೆ ಬದಲಾಯಿಸಲಾಗಿದೆ",
      chipLogSwiggy: "🎙️ ₹900 ಸ್ವಿಗ್ಗಿ ದಾಖಲಿಸಿ",
      chipBfsi: "🧩 ಸುರಕ್ಷಾ ಪ್ಯಾಕೇಜ್",
      chipBriefing: "☀️ ದಿನದ ವರದಿ",
      chipTwin: "🔮 30 ದಿನದ ಟ್ವಿನ್",
      chipGrievance: "🚨 ದೂರು ದಾಖಲಿಸಿ",
      chipRent: "🏠 ₹6000 ಬಾಡಿಗೆ ಸೇರಿಸಿ",
      chipScam: "🛡️ ಮೋಸ ಪರೀಕ್ಷೆ",
    },
    onboarding: {
      title: "ನಿಮ್ಮ ಶಿಫ್ಟ್‌ಶೀಲ್ಡ್ ಪ್ರೊಫೈಲ್ ರಚಿಸಿ",
      badge: "ಧ್ವನಿ ಸೆಟಪ್",
      subtitle: "ನಿಮ್ಮ ಭಾಷೆ ಮತ್ತು ಕೆಲಸ ಆಯ್ಕೆಮಾಡಿ — ಟೈಪಿಂಗ್ ಅಗತ್ಯವಿಲ್ಲ.",
      langHeading: "1. ಆದ್ಯತೆಯ ಭಾಷೆ",
      nameHeading: "2. ನಿಮ್ಮ ಹೆಸರು",
      workHeading: "3. ನೀವು ಯಾವ ಕೆಲಸ ಮಾಡುತ್ತೀರಿ?",
      platformHeading: "4. ಪ್ರಮುಖ ಆ್ಯಪ್ / ಮೂಲ",
      billHeading: "5. ಪ್ರಮುಖ ಮಾಸಿಕ ಬಿಲ್ (ಐಚ್ಛಿಕ)",
      reserveHeading: "6. ತುರ್ತು ಉಳಿತಾಯ ಗುರಿ",
      createBtn: "ಪ್ರೊಫೈಲ್ ರಚಿಸಿ →",
      cancelBtn: "ಹಿಂದಕ್ಕೆ",
    },
  },
  hi: {
    tabs: { home: "होम", income: "कमाई", plan: "योजना", profile: "प्रोफ़ाइल" },
    splash: {
      tagline: "समझदारी से योजना। सुरक्षित काम।",
      subtitle: "भारत के गिग और दिहाड़ी कामगारों के लिए वॉयस-फर्स्ट एआई वित्तीय साथी",
      f1Title: "100% आवाज़",
      f1Sub: "एआई सहायक",
      f2Title: "स्कैमशील्ड",
      f2Sub: "सुरक्षा और भरोसा",
      f3Title: "30 दिन ट्विन",
      f3Sub: "नकदी अनुमान",
      getStarted: "शुरू करें  →",
      speakCopilot: "साथी से बात करें (हिन्दी · EN · ಕನ್ನಡ)",
      footer: "बिना टाइप किए · अपनी भाषा में बोलें, स्कैन करें और योजना बनाएं",
    },
    home: {
      welcomeTitle: "शिफ्टशील्ड में स्वागत है",
      loadingSub: "आपकी कमाई और वित्तीय जानकारी लोड हो रही है...",
      snapshotSub: "आज का आपका वित्तीय सारांश",
      netEarnings: "असली कमाई (दर्ज)",
      activeBadge: "▲ सक्रिय",
      gross: "कुल कमाई",
      workCosts: "काम का खर्च",
      safeToSpend: "सुरक्षित खर्च",
      financialHealth: "वित्तीय सेहत",
      healthy: "बेहतरीन",
      good: "अच्छा",
      alert: "चेतावनी",
      shockAlertTitle: "कमाई में गिरावट चेतावनी",
      paceRadarTitle: "कमाई रफ्तार रडार",
      dropEarnings: "% कमाई में कमी",
      paceSteady: "सामान्य रफ्तार से स्थिर है",
      simulateShock: "35% गिरावट जांचें",
      viewDetails: "विवरण देखें →",
      quickActions: "त्वरित कार्य",
      demoProfile: "डेमो खाता",
      talk: "बात करें",
      plan: "योजना",
      protect: "सुरक्षा",
      more: "और देखें",
      less: "कम करें",
      dailyBriefing: "दैनिक स्मार्ट ब्रीफिंग",
      alertsTag: "सूचनाएं",
      dismissShock: "चेतावनी बंद करें",
      bfsiTitle: "गिग वर्कर 4-स्तरीय सुरक्षा बंडल",
      bfsiPill: "भुगतान · क्रेडिट · सुरक्षा · बचत",
      inDays: "दिन में",
      duePrefix: "बकाया:",
    },
    income: {
      tabOverview: "सारांश",
      tabPlatforms: "प्लेटफॉर्म",
      tabScan: "📸 स्कैन",
      tabCsv: "सीएसवी",
      totalEarnings: "कुल कमाई",
      thisWeekSub: "इस हफ्ते (शुद्ध)",
      gross: "कुल आय",
      deductions: "कटौती",
      workCosts: "काम का खर्च",
      netTakeHome: "जेब में बचे",
      bySource: "प्लेटफॉर्म के अनुसार",
      recentShifts: "हाल की शिफ्ट",
      recentExpenses: "हाल के खर्च",
      logShiftTitle: "शिफ्ट की कमाई लिखें",
      voiceOneTap: "आवाज़ / 1-टैप",
      pickPlatform: "1. अपना ऐप या प्लेटफॉर्म चुनें",
      quickAddSource: "+ नया जोड़ें",
      close: "बंद करें",
      tapGrossHint: "2. कुल कमाई और शुल्क चुनें (या माइक से बोलें)",
      saveEarningBtn: "कमाई सेव करें",
      logCostTitle: "खर्च लिखें (काम / घर)",
      workCostBadge: "काम का खर्च",
      homeCostBadge: "घर का खर्च",
      workCost: "काम का खर्च",
      householdCost: "घर / निजी खर्च",
      saveCostBtn: "खर्च सेव करें",
      scanTitle: "रसीद या कमाई स्क्रीनशॉट स्कैन करें",
      reviewRequired: "जांच ज़रूरी",
      scanHelper: "रसीद या पेमेंट फोटो अपलोड करें और विवरण निकालें।",
      expenseReceipt: "⛽ खर्च की रसीद",
      earningsScreenshot: "📱 कमाई स्क्रीनशॉट",
      uploadImage: "📷 फोटो अपलोड",
      extractScore: "विवरण निकालें",
      confirmSaveExtracted: "पक्का करें और सेव करें",
      csvTitle: "सीएसवी स्टेटमेंट अपलोड करें",
      dedupEnabled: "डुप्लीकेट रोक चालू",
      pickCsv: "📁 .CSV फाइल चुनें",
      loadSample: "सैंपल लोड करें",
      previewCsv: "प्रीव्यू और डुप्लीकेट जांच",
      commitCsv: "खाते में सेव करें",
      exportBtn: "📤 रिपोर्ट शेयर करें",
      noFee: "कोई शुल्क नहीं (₹0)",
      feePrefix: "शुल्क ₹",
    },
    plan: {
      tabSafe: "इस हफ्ते",
      tabWhatIf: "अगर ऐसा हो?",
      tabTwin: "30 दिन ट्विन",
      tabBills: "खर्च और बिल",
      availableToSpend: "खर्च के लिए उपलब्ध",
      shortfallLabel: "संभावित कमी",
      customize: "बदलें ▼",
      hide: "छुपाएं ▲",
      recalculate: "दोबारा गिनती करें",
      yourExpenses: "आपके बिल",
      manageAll: "सभी देखें →",
      due: "तिथि",
      tipText: "टिप: आपकी इमरजेंसी बचत मुश्किल समय में मदद कर सकती है!",
      adjustPlan: "योजना बदलें →",
      whatIfTitle: "अगर ऐसा हो तो...?",
      liveSimulator: "लाइव सिम्युलेटर",
      whatIfHelper: "अलग-अलग हालात जांचें और तुरंत असर देखें — या बोलकर पूछें।",
      drop35: "कमाई 35% कम हो जाए",
      daysOff2: "2 दिन की छुट्टी",
      repair2000: "₹2,000 वाहन मरम्मत",
      delay1500: "पेआउट देरी (₹1,500)",
      runImpact: "असर देखें →",
      seeDetailedPlan: "विस्तृत योजना देखें →",
      beforeBaseline: "पहले (सामान्य)",
      afterScenario: "बाद में (अनुमान)",
      netChange: "शुद्ध बदलाव",
      twinTitle: "30-दिन पर्सनल फाइनेंशियल डिजिटल ट्विन",
      rangeForecast: "अनुमान सीमा",
      twinHelper: "अगले 30 दिनों की रोज़ की नकदी और बिल की तारीखों का पूरा नक्शा दिखाता है।",
      simulateTwin: "30 दिन का ट्विन चलाएं",
      day30Expected: "दिन 30 अनुमान",
      lowestPoint: "सबसे कम बैलेंस",
      milestones: "30 दिन के मुख्य पड़ाव",
      billsAndGoals: "आने वाले बिल और बचत लक्ष्य",
      addBill: "+ बिल जोड़ें",
      emergencyGoals: "इमरजेंसी बचत लक्ष्य",
      addGoal: "+ बचत लक्ष्य जोड़ें",
      days: "दिन",
      cash: "नकदी",
      earn: "अनुमानित कमाई",
      markPaid: "भुगतान हो गया",
      paid: "भुगतान पूर्ण",
    },
    askAi: {
      modeCopilot: "🎙️ वॉयस साथी",
      modeScam: "🛡️ स्कैमशील्ड",
      titleCopilot: "हैंड्स-फ्री एआई साथी",
      speakLive: "🎙️ बोलें",
      stopListening: "⏹ रोकें",
      listeningNow: "सुन रहा हूँ...",
      confirmSave: "✓ पक्का करके सेव करें",
      scamTitle: "स्कैमशील्ड संदेश जांच",
      suspiciousDetected: "संदिग्ध संदेश मिला",
      highRisk: "उच्च जोखिम",
      lowRisk: "जांच पूरी",
      whySuspicious: "यह संदिग्ध क्यों है?",
      dontPay: "पैसे न भेजें",
      learnMore: "और जानें",
      analyzeBtn: "संदेश जांचें",
      autoSpeak: "🔊 ऑटो आवाज़",
      replayVoice: "🔊 फिर सुनें",
    },
    profile: {
      edit: "बदलें",
      financialHealth: "आपकी वित्तीय सेहत",
      outOf100: "/ 100",
      healthGood: "अच्छा",
      healthFair: "ठीक",
      healthFocus: "ध्यान दें",
      appLanguage: "ऐप और आवाज़ की भाषा",
      languageSub: "पूरा ऐप और सर्वम आवाज़ तुरंत बदलें",
      myGoals: "मेरे लक्ष्य",
      myGoalsSub: "इमरजेंसी बचत और लक्ष्य",
      linkedAccounts: "जुड़े हुए खाते",
      linkedAccountsSub: "पेटीएम सैंडबॉक्स · क्विकबाइट · सिटीराइड",
      settingsPersonas: "सेटिंग्स और खाते",
      helpSupport: "मदद और शिकायत केंद्र",
      alertPreferences: "चेतावनी और लक्ष्य सेटिंग",
      customizable: "बदलने योग्य",
      workerSwitcher: "वर्कर प्रोफ़ाइल बदलें",
      createProfileBtn: "＋ मेरी नई प्रोफ़ाइल बनाएं",
      dataConsent: "डेटा अनुमतियाँ",
      grievanceCenter: "शिकायत और विवाद केंद्र",
      fileDispute: "पेआउट शिकायत दर्ज करें",
      resolve: "सुलझा हुआ चिह्नित करें",
      active: "सक्रिय",
      granted: "मंजूर",
      revoked: "रद्द",
      days: "दिन",
      paytmPayouts: "पेटीएम डेमो पेआउट",
      triggerPayout: "डेमो पेआउट भेजें",
      auditLog: "हाल के ऑडिट लॉग",
    },
    voice: {
      runningTask: "ठीक है दोस्त — आपका काम कर रहा हूँ...",
      speakingToYou: "आपसे बात कर रहा हूँ...",
      hearingYou: "आपकी आवाज़ सुन रहा हूँ...",
      imListening: "मैं सुन रहा हूँ...",
      tapOrb: "बात करने के लिए माइक पर टैप करें",
      hintTrySaying: "बोल कर देखें: “आज स्विगी से ₹900 कमाए” या “कमाई लॉग खोलो”",
      stopAudio: "🔇 आवाज़ रोकें",
      replaySarvam: "🔊 फिर से सुनें",
      yesSave: "✓ हाँ सेव करें",
      cancel: "✕ रद्द करें",
      awaitingConfirm: "‘हाँ कन्फर्म करो’ बोलें या दबाएं:",
      statusSending: "सर्वम + जेमिनी को भेज रहा हूँ...",
      statusResumes: "बोलने के तुरंत बाद फिर सुनेगा",
      statusAutoSend: "रुकते ही अपने आप भेज देगा",
      statusSpeakNaturally: "आराम से बोलें — किसी बटन की ज़रूरत नहीं",
      statusPaused: "रुका हुआ है · ऊपर माइक पर टैप करें",
      autoBadge: "🔊 ऑटो",
      mutedBadge: "🔇 म्यूट",
      switchedLangMsg: "ऐप और आवाज़ अब हिन्दी में बदल दिए गए हैं",
      chipLogSwiggy: "🎙️ ₹900 स्विगी लिखें",
      chipBfsi: "🧩 सुरक्षा बंडल",
      chipBriefing: "☀️ आज की ब्रीफिंग",
      chipTwin: "🔮 30 दिन ट्विन",
      chipGrievance: "🚨 शिकायत दर्ज करें",
      chipRent: "🏠 ₹6000 किराया जोड़ें",
      chipScam: "🛡️ स्कैम जांच",
    },
    onboarding: {
      title: "अपनी शिफ्टशील्ड प्रोफ़ाइल बनाएं",
      badge: "वॉयस सेटअप",
      subtitle: "अपनी भाषा और काम चुनें — टाइपिंग की ज़रूरत नहीं।",
      langHeading: "1. पसंदीदा भाषा",
      nameHeading: "2. आपका नाम",
      workHeading: "3. आप कौन सा काम करते हैं?",
      platformHeading: "4. मुख्य ऐप / स्रोत",
      billHeading: "5. मुख्य मासिक बिल (वैकल्पिक)",
      reserveHeading: "6. इमरजेंसी बचत लक्ष्य",
      createBtn: "प्रोफ़ाइल बनाएं →",
      cancelBtn: "वापस जाएं",
    },
  },
  ml: {
    tabs: { home: "ഹോം", income: "വരുമാനം", plan: "പ്ലാൻ", profile: "പ്രൊഫൈൽ" },
    splash: {
      tagline: "ബുദ്ധിപരമായി പ്ലാൻ ചെയ്യൂ. സുരക്ഷിതമായി ജോലി ചെയ്യൂ.",
      subtitle: "ഇന്ത്യയിലെ ഗിഗ്, ദിവസവേതന തൊഴിലാളികൾക്കായുള്ള ശബ്ദാധിഷ്ഠിത എഐ സാമ്പത്തിക സഹായി",
      f1Title: "100% ശബ്ദം",
      f1Sub: "എഐ സഹായി",
      f2Title: "സ്കാംഷീൽഡ്",
      f2Sub: "വിശ്വാസവും സുരക്ഷയും",
      f3Title: "30 ദിന ട്വിൻ",
      f3Sub: "പണ പ്രവചനം",
      getStarted: "ആരംഭിക്കുക  →",
      speakCopilot: "സഹായിയോട് സംസാരിക്കൂ (മലയാളം · EN · हिन्दी)",
      footer: "ടൈപ്പിംഗ് ഇല്ലാതെ · നിങ്ങളുടെ ഭാഷയിൽ സംസാരിക്കൂ, സ്കാൻ ചെയ്യൂ, പ്ലാൻ ചെയ്യൂ",
    },
    home: {
      welcomeTitle: "ഷിഫ്റ്റ്ഷീൽഡിലേക്ക് സ്വാഗതം",
      loadingSub: "നിങ്ങളുടെ വരുമാനവും കണക്കുകളും ലോഡ് ചെയ്യുന്നു...",
      snapshotSub: "ഇന്നത്തെ നിങ്ങളുടെ സാമ്പത്തിക ചുരുക്കം",
      netEarnings: "അറ്റ വരുമാനം (രേഖപ്പെടുത്തിയത്)",
      activeBadge: "▲ സജീവം",
      gross: "ആകെ",
      workCosts: "ജോലി ചെലവ്",
      safeToSpend: "സുരക്ഷിത ചെലവ്",
      financialHealth: "സാമ്പത്തിക ആരോഗ്യം",
      healthy: "മികച്ചത്",
      good: "നല്ലത്",
      alert: "മുന്നറിയിപ്പ്",
      shockAlertTitle: "വരുമാന ഇടിവ് മുന്നറിയിപ്പ്",
      paceRadarTitle: "വരുമാന വേഗത റഡാർ",
      dropEarnings: "% വരുമാനത്തിൽ കുറവ്",
      paceSteady: "സാധാരണ നിലയിൽ സ്ഥിരമാണ്",
      simulateShock: "35% കുറവ് പരിശോധിക്കൂ",
      viewDetails: "വിശദാംശങ്ങൾ →",
      quickActions: "വേഗത്തിലുള്ള കാര്യങ്ങൾ",
      demoProfile: "ഡെമോ അക്കൗണ്ട്",
      talk: "സംസാരിക്കൂ",
      plan: "പ്ലാൻ",
      protect: "സുരക്ഷ",
      more: "കൂടുതൽ",
      less: "കുറവ്",
      dailyBriefing: "ദിവസേനയുള്ള സാമ്പത്തിക വിവരണം",
      alertsTag: "അറിയിപ്പുകൾ",
      dismissShock: "ഈ മുന്നറിയിപ്പ് മറയ്ക്കുക",
      bfsiTitle: "ഗിഗ് തൊഴിലാളി 4-തല സുരക്ഷാ പാക്കേജ്",
      bfsiPill: "പേയ്‌മെന്റ് · ക്രെഡിറ്റ് · സുരക്ഷ · സമ്പാദ്യം",
      inDays: "ദിവസത്തിനകം",
      duePrefix: "അവസാന തീയതി:",
    },
    income: {
      tabOverview: "ചുരുക്കം",
      tabPlatforms: "പ്ലാറ്റ്‌ഫോമുകൾ",
      tabScan: "📸 സ്കാൻ",
      tabCsv: "സിഎസ്‌വി",
      totalEarnings: "ആകെ വരുമാനം",
      thisWeekSub: "ഈ ആഴ്ച (അറ്റം)",
      gross: "ആകെ",
      deductions: "കിഴിവുകൾ",
      workCosts: "ജോലി ചെലവ്",
      netTakeHome: "കൈയിൽ ലഭിച്ചത്",
      bySource: "പ്ലാറ്റ്‌ഫോം തിരിച്ച്",
      recentShifts: "സമീപകാല ഷിഫ്റ്റുകൾ",
      recentExpenses: "സമീപകാല ചെലവുകൾ",
      logShiftTitle: "ഷിഫ്റ്റ് വരുമാനം ചേർക്കുക",
      voiceOneTap: "ശബ്ദം / 1-ടാപ്പ്",
      pickPlatform: "1. നിങ്ങളുടെ ആപ്പ് തിരഞ്ഞെടുക്കൂ",
      quickAddSource: "+ പുതിയത് ചേർക്കൂ",
      close: "അടയ്ക്കുക",
      tapGrossHint: "2. ആകെ തുകയും ഫീസും തിരഞ്ഞെടുക്കൂ (അല്ലെങ്കിൽ പറയൂ)",
      saveEarningBtn: "വരുമാനം സേവ് ചെയ്യൂ",
      logCostTitle: "ചെലവ് ചേർക്കൂ (ജോലി / വീട്)",
      workCostBadge: "ജോലി ചെലവ്",
      homeCostBadge: "വീട്ടു ചെലവ്",
      workCost: "ജോലി ചെലവ്",
      householdCost: "വീട് / വ്യക്തിഗത ചെലവ്",
      saveCostBtn: "ചെലവ് സേവ് ചെയ്യൂ",
      scanTitle: "രസീത് അല്ലെങ്കിൽ പേയ്‌മെന്റ് സ്ക്രീൻഷോട്ട് സ്കാൻ ചെയ്യൂ",
      reviewRequired: "പരിശോധന ആവശ്യമാണ്",
      scanHelper: "രസീതോ സ്ക്രീൻഷോട്ടോ അപ്‌ലോഡ് ചെയ്ത് വിവരങ്ങൾ എടുക്കൂ.",
      expenseReceipt: "⛽ ചെലവ് രസീത്",
      earningsScreenshot: "📱 വരുമാന സ്ക്രീൻഷോട്ട്",
      uploadImage: "📷 ചിത്രം അപ്‌ലോഡ്",
      extractScore: "വിവരങ്ങൾ എടുക്കൂ",
      confirmSaveExtracted: "ഉറപ്പാക്കി സേവ് ചെയ്യൂ",
      csvTitle: "സിഎസ്‌വി സ്റ്റേറ്റ്മെന്റ് ഇറക്കുമതി",
      dedupEnabled: "ഡ്യൂപ്ലിക്കേറ്റ് തടയൽ സജീവം",
      pickCsv: "📁 .CSV ഫയൽ തിരഞ്ഞെടുക്കൂ",
      loadSample: "സാമ്പിൾ ലോഡ് ചെയ്യൂ",
      previewCsv: "പ്രിവ്യൂ കാണൂ",
      commitCsv: "ലഡ്ജറിലേക്ക് സേവ് ചെയ്യൂ",
      exportBtn: "📤 റിപ്പോർട്ട് പങ്കിടൂ",
      noFee: "ഫീസ് ഇല്ല (₹0)",
      feePrefix: "ഫീസ് ₹",
    },
    plan: {
      tabSafe: "ഈ ആഴ്ച",
      tabWhatIf: "ഇങ്ങനെയായാൽ?",
      tabTwin: "30 ദിന ട്വിൻ",
      tabBills: "ചെലവുകൾ",
      availableToSpend: "ചെലവാക്കാൻ കഴിയുന്നത്",
      shortfallLabel: "പ്രതീക്ഷിക്കുന്ന കുറവ്",
      customize: "മാറ്റം വരുത്തൂ ▼",
      hide: "മറയ്ക്കൂ ▲",
      recalculate: "വീണ്ടും കണക്കാക്കൂ",
      yourExpenses: "നിങ്ങളുടെ ബില്ലുകൾ",
      manageAll: "എല്ലാം കാണൂ →",
      due: "അവസാന തീയതി",
      tipText: "ടിപ്പ്: നിങ്ങളുടെ കരുതൽ സമ്പാദ്യം അപ്രതീക്ഷിത ചെലവുകളിൽ സഹായിക്കും!",
      adjustPlan: "പ്ലാൻ മാറ്റൂ →",
      whatIfTitle: "ഇങ്ങനെ സംഭവിച്ചാൽ...?",
      liveSimulator: "തത്സമയ പരിശോധന",
      whatIfHelper: "സാഹചര്യങ്ങൾ പരീക്ഷിച്ച് ഫലം ഉടൻ കാണൂ — അല്ലെങ്കിൽ ശബ്ദത്തിൽ ചോദിക്കൂ.",
      drop35: "വരുമാനം 35% കുറഞ്ഞാൽ",
      daysOff2: "2 ദിവസം അവധി എടുത്താൽ",
      repair2000: "₹2,000 വാഹന അറ്റകുറ്റപ്പണി",
      delay1500: "പേഔട്ട് വൈകിയാൽ (₹1,500)",
      runImpact: "ഫലം കാണൂ →",
      seeDetailedPlan: "വിശദമായ പ്ലാൻ കാണൂ →",
      beforeBaseline: "മുമ്പ് (സാധാരണ)",
      afterScenario: "ശേഷം (സാഹചര്യം)",
      netChange: "ആകെ മാറ്റം",
      twinTitle: "30-ദിവസ പേഴ്സണൽ ഫിനാൻഷ്യൽ ഡിജിറ്റൽ ട്വിൻ",
      rangeForecast: "അനുമാന പരിധി",
      twinHelper: "അടുത്ത 30 ദിവസത്തെ പണനിലയും ബിൽ തീയതികളും കാണിക്കുന്നു.",
      simulateTwin: "30 ദിവസത്തെ പ്ലാൻ കണക്കാക്കൂ",
      day30Expected: "30-ാം ദിവസത്തെ പ്രതീക്ഷ",
      lowestPoint: "ഏറ്റവും കുറഞ്ഞ ബാലൻസ്",
      milestones: "30 ദിവസത്തെ പ്രധാന ഘട്ടങ്ങൾ",
      billsAndGoals: "ബില്ലുകളും കരുതൽ ലക്ഷ്യങ്ങളും",
      addBill: "+ പുതിയ ബിൽ ചേർക്കൂ",
      emergencyGoals: "അടിയന്തര സമ്പാദ്യ ലക്ഷ്യങ്ങൾ",
      addGoal: "+ സമ്പാദ്യ ലക്ഷ്യം ചേർക്കൂ",
      days: "ദിവസം",
      cash: "കൈയിലുള്ള പണം",
      earn: "പ്രതീക്ഷിത വരുമാനം",
      markPaid: "അടച്ചു",
      paid: "അടച്ചത്",
    },
    askAi: {
      modeCopilot: "🎙️ ശബ്ദ സഹായി",
      modeScam: "🛡️ സ്കാംഷീൽഡ്",
      titleCopilot: "ഹാൻഡ്സ്-ഫ്രീ എഐ സഹായി",
      speakLive: "🎙️ സംസാരിക്കൂ",
      stopListening: "⏹ നിർത്തൂ",
      listeningNow: "കേൾക്കുന്നുണ്ട്...",
      confirmSave: "✓ ഉറപ്പാക്കി സേവ് ചെയ്യൂ",
      scamTitle: "തട്ടിപ്പ് സന്ദേശ പരിശോധന",
      suspiciousDetected: "സംശയാസ്പദ സന്ദേശം കണ്ടെത്തി",
      highRisk: "ഉയർന്ന അപകടസാധ്യത",
      lowRisk: "പരിശോധന പൂർത്തിയായി",
      whySuspicious: "എന്തുകൊണ്ട് സംശയാസ്പദം?",
      dontPay: "പണം അയക്കരുത്",
      learnMore: "കൂടുതൽ അറിയൂ",
      analyzeBtn: "സന്ദേശം പരിശോധിക്കൂ",
      autoSpeak: "🔊 തനിയെ പറയൂ",
      replayVoice: "🔊 വീണ്ടും കേൾക്കൂ",
    },
    profile: {
      edit: "തിരുത്തുക",
      financialHealth: "നിങ്ങളുടെ സാമ്പത്തിക ആരോഗ്യം",
      outOf100: "/ 100",
      healthGood: "നല്ലത്",
      healthFair: "സാധാരണം",
      healthFocus: "ശ്രദ്ധ വേണം",
      appLanguage: "ആപ്പും ശബ്ദവും ഭാഷ",
      languageSub: "മുഴുവൻ ആപ്പും സർവ്വം ശബ്ദവും ഉടൻ മാറ്റൂ",
      myGoals: "എന്റെ ലക്ഷ്യങ്ങൾ",
      myGoalsSub: "അടിയന്തര കരുതൽ നിധിയും സമ്പാദ്യവും",
      linkedAccounts: "ബന്ധിപ്പിച്ച അക്കൗണ്ടുകൾ",
      linkedAccountsSub: "പേടിഎം സാൻഡ്‌ബോക്സ് · ക്വിക്ക്ബൈറ്റ് · സിറ്റിറൈഡ്",
      settingsPersonas: "സെറ്റിംഗ്സും അക്കൗണ്ടുകളും",
      helpSupport: "സഹായവും പരാതി കേന്ദ്രവും",
      alertPreferences: "മുന്നറിയിപ്പ്, ലക്ഷ്യ ക്രമീകരണങ്ങൾ",
      customizable: "മാറ്റാവുന്നത്",
      workerSwitcher: "പ്രൊഫൈൽ മാറ്റുക",
      createProfileBtn: "＋ സ്വന്തം പ്രൊഫൈൽ ഉണ്ടാക്കുക",
      dataConsent: "ഡാറ്റാ അനുമതികൾ",
      grievanceCenter: "പരാതി പരിഹാര കേന്ദ്രം",
      fileDispute: "പേഔട്ട് പരാതി നൽകുക",
      resolve: "പരിഹരിച്ചതായി രേഖപ്പെടുത്തൂ",
      active: "സജീവം",
      granted: "അനുവദിച്ചു",
      revoked: "പിൻവലിച്ചു",
      days: "ദിവസം",
      paytmPayouts: "പേടിഎം ഡെമോ പേഔട്ടുകൾ",
      triggerPayout: "ഡെമോ പേഔട്ട് അയക്കൂ",
      auditLog: "സമീപകാല ഓഡിറ്റ് ലോഗ്",
    },
    voice: {
      runningTask: "ശരി സുഹൃത്തേ — കാര്യം ചെയ്യുന്നുണ്ട്...",
      speakingToYou: "നിങ്ങളോട് സംസാരിക്കുന്നു...",
      hearingYou: "നിങ്ങളുടെ ശബ്ദം കേൾക്കുന്നുണ്ട്...",
      imListening: "ഞാൻ കേൾക്കുന്നുണ്ട്...",
      tapOrb: "സംസാരിക്കാൻ മൈക്കിൽ തൊടൂ",
      hintTrySaying: "ഇങ്ങനെ പറയൂ: “ഇന്ന് സ്വിഗ്ഗിയിൽ നിന്ന് ₹900 കിട്ടി” അല്ലെങ്കിൽ “വരുമാന ലോഗ് തുറക്കൂ”",
      stopAudio: "🔇 ശബ്ദം നിർത്തൂ",
      replaySarvam: "🔊 വീണ്ടും കേൾക്കൂ",
      yesSave: "✓ അതെ സേവ് ചെയ്യൂ",
      cancel: "✕ റദ്ദാക്കൂ",
      awaitingConfirm: "‘അതെ സേവ് ചെയ്യൂ’ എന്ന് പറയൂ അല്ലെങ്കിൽ അമർത്തൂ:",
      statusSending: "സർവ്വം + ജെമിനിയിലേക്ക് അയക്കുന്നു...",
      statusResumes: "സംസാരിച്ചയുടൻ വീണ്ടും കേൾക്കാൻ തുടങ്ങും",
      statusAutoSend: "പറഞ്ഞു തീർന്നയുടൻ തനിയെ അയക്കും",
      statusSpeakNaturally: "സാധാരണ പോലെ സംസാരിക്കൂ — ബട്ടൺ അമർത്തേണ്ടതില്ല",
      statusPaused: "താൽക്കാലികമായി നിർത്തി · മുകളിലെ മൈക്കിൽ തൊടൂ",
      autoBadge: "🔊 ഓട്ടോ",
      mutedBadge: "🔇 നിശ്ശബ്ദം",
      switchedLangMsg: "ആപ്പും ശബ്ദവും മലയാളത്തിലേക്ക് മാറ്റിയിട്ടുണ്ട്",
      chipLogSwiggy: "🎙️ ₹900 സ്വിഗ്ഗി ചേർക്കൂ",
      chipBfsi: "🧩 സുരക്ഷാ പാക്കേജ്",
      chipBriefing: "☀️ ഇന്നത്തെ വിവരം",
      chipTwin: "🔮 30 ദിന ട്വിൻ",
      chipGrievance: "🚨 പരാതി നൽകൂ",
      chipRent: "🏠 ₹6000 വാടക ചേർക്കൂ",
      chipScam: "🛡️ തട്ടിപ്പ് പരിശോധന",
    },
    onboarding: {
      title: "നിങ്ങളുടെ ഷിഫ്റ്റ്ഷീൽഡ് പ്രൊഫൈൽ ഉണ്ടാക്കൂ",
      badge: "വോയ്സ് സെറ്റപ്പ്",
      subtitle: "നിങ്ങളുടെ ഭാഷയും ജോലിയും തിരഞ്ഞെടുക്കൂ — ടൈപ്പിംഗ് ആവശ്യമില്ല.",
      langHeading: "1. ഇഷ്ടമുള്ള ഭാഷ",
      nameHeading: "2. നിങ്ങളുടെ പേര്",
      workHeading: "3. നിങ്ങൾ എന്ത് ജോലിയാണ് ചെയ്യുന്നത്?",
      platformHeading: "4. പ്രധാന ആപ്പ് / വരുമാന മാർഗം",
      billHeading: "5. പ്രധാന മാസ ബിൽ (ഐച്ഛികം)",
      reserveHeading: "6. കരുതൽ നിധി ലക്ഷ്യം",
      createBtn: "പ്രൊഫൈൽ തുടങ്ങൂ →",
      cancelBtn: "തിരികെ",
    },
  },
};

export function getStrings(lang?: string | null): AppStrings {
  return STRINGS[normalizeLang(lang)];
}

export function localizeDynamicText(text: string | null | undefined, lang?: string | null): string {
  const raw = (text || "").trim();
  const norm = normalizeLang(lang);
  if (!raw || norm === "en") return raw;

  if (norm === "kn") {
    return raw
      .replace(/7-day net earnings:/gi, "7 ದಿನಗಳ ನಿವ್ವಳ ಗಳಿಕೆ:")
      .replace(/Upcoming essential bills:/gi, "ಮುಂದಿನ ಅಗತ್ಯ ಬಿಲ್‌ಗಳು:")
      .replace(/Next essential bill:/gi, "ಮುಂದಿನ ಅಗತ್ಯ ಬಿಲ್:")
      .replace(/Electricity Bill/gi, "ವಿದ್ಯುತ್ ಬಿಲ್")
      .replace(/Room Rent/gi, "ಮನೆ ಬಾಡಿಗೆ")
      .replace(/Bike EMI/gi, "ಬೈಕ್ ಇಎಂಐ")
      .replace(/Rent/gi, "ಬಾಡಿಗೆ")
      .replace(/\bin (\d+)\s+day\(s\)/gi, "$1 ದಿನಗಳಲ್ಲಿ")
      .replace(/Your recent 7-day net earnings \(([^)]+)\) exceed upcoming essential bills \(([^)]+)\)\./gi, "ನಿಮ್ಮ ಕಳೆದ 7 ದಿನದ ನಿವ್ವಳ ಗಳಿಕೆ ($1) ಮುಂದಿನ ಬಿಲ್‌ಗಳಿಗಿಂತ ($2) ಹೆಚ್ಚಿದೆ.")
      .replace(/Payments/gi, "ಪಾವತಿಗಳು")
      .replace(/Credit Readiness/gi, "ಸಾಲದ ಅರ್ಹತೆ")
      .replace(/Shock Protection/gi, "ಆಘಾತ ರಕ್ಷಣೆ")
      .replace(/Savings/gi, "ಉಳಿತಾಯ")
      .replace(/ACTIVE/gi, "ಸಕ್ರಿಯ")
      .replace(/STRONG/gi, "ಬಲವಾಗಿದೆ")
      .replace(/ON TRACK/gi, "ಸರಿಯಾಗಿದೆ")
      .replace(/GOOD/gi, "ಉತ್ತಮ");
  }

  if (norm === "hi") {
    return raw
      .replace(/7-day net earnings:/gi, "7 दिनों की शुद्ध कमाई:")
      .replace(/Upcoming essential bills:/gi, "आने वाले ज़रूरी बिल:")
      .replace(/Next essential bill:/gi, "अगला ज़रूरी बिल:")
      .replace(/Electricity Bill/gi, "बिजली का बिल")
      .replace(/Room Rent/gi, "कमरे का किराया")
      .replace(/Bike EMI/gi, "बाइक ईएमआई")
      .replace(/Rent/gi, "किराया")
      .replace(/\bin (\d+)\s+day\(s\)/gi, "$1 दिन में")
      .replace(/Your recent 7-day net earnings \(([^)]+)\) exceed upcoming essential bills \(([^)]+)\)\./gi, "आपकी पिछले 7 दिनों की शुद्ध कमाई ($1) आने वाले ज़रूरी बिलों ($2) से अधिक है।")
      .replace(/Payments/gi, "भुगतान")
      .replace(/Credit Readiness/gi, "क्रेडिट तैयारी")
      .replace(/Shock Protection/gi, "झटका सुरक्षा")
      .replace(/Savings/gi, "बचत")
      .replace(/ACTIVE/gi, "सक्रिय")
      .replace(/STRONG/gi, "मज़बूत")
      .replace(/ON TRACK/gi, "सही राह पर")
      .replace(/GOOD/gi, "अच्छा");
  }

  // ml
  return raw
    .replace(/7-day net earnings:/gi, "7 ദിവസത്തെ അറ്റ വരുമാനം:")
    .replace(/Upcoming essential bills:/gi, "വരാനുള്ള പ്രധാന ബില്ലുകൾ:")
    .replace(/Next essential bill:/gi, "അടുത്ത പ്രധാന ബിൽ:")
    .replace(/Electricity Bill/gi, "വൈദ്യുതി ബിൽ")
    .replace(/Room Rent/gi, "മുറി വാടക")
    .replace(/Bike EMI/gi, "ബൈക്ക് ഇഎംഐ")
    .replace(/Rent/gi, "വാടക")
    .replace(/\bin (\d+)\s+day\(s\)/gi, "$1 ദിവസത്തിനകം")
    .replace(/Your recent 7-day net earnings \(([^)]+)\) exceed upcoming essential bills \(([^)]+)\)\./gi, "കഴിഞ്ഞ 7 ദിവസത്തെ നിങ്ങളുടെ അറ്റ വരുമാനം ($1) വരാനുള്ള ബില്ലുകളേക്കാൾ ($2) കൂടുതലാണ്.")
    .replace(/Payments/gi, "പേയ്‌മെന്റുകൾ")
    .replace(/Credit Readiness/gi, "വായ്പാ യോഗ്യത")
    .replace(/Shock Protection/gi, "ആഘാത സുരക്ഷ")
    .replace(/Savings/gi, "സമ്പാദ്യം")
    .replace(/ACTIVE/gi, "സജീവം")
    .replace(/STRONG/gi, "ശക്തം")
    .replace(/ON TRACK/gi, "ശരിയായ പാതയിൽ")
    .replace(/GOOD/gi, "നല്ലത്");
}
