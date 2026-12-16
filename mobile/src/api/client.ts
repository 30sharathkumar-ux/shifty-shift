import type { Workspace, Resolution, Change } from "../ingestion/reconciliation";
import { NativeModules } from "react-native";

import {
  ActivityEntry,
  WorkEntry,
  WorkSession,
  WorkSessionInput,
  ProfitabilityReport,
  OpportunityFeed,
  OpportunityView,
  ActivityFilter,
  ActivityPeriod,
  RecordedActivity,
  AuditEvent,
  BankAccess,
  BankChannel,
  BankPeriod,
  CandidateReview, CorrectionLabel,
  CanonicalTransaction,
  SettlementRecord,
  SettlementOption,
  SettlementStatement,
  SettlementDraft,
  SettlementUpdate,
  LedgerDetail,
  ConnectionCreate,
  ConnectionHealth,
  IngestionJob,
  InboxSelection,
  DataConnection,
  EvidenceImport,
  FinancialEvidence,
  LedgerPage,
  TransactionCandidate,
  TransactionQuery,
  ConsentRecord,
  CopilotConfirmEntriesResponse,
  CopilotQueryResponse,
  CoverageInventoryOut,
  CreditReadinessOut,
  CsvImportCommitResponse,
  CsvImportPreviewResponse,
  DailyBriefingResponse,
  DemoProfileSummary,
  DigitalTwinResponse,
  DocumentExtractionRequest,
  DocumentExtractionResponse,
  DocumentFile,
  Earning,
  Expense,
  ExpenseType,
  FinancialTrendsResponse,
  ForecastOverviewResponse,
  ForecastResponse,
  GigWorkerBFSIBundle,
  PassportExportOut,
  PassportPreviewOut,
  PassportRecordSummary,
  GrievanceCaseOut,
  GrievanceTicket,
  IncomeShockAnalysis,
  IncomeSource,
  InsuranceClaimOut,
  InsurancePolicyOut,
  NetEarningsSummary,
  Obligation,
  PartnerApplicationOut,
  PayoutStatusResponse,
  ProposedEarningEntry,
  ProposedExpenseEntry,
  SafeToSpendResponse,
  SamplePartnerIncentive,
  SavingsGoal,
  SavingsRunwayOut,
  ScamShieldAnalyzeResponse,
  ScenarioComparison,
  SummaryExportResponse,
  StatementPreview,
  TrustDashboardOut,
  VoiceUtteranceResponse,
  WorkCategory,
  Worker,
  WorkerOnboardingResponse,
} from "../types/api";

function resolveApiBaseUrl(): string {
  if (process.env.EXPO_PUBLIC_API_BASE_URL) {
    return process.env.EXPO_PUBLIC_API_BASE_URL;
  }
  const scriptUrl: string | undefined = NativeModules?.SourceCode?.scriptURL;
  if (scriptUrl) {
    const match = scriptUrl.match(/^https?:\/\/([^/:]+)/);
    if (match && match[1]) {
      return `http://${match[1]}:8002/api/v1`;
    }
  }
  return "http://localhost:8002/api/v1";
}

export const API_BASE_URL = resolveApiBaseUrl();

async function statementRequest<T>(
  token: string, action: "preview" | "queue", file: DocumentFile,
  selection?: { id: string; key: string; fingerprint: string },
): Promise<T> {
  const form = new FormData();
  if (file.webFile) {
    form.append("file", file.webFile.slice(0, file.webFile.size, file.mimeType), file.fileName);
  } else {
    form.append("file", { uri: file.fileUri, name: file.fileName, type: file.mimeType } as unknown as Blob);
  }
  const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
  if (selection) {
    headers["Idempotency-Key"] = selection.key;
    form.append("connection_id", selection.id);
    form.append("fingerprint", selection.fingerprint);
  }
  const response = await fetch(`${API_BASE_URL}/bank/statements/${action}`, { method: "POST", headers, body: form });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : "Statement request failed";
    throw new Error(`${response.status} ${detail}`);
  }
  return response.json() as Promise<T>;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 8000);

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
    });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new Error(`Request timed out connecting to ${API_BASE_URL}`);
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`API ${response.status}: ${detail}`);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

function ledgerQuery(filters: Record<string, string | number | undefined>): string {
  const values = Object.entries(filters)
    .filter(([, value]) => value !== undefined)
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`);
  return values.length ? "?" + values.join("&") : "";
}

function operationHeaders(key?: string): Record<string, string> {
  return key === undefined ? {} : { "Idempotency-Key": key };
}

export const shiftShieldApi = {
  reconciliation(token: string, offset = 0, candidateId?: string, correction?: CorrectionLabel): Promise<Workspace> {
    const query = new URLSearchParams({ offset: String(offset) });
    if (candidateId) query.set("candidate_id", candidateId);
    if (correction) query.set("correction", correction);
    return request("/reconciliation/conflicts?" + query.toString(), {}, token);
  },

  resolveMatch(token: string, payload: Resolution, key: string): Promise<Change> {
    return request("/reconciliation/resolve", {
      method: "POST", headers: operationHeaders(key), body: JSON.stringify(payload),
    }, token);
  },

  exchangeProviderSession(token: string): Promise<WorkerOnboardingResponse> {
    return request("/auth/session", { method: "POST" }, token);
  },

  gmailAvailability(token: string): Promise<{ enabled: boolean }> {
    return request("/connections/gmail/availability", {}, token);
  },

  authorizeGmail(token: string): Promise<{ authorization_url: string }> {
    return request("/connections/gmail/authorize", { method: "POST", credentials: "include" }, token);
  },

  connectionHealth(token: string, id: string): Promise<ConnectionHealth> {
    return request(`/connections/${encodeURIComponent(id)}/health`, {}, token);
  },

  syncConnection(token: string, id: string, key: string,
                 scenario: "normal" | "transient" | "permanent"): Promise<IngestionJob> {
    return request(`/connections/${encodeURIComponent(id)}/sync`, {
      method: "POST", headers: operationHeaders(key), body: JSON.stringify({ scenario }),
    }, token);
  },

  submitSelection(token: string, id: string, key: string, selection: InboxSelection): Promise<IngestionJob> {
    const { kind, ...fields } = selection;
    const csv = kind === "csv";
    return request(csv ? "/earnings/import/commit" : "/inbox/jobs", {
      method: "POST", headers: operationHeaders(key),
      body: JSON.stringify({ connection_id: id, ...fields, ...(csv ? { confirmed: true } : { kind }) }),
    }, token);
  },

  listJobs(token: string, connectionId: string): Promise<IngestionJob[]> {
    return request("/inbox/jobs?connection_id=" + encodeURIComponent(connectionId), {}, token);
  },

  bankAccess(token: string, channel: BankChannel): Promise<BankAccess | null> {
    return request(`/bank/connections/${channel}`, {}, token);
  },

  beginBankConsent(token: string, channel: BankChannel, period: BankPeriod): Promise<BankAccess> {
    return request(`/bank/connections/${channel}`, { method: "POST", body: JSON.stringify(period) }, token);
  },

  approveMockConsent(token: string, id: string): Promise<BankAccess> {
    return request(`/bank/mock-consents/${encodeURIComponent(id)}/approve`, { method: "POST" }, token);
  },

  previewStatement(token: string, file: DocumentFile): Promise<StatementPreview> {
    return statementRequest(token, "preview", file);
  },

  queueStatement(token: string, id: string, key: string, file: DocumentFile, fingerprint: string): Promise<IngestionJob> {
    return statementRequest(token, "queue", file, { id, key, fingerprint });
  },

  listConnections(token: string, page: LedgerPage = {}): Promise<DataConnection[]> {
    return request("/connections" + ledgerQuery({ ...page }), {}, token);
  },

  createConnection(token: string, payload: ConnectionCreate): Promise<DataConnection> {
    return request("/connections", { method: "POST", body: JSON.stringify(payload) }, token);
  },

  revokeConnection(token: string, id: string): Promise<DataConnection> {
    return request(`/connections/${encodeURIComponent(id)}/revoke`, { method: "POST" }, token);
  },

  importEvidence(token: string, payload: EvidenceImport, key: string): Promise<TransactionCandidate> {
    return request("/inbox/imports", {
      method: "POST", headers: operationHeaders(key), body: JSON.stringify(payload),
    }, token);
  },

  listCandidates(
    token: string,
    filters: LedgerPage & { review_state?: TransactionCandidate["review_state"]; connection_id?: string } = {}
  ): Promise<TransactionCandidate[]> {
    return request("/inbox/candidates" + ledgerQuery({ ...filters }), {}, token);
  },

  suggestClassification(token: string, id: string): Promise<{ classification: CorrectionLabel; cue: string } | null> {
    return request(`/inbox/candidates/${encodeURIComponent(id)}/suggest`, {
      method: "POST", body: JSON.stringify({ allow_external_processing: true }),
    }, token);
  },

  reviewCandidate(token: string, id: string, payload: CandidateReview): Promise<TransactionCandidate> {
    return request(`/inbox/candidates/${encodeURIComponent(id)}/review`, {
      method: "POST", body: JSON.stringify(payload),
    }, token);
  },

  workSessions(token: string, page: LedgerPage): Promise<WorkSession[]> {
    return request("/work-sessions" + ledgerQuery({ ...page }), {}, token);
  },

  workSessionOptions(token: string, sourceId: string, workDate: string, page: LedgerPage,
                     sessionId?: string): Promise<WorkEntry[]> {
    return request("/work-sessions/options" + ledgerQuery({
      source_id: sourceId, work_date: workDate, session_id: sessionId, ...page,
    }), {}, token);
  },

  saveWorkSession(token: string, body: WorkSessionInput, key: string, editing?: WorkSession): Promise<WorkSession> {
    const path = editing ? "/work-sessions/" + encodeURIComponent(editing.id) + "/correct" : "/work-sessions";
    return request(path, { method: "POST", headers: operationHeaders(key),
      body: JSON.stringify(editing ? { ...body, version: editing.version } : body) }, token);
  },

  voidWorkSession(token: string, session: WorkSession, key: string): Promise<WorkSession> {
    return request("/work-sessions/" + encodeURIComponent(session.id) + "/void", {
      method: "POST", headers: operationHeaders(key), body: JSON.stringify({ confirmed: true, version: session.version }),
    }, token);
  },

  opportunities(token: string, view: OpportunityView): Promise<OpportunityFeed> {
    return request("/opportunities" + ledgerQuery({ view }), {}, token);
  },

  profitability(token: string, period: ActivityPeriod, pair?: [string, string]): Promise<ProfitabilityReport> {
    return request("/profitability" + ledgerQuery({
      ...period, source_id: pair?.[0], compare_source_id: pair?.[1],
    }), {}, token);
  },

  settlements(token: string, page: LedgerPage): Promise<SettlementRecord[]> {
    return request("/settlements" + ledgerQuery({ ...page }), {}, token);
  },

  settlementOptions(token: string, page: LedgerPage): Promise<SettlementOption[]> {
    return request("/settlements/options" + ledgerQuery({ ...page }), {}, token);
  },

  settlement(token: string, id: string): Promise<SettlementRecord> {
    return request("/settlements/" + encodeURIComponent(id), {}, token);
  },

  settlementStatements(token: string, id: string, page: LedgerPage): Promise<SettlementStatement[]> {
    return request("/settlements/" + encodeURIComponent(id) + "/statement-options" + ledgerQuery({ ...page }), {}, token);
  },

  trackSettlement(token: string, body: { earning_id: string; expected_amount: string; due_date: string },
                  key: string): Promise<SettlementRecord> {
    return request("/settlements", { method: "POST", headers: operationHeaders(key), body: JSON.stringify(body) }, token);
  },

  updateSettlement(token: string, id: string, body: SettlementUpdate, key: string): Promise<SettlementRecord> {
    return request("/settlements/" + encodeURIComponent(id) + "/update",
      { method: "POST", headers: operationHeaders(key), body: JSON.stringify(body) }, token);
  },

  previewSettlementDraft(token: string, id: string): Promise<SettlementDraft> {
    return request("/settlements/" + encodeURIComponent(id) + "/dispute", {}, token);
  },

  saveSettlementDraft(token: string, id: string, draft: SettlementDraft, key: string): Promise<GrievanceTicket> {
    return request("/settlements/" + encodeURIComponent(id) + "/dispute", {
      method: "POST", headers: operationHeaders(key), body: JSON.stringify({ snapshot: draft.snapshot, confirmed: true }),
    }, token);
  },

  recordedActivity(token: string, period: ActivityPeriod): Promise<RecordedActivity> {
    return request("/summary/recorded-activity" + ledgerQuery({ ...period }), {}, token);
  },

  activityTransactions(token: string, filter: ActivityFilter, page: LedgerPage): Promise<ActivityEntry[]> {
    return request("/summary/recorded-activity/transactions" + ledgerQuery({ ...filter, ...page }), {}, token);
  },

  transactionDetails(token: string, id: string): Promise<LedgerDetail> {
    return request("/transactions/" + encodeURIComponent(id) + "/details", {}, token);
  },

  removeEvidence(token: string, id: string): Promise<void> {
    return request("/inbox/evidence/" + encodeURIComponent(id), { method: "DELETE" }, token);
  },

  listTransactions(token: string, filters: TransactionQuery = {}): Promise<CanonicalTransaction[]> {
    return request("/transactions" + ledgerQuery({ ...filters }), {}, token);
  },

  transactionEvidence(token: string, id: string): Promise<FinancialEvidence[]> {
    return request(`/transactions/${encodeURIComponent(id)}/evidence`, {}, token);
  },

  listDemoProfiles(): Promise<DemoProfileSummary[]> {
    return request<DemoProfileSummary[]>("/demo/profiles");
  },

  onboardWorker(payload: {
    name: string;
    external_auth_id: string;
    preferred_language: string;
    categories: Array<{ category: WorkCategory; description?: string }>;
  }): Promise<WorkerOnboardingResponse> {
    return request<WorkerOnboardingResponse>("/workers", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  createSource(
    token: string,
    payload: {
      source_name: string;
      work_category: WorkCategory;
      connection_type?: string;
    }
  ): Promise<IncomeSource> {
    return request<IncomeSource>(
      "/sources",
      {
        method: "POST",
        body: JSON.stringify({
          connection_type: "manual",
          ...payload,
        }),
      },
      token
    );
  },

  createObligation(
    token: string,
    payload: {
      title: string;
      category: string;
      amount: string;
      due_date: string;
      is_essential: boolean;
    }
  ): Promise<Obligation> {
    return request<Obligation>(
      "/obligations",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          frequency: "monthly",
          ...payload,
        }),
      },
      token
    );
  },

  deleteObligation(token: string, obligationId: string): Promise<void> {
    return request<void>(
      `/obligations/${obligationId}`,
      { method: "DELETE" },
      token
    );
  },

  createReserve(
    token: string,
    payload: {
      goal_name: string;
      target_amount: string;
      current_amount?: string;
    }
  ): Promise<SavingsGoal> {
    return request<SavingsGoal>(
      "/reserves",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          current_amount: "0.00",
          ...payload,
        }),
      },
      token
    );
  },

  getNetEarningsSummary(token: string): Promise<NetEarningsSummary> {
    return request<NetEarningsSummary>("/summary/net-earnings", {}, token);
  },

  listSources(token: string): Promise<IncomeSource[]> {
    return request<IncomeSource[]>("/sources", {}, token);
  },

  listEarnings(token: string): Promise<Earning[]> {
    return request<Earning[]>("/earnings", {}, token);
  },

  createEarning(
    token: string,
    payload: {
      source_id: string;
      gross_amount: string;
      incentive_amount?: string;
      tip_amount?: string;
      deduction_amount?: string;
      currency?: string;
      earned_at: string;
      notes?: string;
    },
    idempotencyKey?: string
  ): Promise<Earning> {
    return request<Earning>(
      "/earnings",
      {
        method: "POST",
        headers: operationHeaders(idempotencyKey),
        body: JSON.stringify({
          currency: "INR",
          verification_status: "manual",
          data_provenance: "manual",
          ...payload,
        }),
      },
      token
    );
  },

  listExpenses(token: string): Promise<Expense[]> {
    return request<Expense[]>("/expenses", {}, token);
  },

  createExpense(
    token: string,
    payload: {
      category: string;
      amount: string;
      expense_type: ExpenseType;
      spent_at: string;
      description?: string;
    },
    idempotencyKey?: string
  ): Promise<Expense> {
    return request<Expense>(
      "/expenses",
      {
        method: "POST",
        headers: operationHeaders(idempotencyKey),
        body: JSON.stringify({
          currency: "INR",
          source: "manual",
          data_provenance: "manual",
          ...payload,
        }),
      },
      token
    );
  },

  listObligations(token: string): Promise<Obligation[]> {
    return request<Obligation[]>("/obligations", {}, token);
  },

  listReserves(token: string): Promise<SavingsGoal[]> {
    return request<SavingsGoal[]>("/reserves", {}, token);
  },

  updateObligationStatus(
    token: string,
    obligationId: string,
    status: "upcoming" | "paid"
  ): Promise<Obligation> {
    return request<Obligation>(
      `/obligations/${obligationId}`,
      {
        method: "PATCH",
        body: JSON.stringify({ status }),
      },
      token
    );
  },

  calculateSafeToSpend(
    token: string,
    payload: {
      available_funds: string;
      expected_income: string;
      period_days?: number;
    }
  ): Promise<SafeToSpendResponse> {
    return request<SafeToSpendResponse>(
      "/summary/safe-to-spend",
      {
        method: "POST",
        body: JSON.stringify({
          available_funds_provenance: "manual",
          expected_income_provenance: "estimated",
          period_days: payload.period_days ?? 7,
          currency: "INR",
          ...payload,
        }),
      },
      token
    );
  },

  previewCsvImport(
    token: string,
    sourceId: string,
    csvContent: string
  ): Promise<CsvImportPreviewResponse> {
    return request<CsvImportPreviewResponse>(
      "/earnings/import/preview",
      {
        method: "POST",
        body: JSON.stringify({
          source_id: sourceId,
          csv_content: csvContent,
          default_currency: "INR",
        }),
      },
      token
    );
  },

  commitCsvImport(
    token: string,
    sourceId: string,
    csvContent: string,
    idempotencyKey?: string
  ): Promise<CsvImportCommitResponse> {
    return request<CsvImportCommitResponse>(
      "/earnings/import/commit",
      {
        method: "POST",
        headers: operationHeaders(idempotencyKey),
        body: JSON.stringify({
          source_id: sourceId,
          csv_content: csvContent,
          default_currency: "INR",
          confirmed: true,
        }),
      },
      token
    );
  },

  analyzeIncomeShock(token: string): Promise<IncomeShockAnalysis> {
    return request<IncomeShockAnalysis>(
      "/income-shock/analyze",
      {
        method: "POST",
        body: JSON.stringify({}),
      },
      token
    );
  },

  dismissShockAlert(token: string, alertId: string): Promise<void> {
    return request<void>(
      `/income-shock/alerts/${alertId}/dismiss`,
      { method: "PATCH" },
      token
    );
  },

  getFinancialTrends(token: string, days = 21): Promise<FinancialTrendsResponse> {
    return request<FinancialTrendsResponse>(
      `/summary/trends?days=${days}`,
      {},
      token
    );
  },

  exportSummary(token: string): Promise<SummaryExportResponse> {
    return request<SummaryExportResponse>("/summary/export", {}, token);
  },

  getDailyBriefing(token: string): Promise<DailyBriefingResponse> {
    return request<DailyBriefingResponse>("/briefing/daily", {}, token);
  },

  simulateDigitalTwin(
    token: string,
    payload: {
      opening_available_cash: string;
      horizon_days?: number;
      fuel_cost_change_pct?: string;
      demand_drop_pct?: string;
      days_off?: number;
      repair_expense?: string;
      delayed_payout_amount?: string;
      payout_delay_days?: number;
      new_recurring_expense?: string;
    }
  ): Promise<DigitalTwinResponse> {
    return request<DigitalTwinResponse>(
      "/digital-twin/simulate",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          horizon_days: 30,
          ...payload,
        }),
      },
      token
    );
  },

  updateWorkerPreferences(
    token: string,
    payload: { shock_drop_threshold_pct?: string; obligation_horizon_days?: number }
  ): Promise<Worker> {
    return request<Worker>(
      "/workers/me/preferences",
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      },
      token
    );
  },

  simulateScenario(
    token: string,
    payload: {
      scenario_type?: string;
      available_cash: string;
      baseline_expected_income: string;
      period_days?: number;
      income_drop_pct?: string;
      days_off?: number;
      unexpected_expense?: string;
      delayed_payout_amount?: string;
    }
  ): Promise<ScenarioComparison> {
    return request<ScenarioComparison>(
      "/scenarios/simulate",
      {
        method: "POST",
        body: JSON.stringify({
          scenario_type: payload.scenario_type ?? "custom",
          currency: "INR",
          persist_run: true,
          ...payload,
        }),
      },
      token
    );
  },

  queryCopilot(
    token: string,
    payload: {
      message: string;
      language?: string;
      available_cash?: string;
      expected_income?: string;
    }
  ): Promise<CopilotQueryResponse> {
    return request<CopilotQueryResponse>(
      "/copilot/query",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    );
  },

  confirmCopilotEntries(
    token: string,
    payload: {
      confirmed: boolean;
      earnings: ProposedEarningEntry[];
      expenses: ProposedExpenseEntry[];
    },
    idempotencyKey?: string
  ): Promise<CopilotConfirmEntriesResponse> {
    return request<CopilotConfirmEntriesResponse>(
      "/copilot/confirm-entries",
      {
        method: "POST",
        headers: operationHeaders(idempotencyKey),
        body: JSON.stringify(payload),
      },
      token
    );
  },

  sendVoiceTranscript(
    token: string,
    payload: {
      transcript_text: string;
      language_hint?: string;
      available_cash?: string;
      expected_income?: string;
    }
  ): Promise<VoiceUtteranceResponse> {
    return request<VoiceUtteranceResponse>(
      "/voice/utterance",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    );
  },

  analyzeScamMessage(
    token: string,
    messageText: string
  ): Promise<ScamShieldAnalyzeResponse> {
    return request<ScamShieldAnalyzeResponse>(
      "/scamshield/analyze",
      {
        method: "POST",
        body: JSON.stringify({ message_text: messageText }),
      },
      token
    );
  },

  listConsents(token: string): Promise<ConsentRecord[]> {
    return request<ConsentRecord[]>("/consent", {}, token);
  },

  revokeConsent(token: string, consentId: string): Promise<ConsentRecord> {
    return request<ConsentRecord>(
      `/consent/${consentId}/revoke`,
      { method: "POST" },
      token
    );
  },

  grantConsent(token: string, consentId: string): Promise<ConsentRecord> {
    return request<ConsentRecord>(
      `/consent/${consentId}/grant`,
      { method: "POST" },
      token
    );
  },

  listAuditEvents(token: string): Promise<AuditEvent[]> {
    return request<AuditEvent[]>("/audit/events", {}, token);
  },

  getBfsiBundle(token: string): Promise<GigWorkerBFSIBundle> {
    return request<GigWorkerBFSIBundle>("/trust/bfsi-bundle", {}, token);
  },

  listGrievances(token: string): Promise<GrievanceTicket[]> {
    return request<GrievanceTicket[]>("/trust/grievances", {}, token);
  },

  fileGrievance(
    token: string,
    payload: {
      category: string;
      subject: string;
      description: string;
      disputed_amount?: string;
      provider_reference?: string;
    }
  ): Promise<GrievanceTicket> {
    return request<GrievanceTicket>(
      "/trust/grievances",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token
    );
  },

  resolveGrievance(token: string, ticketId: string): Promise<GrievanceTicket> {
    return request<GrievanceTicket>(
      `/trust/grievances/${ticketId}/resolve`,
      { method: "POST" },
      token
    );
  },

  listSampleIncentives(token: string): Promise<SamplePartnerIncentive[]> {
    return request<SamplePartnerIncentive[]>(
      "/integrations/paytm/sample-incentives",
      {},
      token
    );
  },

  createSandboxPayout(
    token: string,
    payload: { incentive_id: string; amount: string; user_confirmed: boolean }
  ): Promise<PayoutStatusResponse> {
    return request<PayoutStatusResponse>(
      "/integrations/paytm/payouts",
      {
        method: "POST",
        body: JSON.stringify({
          currency: "INR",
          simulate_failure: false,
          ...payload,
        }),
      },
      token
    );
  },

  async getForecastOverview(
    token: string,
    horizonDays = 14
  ): Promise<ForecastOverviewResponse> {
    return request<ForecastOverviewResponse>(
      `/forecasts?horizon_days=${horizonDays}`,
      { method: "GET" },
      token
    );
  },

  async createForecastRun(
    token: string,
    horizonDays = 14
  ): Promise<ForecastResponse> {
    return request<ForecastResponse>(
      "/forecasts",
      {
        method: "POST",
        body: JSON.stringify({ horizon_days: horizonDays, currency: "INR" }),
      },
      token
    );
  },

  async previewPassport(token: string, periodStart?: string, periodEnd?: string): Promise<PassportPreviewOut> {
    const params = new URLSearchParams();
    if (periodStart) params.set("period_start", periodStart);
    if (periodEnd) params.set("period_end", periodEnd);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<PassportPreviewOut>(`/passport${qs}`, { method: "GET" }, token);
  },

  async listPassportExports(token: string): Promise<PassportRecordSummary[]> {
    return request<PassportRecordSummary[]>("/passport/exports", { method: "GET" }, token);
  },

  async exportPassport(
    token: string,
    payload: {
      period_start?: string;
      period_end?: string;
      purpose: string;
      recipient_label?: string;
      expires_in_hours: number;
      worker_reviewed: boolean;
    }
  ): Promise<PassportExportOut> {
    return request<PassportExportOut>(
      "/passport",
      { method: "POST", body: JSON.stringify({ currency: "INR", ...payload }) },
      token
    );
  },

  async revokePassport(token: string, passportId: string): Promise<PassportRecordSummary> {
    return request<PassportRecordSummary>(
      `/passport/${passportId}/revoke`,
      { method: "POST" },
      token
    );
  },

  async extractDocument(
    token: string,
    payload: DocumentExtractionRequest
  ): Promise<DocumentExtractionResponse> {
    const formData = new FormData();
    formData.append("document_type", payload.documentType);
    if (payload.allowExternalProcessing) formData.append("allow_external_processing", "true");
    if (payload.documentText) {
      formData.append("document_text", payload.documentText);
    }
    if (payload.webFile) {
      formData.append("file", payload.webFile, payload.fileName || "document.jpg");
    } else if (payload.fileUri) {
      formData.append("file", {
        uri: payload.fileUri,
        name: payload.fileName || "document.jpg",
        type: payload.mimeType || "image/jpeg",
      } as unknown as Blob);
    }

    const resp = await fetch(`${API_BASE_URL}/extract/document`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: formData,
    });
    if (!resp.ok) {
      const detail = await resp.text();
      throw new Error(`API ${resp.status}: ${detail}`);
    }
    return (await resp.json()) as DocumentExtractionResponse;
  },

  async sendVoiceAudio(
    token: string,
    payload: {
      fileUri?: string;
      fileName?: string;
      mimeType?: string;
      webFile?: Blob;
      language_hint?: string;
      available_cash?: string;
      expected_income?: string;
    }
  ): Promise<VoiceUtteranceResponse> {
    const formData = new FormData();
    if (payload.language_hint) {
      formData.append("language_hint", payload.language_hint);
    }
    if (payload.available_cash) {
      formData.append("available_cash", payload.available_cash);
    }
    if (payload.expected_income) {
      formData.append("expected_income", payload.expected_income);
    }
    if (payload.webFile) {
      formData.append("file", payload.webFile, payload.fileName || "voice.webm");
    } else if (payload.fileUri) {
      formData.append("file", {
        uri: payload.fileUri,
        name: payload.fileName || "voice.webm",
        type: payload.mimeType || "audio/webm",
      } as unknown as Blob);
    }

    const resp = await fetch(`${API_BASE_URL}/voice/audio`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: formData,
    });
    if (!resp.ok) {
      const detail = await resp.text();
      throw new Error(`API ${resp.status}: ${detail}`);
    }
    return (await resp.json()) as VoiceUtteranceResponse;
  },

  async getCreditReadiness(token: string, currency = "INR"): Promise<CreditReadinessOut> {
    return request<CreditReadinessOut>(`/partner-applications/readiness?currency=${encodeURIComponent(currency)}`, {}, token);
  },

  async listPartnerApplications(token: string): Promise<PartnerApplicationOut[]> {
    return request<PartnerApplicationOut[]>("/partner-applications", {}, token);
  },

  async submitPartnerApplication(
    token: string,
    payload: {
      product_type: string;
      partner_name: string;
      requested_amount: string;
      passport_id?: string | null;
      separate_consent_confirmed: boolean;
      disclosure_acknowledged: boolean;
    }
  ): Promise<PartnerApplicationOut> {
    return request<PartnerApplicationOut>(
      "/partner-applications",
      { method: "POST", body: JSON.stringify({ currency: "INR", ...payload }) },
      token
    );
  },

  async withdrawPartnerApplication(token: string, applicationId: string): Promise<PartnerApplicationOut> {
    return request<PartnerApplicationOut>(
      `/partner-applications/${applicationId}/withdraw`,
      { method: "POST" },
      token
    );
  },

  async getCoverageInventory(token: string): Promise<CoverageInventoryOut> {
    return request<CoverageInventoryOut>("/coverage", {}, token);
  },

  async addCoveragePolicy(
    token: string,
    payload: Record<string, unknown>
  ): Promise<InsurancePolicyOut> {
    return request<InsurancePolicyOut>(
      "/coverage",
      { method: "POST", body: JSON.stringify(payload) },
      token
    );
  },

  async listClaims(token: string): Promise<InsuranceClaimOut[]> {
    return request<InsuranceClaimOut[]>("/claims", {}, token);
  },

  async submitClaim(token: string, payload: Record<string, unknown>): Promise<InsuranceClaimOut> {
    return request<InsuranceClaimOut>(
      "/claims",
      { method: "POST", body: JSON.stringify(payload) },
      token
    );
  },

  async getSavingsRunway(
    token: string,
    opts?: { dailyEssentialsOverride?: string; targetRunwayDays?: number }
  ): Promise<SavingsRunwayOut> {
    const qs = new URLSearchParams({ currency: "INR" });
    if (opts?.dailyEssentialsOverride) {
      qs.set("daily_essentials_override", opts.dailyEssentialsOverride);
    }
    if (opts?.targetRunwayDays) {
      qs.set("target_runway_days", String(opts.targetRunwayDays));
    }
    return request<SavingsRunwayOut>(`/savings/runway?${qs.toString()}`, {}, token);
  },

  async planSavingsRunway(
    token: string,
    payload: {
      daily_essentials_override?: string | null;
      reserve_override?: string | null;
      target_runway_days: number;
    }
  ): Promise<SavingsRunwayOut> {
    return request<SavingsRunwayOut>(
      "/savings/runway/plan",
      { method: "POST", body: JSON.stringify({ currency: "INR", ...payload }) },
      token
    );
  },

  async getTrustDashboard(token: string): Promise<TrustDashboardOut> {
    return request<TrustDashboardOut>("/trust/dashboard", {}, token);
  },

  async openGrievanceCase(
    token: string,
    payload: {
      category: string;
      subject: string;
      responsible_institution: string;
    }
  ): Promise<GrievanceCaseOut> {
    return request<GrievanceCaseOut>(
      "/trust/cases",
      { method: "POST", body: JSON.stringify(payload) },
      token
    );
  },
};
