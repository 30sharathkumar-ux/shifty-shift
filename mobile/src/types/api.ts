export type WorkCategory =
  | "delivery"
  | "driver"
  | "freelancer"
  | "home_service"
  | "other";

export type ExpenseType =
  | "work_related"
  | "household"
  | "financial_obligation"
  | "other";

// Ledger v1. Monetary amounts stay as decimal strings across the wire.
export type LedgerProvenance = "manual" | "imported" | "partner_verified" | "estimated" | "hypothetical";
export type EconomicType =
  | "earning" | "expense" | "payout_receipt" | "transfer" | "refund"
  | "reversal" | "loan_proceeds" | "loan_repayment";

export interface ConnectionCreate {
  schema_version: 1;
  provider: "synthetic";
  scope: "fixture_import";
  consent_id: string;
}

export interface DataConnection extends Omit<ConnectionCreate, "provider" | "scope"> {
  provider: "synthetic" | "gmail" | BankChannel;
  scope: "fixture_import" | "gmail_readonly" | "statement_review" | "aa_deposit_fixture";
  id: string;
  status: "active" | "revoked" | "expired";
  created_at: string;
  expires_at: string | null;
  last_synced_at: string | null;
}

export interface EvidenceImport {
  schema_version: 1;
  connection_id: string;
  external_id: string;
  economic_type: EconomicType | "unknown";
  amount: string;
  currency: "INR";
  direction: "credit" | "debit";
  occurred_at: string;
  source_id?: string | null;
  category?: string | null;
  expense_type?: ExpenseType | null;
  platform?: string | null;
  reference?: string | null;
  masked_account?: string | null;
}

export interface FinancialEvidence {
  schema_version: 1;
  id: string;
  connection_id: string;
  observed_at: string;
  provenance: LedgerProvenance;
  parser_version: string;
  retain_until: string;
  sanitized_fields: Record<string, string | Record<string, string | null>>;
}

export type CorrectionLabel = "gig_payout" | "other_income" | "work_expense" | "personal_expense"
  | "refund" | "reversal" | "internal_transfer" | "savings_transfer" | "insurance_premium"
  | "loan_proceeds" | "loan_repayment";

export interface FinancialExtraction {
  contract: "financial-v1";
  parser_version: string;
  classification: string;
  status: string;
  direction: "credit" | "debit";
  amount: string;
  currency: "INR";
  occurred_at: string;
  reference: string | null;
  counterparty: string | null;
  platform: string | null;
  components: {
    base: string; incentives: string; bonuses: string | null; tips: string; deductions: string;
    expected_payout: string | null; expected_payout_at: string | null;
  } | null;
  provenance: Record<string, string>;
  confidence_band: "supported" | "review" | "abstain";
  reasons: string[];
  corrections: CorrectionLabel[];
  corrected_label: CorrectionLabel | null;
  can_suggest: boolean;
}

export interface TransactionCandidate extends Required<Omit<EvidenceImport, "connection_id" | "external_id">> {
  extraction?: FinancialExtraction;
  bank?: BankEvidence | null;
  breakdown: {
    gross_amount: string;
    incentive_amount: string;
    tip_amount: string;
    deduction_amount: string;
    payout_at: string | null;
    settlement?: SettlementDetails | null;
  } | null;
  id: string;
  evidence_id: string;
  confidence: string | null;
  validation_errors: string[];
  review_state: "pending" | "confirmed" | "rejected";
  transaction_id: string | null;
  version: number;
}

export type BankChannel = "bank_statement" | "aa_fixture";

export interface BankPeriod {
  from_date: string;
  to_date: string;
}

export interface BankAccess {
  connection: DataConnection;
  consent_status: "pending" | "granted" | "expired" | "revoked";
  date_range: BankPeriod;
  availability: "not_requested" | "partial" | "complete";
}

export interface BankEvidence {
  origin: "uploaded_statement" | "simulated_aa";
  account_key: string;
  description: string;
  value_date: string | null;
  balance: string | null;
  available_balance: string | null;
}

export interface StatementPreview {
  fingerprint: string;
  masked_account: string;
  opening_balance: string | null;
  closing_balance: string | null;
  total_credits: string;
  total_debits: string;
  balance_status: "verified" | "partial" | "inconsistent";
  issues: string[];
  rows: Array<Pick<BankEvidence, "description" | "value_date" | "balance" | "available_balance"> & {
    classification?: string;
    transaction_date: string;
    reference: string;
    amount: string;
    direction: "debit" | "credit";
    economic_type: EconomicType | "unknown";
    expense_type: ExpenseType | null;
  }>;
}

export interface CandidateReview {
  correction?: CorrectionLabel;
  allow_evaluation?: boolean;
  schema_version: 1;
  decision: "confirm" | "reject";
  version: number;
}

export type LedgerProjection =
  | { earning_id: string; expense_id: null }
  | { earning_id: null; expense_id: string };

export interface CanonicalTransaction {
  schema_version: 1;
  id: string;
  economic_type: EconomicType;
  direction: "credit" | "debit";
  amount: string;
  incentive_amount: string;
  tip_amount: string;
  deduction_amount: string;
  currency: string;
  source_id: string | null;
  category: string | null;
  expense_type: ExpenseType | null;
  occurred_at: string;
  effective_date: string;
  payout_at: string | null;
  received_at: string | null;
  created_at: string;
  mode: "synthetic" | "sandbox" | "live";
  provenance: LedgerProvenance;
  verification_status: string;
  review_state: "legacy" | "confirmed";
  status: "posted" | "voided";
  voided_at: string | null;
  projection: LedgerProjection | null;
}

export interface LedgerEvidenceTrace {
  evidence_id: string | null;
  source: string;
  source_trust: "worker_reported" | "unverified_alert" | "uploaded_document" | "imported_file" | "simulated" | "historical_record";
  observed_at: string;
  retain_until: string | null;
  removed_at: string | null;
  freshness: "retained" | "expired" | "deleted" | "ledger_record";
  connection_status: "active" | "expired" | "revoked" | null;
  provenance: string;
  confidence_band: "supported" | "review" | "abstain" | null;
  parser_confidence: string | null;
  amount_basis: "source_field" | "sum_of_components" | "ledger_fields" | null;
  amounts: {
    amount: string;
    currency: string;
    gross_amount: string | null;
    incentive_amount: string | null;
    tip_amount: string | null;
    deduction_amount: string | null;
    expected_payout: string | null;
  } | null;
  current: boolean;
}

export interface LedgerDetail {
  transaction: CanonicalTransaction;
  original_mode: CanonicalTransaction["mode"];
  evidence: LedgerEvidenceTrace[];
  audit: {
    action: string;
    actor: "worker" | "system";
    at: string;
    evidence_id: string | null;
    previous_id: string | null;
    transaction_id: string | null;
    classification: string | null;
  }[];
  correction: {
    candidate_id: string;
    revision: number;
    classifications: (CorrectionLabel | "original")[];
  } | null;
}

export type ActivityMetric = "earned_income" | "received_cash" | "work_costs" | "net_work_earnings" |
  "personal_spending" | "remaining_recorded_cash";

export type SettlementStatus = "pending" | "partially_received" | "matched" | "adjusted" |
  "overdue" | "disputed" | "reversed" | "overpaid";

export interface SettlementPayment {
  transaction_id: string;
  amount: string;
  posted_at: string;
}

export interface SettlementRecord {
  id: string;
  earning_id: string;
  source_name: string;
  expected_candidate_id: string | null;
  adjustment_candidate_id: string | null;
  original_due_date: string;
  due_date: string;
  original_expected: string;
  expected: string;
  received: string;
  reversed_amount: string;
  net_received: string;
  difference: string;
  status: SettlementStatus;
  as_of_date: string;
  days_past_due: number;
  receipts: SettlementPayment[];
  reversals: SettlementPayment[];
  components: { component: "deductions" | "incentives"; expected: string; revised: string; difference: string }[];
  history: { action: string; at: string; reason: string | null; amount: string | null; due_date: string | null }[];
  version: number;
  grievance_id: string | null;
}

export interface SettlementOption {
  earning_id: string;
  source_name: string;
  earned_date: string;
  due_date: string | null;
  expected_amount: string;
  based_on_statement: boolean;
}

export interface SettlementStatement {
  candidate_id: string;
  observed_at: string;
  due_date: string | null;
  expected_amount: string;
}

export interface SettlementDraft {
  settlement_id: string;
  snapshot: string;
  subject: string;
  description: string;
  next_authorized_contact: string;
  earning_id: string;
  receipt_ids: string[];
  reversal_ids: string[];
}

export type SettlementUpdate =
  | { action: "receipt" | "reversal"; version: number; transaction_id: string; amount: string }
  | { action: "adjust"; version: number; due_date: string; expected_amount: string;
      reason: "platform_update" | "entry_correction" | "confirmed_cancellation"; statement_candidate_id?: string };

export type IncentiveContext = "unknown" | "standard" | "time_limited" | "target_based" | "other";

export interface WorkEntry {
  id: string;
  economic_type: "earning" | "expense";
  amount: string;
  category: string | null;
  status: "posted" | "voided";
}

export interface WorkSessionInput {
  source_id: string;
  work_date: string;
  started_at: string | null;
  ended_at: string | null;
  distance_km: string | null;
  costs_reviewed: boolean;
  incentive_context: IncentiveContext;
  confirmed: true;
  earning_ids: string[];
  expense_ids: string[];
}

export interface WorkSession extends Omit<WorkSessionInput, "confirmed" | "earning_ids" | "expense_ids"> {
  id: string;
  entries: WorkEntry[];
  version: number;
  voided_at: string | null;
}

export interface ProfitabilitySample {
  gross_earned: string | null;
  incentives: string | null;
  platform_deductions: string | null;
  assigned_operating_costs: string | null;
  net_after_assigned_costs: string | null;
  sessions: number;
  dates: number;
  sessions_with_earnings: number;
  sessions_with_hours: number;
  sessions_with_distance: number;
  sessions_with_reviewed_costs: number;
  recorded_hours: string | null;
  recorded_distance_km: string | null;
  net_per_hour: string | null;
  net_per_km: string | null;
  minimum_session_net_per_hour: string | null;
  maximum_session_net_per_hour: string | null;
  incentive_contexts: IncentiveContext[];
  payout_delay_samples: number;
  median_days_after_due: string | null;
}

export interface PlatformProfitability {
  source_id: string;
  source_name: string;
  unassigned_gross: string;
  unassigned_earnings: number;
  activity: ProfitabilitySample;
}

export type OpportunityView = "history" | "simulation";
export type OfferFreshness = "current" | "expired" | "not_yet_current";
export type OfferReason = "expired" | "not_yet_current" | "conditions_unsafe" | "conditions_unknown" |
  "switching_restricted" | "switching_unknown" | "gross_unknown" | "work_costs_unknown" |
  "switching_cost_unknown" | "work_time_unknown" | "waiting_time_unknown" | "switching_time_unknown" |
  "conditional_incentive_excluded" | "ineligible_incentive_excluded" | "guaranteed_incentive_unknown";

export interface OpportunityOffer {
  source: { id: string; label: string; kind: "simulated" | "authorized_offer" };
  terms: {
    id: string;
    title: string;
    listed_at: string;
    expires_at: string;
    currency: "INR";
    base_gross: string | null;
    incentive: { amount: string | null; eligibility: "guaranteed" | "conditional" | "not_eligible" } | null;
    work_cost: string | null;
    switching_cost: string | null;
    work_minutes: number | null;
    waiting_minutes: number | null;
    switching_minutes: number | null;
    switching: "eligible" | "restricted" | "unknown";
    conditions: "ordinary" | "hazardous" | "unsafe_speed" | "excessive_hours" | "unknown";
  };
  freshness: OfferFreshness;
  projection: {
    basis: "stated_pay" | "known_pay_only";
    gross: string | null;
    total_minutes: number | null;
    net: string | null;
    net_per_hour: string | null;
    reasons: OfferReason[];
  };
}

export interface OpportunityFeed {
  as_of: string;
  view: OpportunityView;
  authorized_offers_available: boolean;
  simulation_available: boolean;
  fallback: "simulation_unavailable" | null;
  offers: OpportunityOffer[];
  history: (ActivityPeriod & {
    currency: "INR";
    kind: "historical_recorded";
    unallocated_operating_costs: string;
    platforms: PlatformProfitability[];
  }) | null;
}

export interface ProfitabilityReport extends ActivityPeriod {
  timezone: "Asia/Kolkata";
  currency: "INR";
  unallocated_operating_costs: string;
  unallocated_cost_records: number;
  platforms: PlatformProfitability[];
  comparison: {
    sample: "insufficient" | "matched_observations";
    matched_dates: number;
    windows: {
      work_date: string;
      time_band: string;
      incentive_context: IncentiveContext;
      recorded_incentives: boolean;
    }[];
    platforms: PlatformProfitability[];
  } | null;
}

export interface ActivityPeriod {
  start_date: string;
  end_date: string;
}

export interface ActivityFilter extends ActivityPeriod {
  metric: ActivityMetric;
}

export interface ActivityValue {
  amount: string | null;
  coverage: "recorded_only" | "unknown";
}

export type RecordedActivity = ActivityPeriod & Record<ActivityMetric, ActivityValue> & {
  timezone: "Asia/Kolkata";
  currency: string;
  base_earnings: string | null;
  incentives: string | null;
  tips: string | null;
  recorded_platform_deductions: string | null;
  recorded_work_expenses: string | null;
  cash_adjustments: string | null;
  missing_inputs: ("earned_income" | "receipts" | "work_expenses" | "personal_expenses" | "cash_inflows" | "cash_outflows")[];
};

export interface ActivityEntry {
  transaction_id: string;
  date: string;
  economic_type: string;
  category: string | null;
  contribution: string;
}

export interface LedgerPage {
  limit?: number;
  offset?: number;
}

export interface TransactionQuery extends LedgerPage {
  economic_type?: EconomicType;
  start_date?: string;
  end_date?: string;
  category?: string;
  provenance?: LedgerProvenance;
  status?: CanonicalTransaction["status"];
}

export interface WorkerCategory {
  id: string;
  category: WorkCategory;
  description: string | null;
  created_at: string;
}

export interface Worker {
  id: string;
  name: string | null;
  external_auth_id: string;
  preferred_language: string;
  is_synthetic: boolean;
  shock_drop_threshold_pct?: string;
  obligation_horizon_days?: number;
  created_at: string;
  updated_at: string;
  categories: WorkerCategory[];
}

export interface DemoProfileSummary {
  worker: Worker;
  access_token: string;
  token_type: string;
  note: string;
}

export interface WorkerOnboardingResponse {
  worker: Worker;
  access_token: string;
  token_type: string;
}

export interface IncomeSource {
  id: string;
  worker_id: string;
  source_name: string;
  work_category: WorkCategory;
  connection_type: string;
  connection_status: string;
  created_at: string;
}

export interface Earning {
  id: string;
  worker_id: string;
  source_id: string;
  gross_amount: string;
  incentive_amount: string;
  tip_amount: string;
  deduction_amount: string;
  currency: string;
  earned_at: string;
  payout_at: string | null;
  reference_id: string | null;
  verification_status: string;
  data_provenance: string;
  notes: string | null;
  created_at: string;
}

export interface Expense {
  id: string;
  worker_id: string;
  category: string;
  amount: string;
  currency: string;
  expense_type: ExpenseType;
  spent_at: string;
  source: string;
  data_provenance: string;
  description: string | null;
  created_at: string;
}

export interface Obligation {
  id: string;
  worker_id: string;
  title: string;
  category: string;
  amount: string;
  currency: string;
  due_date: string;
  frequency: string;
  is_essential: boolean;
  status: string;
}

export interface SavingsGoal {
  id: string;
  worker_id: string;
  goal_name: string;
  target_amount: string;
  current_amount: string;
  currency: string;
  target_date: string | null;
}

export interface SourceEarningsBreakdown {
  source_id: string;
  source_name: string;
  work_category: string;
  gross_amount: string;
  incentive_amount: string;
  tip_amount: string;
  gross_recorded_income: string;
  deduction_amount: string;
  record_count: number;
  provenance_counts: Record<string, number>;
  verification_counts: Record<string, number>;
}

export interface ExpenseCategoryBreakdown {
  category: string;
  expense_type: string;
  total_amount: string;
  record_count: number;
}

export interface NetEarningsSummary {
  worker_id: string;
  currency: string;
  period_start: string | null;
  period_end: string | null;
  gross_earnings: string;
  total_incentives: string;
  total_tips: string;
  gross_recorded_income: string;
  platform_deductions: string;
  recorded_work_expenses: string;
  net_work_earnings: string;
  net_earnings_label: string;
  recorded_household_expenses: string;
  recorded_financial_obligations_paid: string;
  recorded_other_expenses: string;
  upcoming_essential_obligations: string;
  reserve_target_total: string;
  source_breakdown: SourceEarningsBreakdown[];
  expense_breakdown: ExpenseCategoryBreakdown[];
  formula_explanation: string;
  assumptions: string[];
  warnings: string[];
  is_synthetic_profile: boolean;
}

export interface CashFlowLineItem {
  label: string;
  amount: string;
  item_type: string;
  provenance: string;
  included: boolean;
  note: string | null;
}

export interface SafeToSpendResponse {
  worker_id: string;
  currency: string;
  period_start: string;
  period_end: string;
  period_days: number;
  available_funds: string;
  available_funds_provenance: string;
  expected_income: string;
  expected_income_provenance: string;
  known_essential_expenses: string;
  chosen_reserve: string;
  estimated_safe_to_spend: string;
  estimated_shortfall: string;
  is_shortfall: boolean;
  safe_to_spend_label: string;
  formula_explanation: string;
  included_items: CashFlowLineItem[];
  excluded_items: CashFlowLineItem[];
  assumptions: string[];
  warnings: string[];
  is_synthetic_profile: boolean;
}

export interface CsvPreviewRow {
  row_number: number;
  status: "ready" | "review" | "duplicate" | "invalid";
  reason: string | null;
  reference_id: string | null;
  gross_amount: string | null;
  incentive_amount: string;
  tip_amount: string;
  deduction_amount: string;
  currency: string;
  earned_at: string | null;
  notes: string | null;
}

export interface CsvImportPreviewResponse {
  source_id: string;
  source_name: string;
  total_rows: number;
  ready_count: number;
  review_count?: number;
  duplicate_count: number;
  invalid_count: number;
  total_ready_gross_income: string;
  total_ready_deductions: string;
  currency: string;
  rows: CsvPreviewRow[];
}

export interface CsvImportCommitResponse {
  source_id: string;
  imported_count: number;
  skipped_duplicate_count: number;
  skipped_invalid_count: number;
  imported_earning_ids: string[];
  data_provenance: string;
  verification_status: string;
}

export interface AffectedObligationSummary {
  id: string;
  title: string;
  category: string;
  amount: string;
  due_date: string;
  is_essential: boolean;
}

export interface IncomeShockAnalysis {
  worker_id: string;
  currency: string;
  status: "alert_triggered" | "stable" | "insufficient_data";
  data_sufficient: boolean;
  alert_triggered: boolean;
  severity: "medium" | "high" | null;
  baseline_period: string;
  comparison_period: string;
  baseline_active_days: number;
  recent_active_days: number;
  baseline_total: string;
  recent_total: string;
  baseline_daily_avg: string | null;
  recent_daily_avg: string | null;
  percentage_change: string | null;
  drop_threshold_pct: string;
  affected_obligations: AffectedObligationSummary[];
  upcoming_essential_total: string;
  explanation: string;
  weekly_pattern_note: string | null;
  assumptions: string[];
  alert_id: string | null;
  alert_status: string | null;
  is_synthetic_profile: boolean;
}

export interface FinancialTrendPoint {
  date: string;
  label: string;
  gross_recorded_income: string;
  platform_deductions: string;
  work_expenses: string;
  household_expenses: string;
  net_work_earnings: string;
}

export interface FinancialTrendsResponse {
  worker_id: string;
  currency: string;
  days: number;
  points: FinancialTrendPoint[];
  formula_note: string;
  warnings: string[];
}

export interface SummaryExportResponse {
  worker_id: string;
  worker_name: string;
  generated_at: string;
  currency: string;
  is_synthetic_profile: boolean;
  plain_text_report: string;
  csv_report: string;
  summary: NetEarningsSummary;
}

export interface DigitalTwinIncomeForecast {
  method: string;
  daily_low: string;
  daily_expected: string;
  daily_high: string;
  daily_work_cost_baseline: string;
  backtest_mape_pct: string | null;
  uncertainty_note: string;
}

export interface DigitalTwinDayPoint {
  day_index: number;
  date: string;
  label: string;
  is_day_off: boolean;
  projected_inflow: string;
  pending_settlement_inflow?: string;
  projected_work_cost: string;
  obligation_outflow: string;
  extra_scenario_outflow: string;
  closing_low: string;
  closing_expected: string;
  closing_high: string;
  events: string[];
}

export interface DigitalTwinResponse {
  worker_id: string;
  currency: string;
  horizon_days: number;
  opening_available_cash: string;
  income_forecast: DigitalTwinIncomeForecast;
  ending_expected_balance: string;
  ending_low_balance: string;
  ending_high_balance: string;
  lowest_expected_balance: string;
  lowest_balance_date: string;
  first_shortfall_date: string | null;
  total_projected_inflows: string;
  total_projected_work_costs: string;
  total_projected_net_earnings?: string;
  total_pending_settlements?: string;
  total_scheduled_obligations: string;
  total_extra_scenario_costs: string;
  is_hypothetical?: boolean;
  protection_status?: string;
  protection_summary?: string;
  forecast_model_name?: string | null;
  forecast_status?: string | null;
  timeline: DigitalTwinDayPoint[];
  assumptions: string[];
  warnings: string[];
}

export interface ProactiveInsight {
  code: string;
  severity: "high" | "medium" | "info";
  title: string;
  message: string;
  metric_value: string | null;
}

export interface DailyBriefingResponse {
  worker_id: string;
  worker_name: string;
  generated_at: string;
  currency: string;
  headline: string;
  recent_7d_net_earnings: string;
  recent_7d_fuel_spend: string;
  upcoming_14d_obligations: string;
  reserve_progress_pct: string;
  reserve_current_total: string;
  reserve_target_total: string;
  insights: ProactiveInsight[];
  scheduler_status: string;
  assumptions: string[];
  is_synthetic_profile: boolean;
}

export interface ExtractedTransactionPreview {
  item_kind: "earning" | "expense";
  confidence_score: number;
  confidence_reasons: string[];
  potential_duplicate: boolean;
  duplicate_reason: string | null;
  earning: ProposedEarningEntry | null;
  expense: ProposedExpenseEntry | null;
}

export type DocumentType = "receipt" | "earnings_screenshot" | "settlement";
export interface DocumentFile {
  fileUri: string;
  fileName: string;
  mimeType: string;
  webFile?: Blob;
  size?: number;
}
export interface DocumentExtractionRequest extends Partial<DocumentFile> {
  documentType: DocumentType;
  documentText?: string;
  allowExternalProcessing?: boolean;
}
export interface SettlementDetails {
  bonus_amount: string;
  expected_payout: string | null;
  expected_payout_at: string | null;
}
export interface DocumentFacts {
  medium: "ocr" | "pdf" | "pasted";
  merchant: string | null;
}

export interface DocumentExtractionResponse {
  facts?: DocumentFacts;
  settlement?: Record<"base_earnings" | "incentives" | "bonuses" | "tips" | "deductions"
    | "expected_payout" | "expected_payout_at", string | null> | null;
  document_id: string | null;
  document_type: string;
  extraction_provider: string;
  requires_review: boolean;
  raw_extracted_text: string;
  items: ExtractedTransactionPreview[];
  proposed_earnings: ProposedEarningEntry[];
  proposed_expenses: ProposedExpenseEntry[];
  warnings: string[];
  worker_id: string;
  estimated_total_amount: string;
}

export interface ScenarioInputLabel {
  name: string;
  value: string;
  provenance: string;
}

export interface ScenarioComparison {
  run_id: string | null;
  worker_id: string;
  scenario_type: string;
  currency: string;
  period_days: number;
  baseline_expected_income: string;
  scenario_income: string;
  known_essential_expenses: string;
  additional_scenario_expenses: string;
  chosen_reserve: string;
  baseline_projected_discretionary: string;
  baseline_shortfall: string;
  baseline_is_shortfall: boolean;
  scenario_projected_discretionary: string;
  scenario_shortfall: string;
  scenario_is_shortfall: boolean;
  net_impact_delta: string;
  formula_explanation: string;
  pending_settlements_amount?: string;
  protection_status?: string;
  is_hypothetical?: boolean;
  input_labels: ScenarioInputLabel[];
  assumptions: string[];
  warnings: string[];
  created_at: string | null;
}

export interface ProposedEarningEntry {
  source_id: string | null;
  source_name: string;
  gross_amount: string;
  incentive_amount: string;
  tip_amount: string;
  deduction_amount: string;
  currency: string;
  earned_at: string;
  notes: string | null;
  is_ambiguous: boolean;
  ambiguity_reason: string | null;
}

export interface ProposedExpenseEntry {
  category: string;
  amount: string;
  expense_type: ExpenseType;
  currency: string;
  spent_at: string;
  description: string | null;
  is_ambiguous: boolean;
  ambiguity_reason: string | null;
}

export interface ToolExecutionTrace {
  tool_name: string;
  arguments: Record<string, unknown>;
  summary: string;
}

export interface CopilotQueryResponse {
  intent: string;
  detected_language: string;
  reply_text: string;
  requires_confirmation: boolean;
  proposed_earnings: ProposedEarningEntry[];
  proposed_expenses: ProposedExpenseEntry[];
  tool_traces: ToolExecutionTrace[];
  supporting_figures: Record<string, string>;
  assumptions: string[];
  warnings: string[];
  llm_provider_used: string;
  data_provenance_notes: string[];
  ui_action?: Record<string, unknown> | null;
  evidence_references?: string[];
  clarification_needed?: boolean;
}

export interface CopilotConfirmEntriesResponse {
  saved_earning_ids: string[];
  saved_expense_ids: string[];
  summary_after_save: NetEarningsSummary | null;
}

export interface VoiceUtteranceResponse {
  transcript_text: string;
  detected_language: string;
  stt_provider_mode: string;
  tts_provider_mode: string;
  tts_audio_base64: string | null;
  copilot_response: CopilotQueryResponse;
}

export interface ScamIndicator {
  code: string;
  severity: string;
  title: string;
  explanation: string;
  matched_evidence: string | null;
}

export interface ScamShieldAnalyzeResponse {
  assessment_status: string;
  is_guaranteed_safe: boolean;
  indicators: ScamIndicator[];
  recommended_steps: string[];
  official_reporting_guidance: string[];
  disclaimer: string;
}

export interface ConsentRecord {
  id: string;
  worker_id: string;
  data_source: string;
  purpose: string;
  data_categories: string[];
  consent_status: string;
  granted_at: string;
  revoked_at: string | null;
}

export interface SelectedSms {
  kind: "sms";
  fingerprint: string;
  date: string;
  amount: string;
  direction: "credit" | "debit";
  economic_type: "earning" | "expense" | "transfer" | "payout_receipt";
  category?: "Fuel" | "Vehicle maintenance" | "Food / Groceries" | "Other Expense";
  source_id?: string;
}

export type InboxSelection =
  | SelectedSms
  | { kind: "message"; text: string; source_id: string }
  | { kind: "csv"; csv_content: string; source_id: string }
  | { kind: "document"; document_id: string; occurred_at: string; amount: string;
      facts?: DocumentFacts;
      confidence?: string;
      source_id?: string; tip_amount?: string; incentive_amount?: string; deduction_amount?: string;
      category?: string; expense_type?: ExpenseType; settlement?: SettlementDetails };

export interface IngestionJob {
  schema_version: 1;
  id: string;
  connection_id: string;
  kind: Exclude<InboxSelection["kind"], "sms"> | "sync";
  status: "queued" | "running" | "retry" | "succeeded" | "dead_letter" | "cancelled";
  attempts: number;
  available_at: string;
  processed: number;
  error_category: string | null;
  created_at: string;
  finished_at: string | null;
}

export interface ConnectionHealth {
  connection_id: string;
  status: "ready" | "expired" | "revoked" | "unavailable";
  last_synced_at: string | null;
  has_more: boolean;
  revocation_pending: boolean;
}

export interface AuditEvent {
  id: string;
  worker_id: string;
  actor_type: string;
  event_type: string;
  resource_type: string;
  resource_id: string | null;
  created_at: string;
}

export interface SamplePartnerIncentive {
  incentive_id: string;
  partner_name: string;
  title: string;
  amount: string;
  currency: string;
  approval_status: string;
  is_sandbox: boolean;
  label: string;
}

export interface PayoutStatusResponse {
  provider_reference: string;
  worker_id: string;
  incentive_id: string;
  amount: string;
  currency: string;
  state: string;
  state_history: string[];
  provider_mode: string;
  is_sandbox: boolean;
  disclaimer: string;
  created_at: string;
}

export interface GrievanceTicket {
  settlement_id?: string | null;
  next_authorized_contact?: string | null;
  settlement_evidence?: { earning_id: string; receipt_ids: string[]; reversal_ids: string[] } | null;
  ticket_id: string;
  worker_id: string;
  category: string;
  subject: string;
  description: string;
  disputed_amount: string | null;
  provider_reference: string | null;
  status: string;
  sla_window: string;
  next_steps: string[];
  created_at: string;
}

export interface BFSIBundlePillar {
  key: string;
  title: string;
  status_badge: string;
  primary_metric: string;
  summary: string;
  action_hint: string;
}

export interface GigWorkerBFSIBundle {
  worker_id: string;
  worker_name: string;
  segment: string;
  currency: string;
  trust_score_summary: string;
  open_grievances_count: number;
  pillars: BFSIBundlePillar[];
  disclaimer: string;
}

export interface ForecastBand {
  daily_low: string;
  daily_expected: string;
  daily_high: string;
  horizon_low: string;
  horizon_expected: string;
  horizon_high: string;
}

export interface ForecastModelMetric {
  model_name: string;
  mae: string;
  mape_pct: string | null;
  interval_coverage_pct: string;
  eval_points: number;
  selected: boolean;
}

export interface ForecastDayEstimate {
  date: string;
  weekday: string;
  income_low: string;
  income_expected: string;
  income_high: string;
  work_expense_low: string;
  work_expense_expected: string;
  work_expense_high: string;
  pending_settlement_inflow: string;
  scheduled_obligation_outflow: string;
}

export interface ForecastResponse {
  run_id: string | null;
  worker_id: string;
  mode: string;
  status: string;
  horizon_days: number;
  currency: string;
  as_of_date: string;
  model_name: string;
  model_version: string;
  data_snapshot_hash: string;
  sample_active_days: number;
  sample_calendar_days: number;
  missing_days_count: number;
  irregular_schedule: boolean;
  income_band: ForecastBand;
  work_expense_band: ForecastBand;
  pending_settlements_total: string;
  scheduled_obligations_total: string;
  model_disabled_reason: string | null;
  baseline_comparisons: ForecastModelMetric[];
  daily_breakdown: ForecastDayEstimate[];
  warnings: string[];
  disclaimer: string;
  created_at: string | null;
}

export interface ForecastRunSummary {
  id: string;
  horizon_days: number;
  currency: string;
  as_of_date: string;
  model_name: string;
  model_version: string;
  data_snapshot_hash: string;
  status: string;
  sample_active_days: number;
  sample_calendar_days: number;
  created_at: string;
}

export interface ForecastOverviewResponse {
  preview: ForecastResponse;
  recent_runs: ForecastRunSummary[];
}

export interface PassportSourceCoverage {
  source_name: string;
  work_category: string;
  earned_gross: string;
  earned_net_of_deductions: string;
  record_count: number;
  provenance_counts: Record<string, number>;
  verification_level: string;
}

export interface PassportPreviewOut {
  worker_label: string;
  is_synthetic: boolean;
  period_start: string;
  period_end: string;
  currency: string;
  earned_gross: string;
  platform_deductions: string;
  earned_net: string;
  received_cash: string;
  recorded_work_costs: string;
  net_work_earnings: string;
  personal_expenses: string;
  remaining_recorded_cash: string;
  overall_verification_status: string;
  coverage_days_with_records: number;
  total_period_days: number;
  provenance_summary: Record<string, number>;
  source_coverage: PassportSourceCoverage[];
  missing_data_disclosures: string[];
  privacy_notice: string;
  disclaimer: string;
}

export interface PassportExportOut {
  passport_id: string;
  share_token: string;
  share_url: string;
  purpose: string;
  recipient_label: string | null;
  expires_at: string;
  revoked_at: string | null;
  created_at: string;
  preview: PassportPreviewOut;
  plain_text_export: string;
  csv_export: string;
}

export interface PassportRecordSummary {
  passport_id: string;
  period_start: string;
  period_end: string;
  currency: string;
  purpose: string;
  recipient_label: string | null;
  is_synthetic: boolean;
  status: string;
  expires_at: string;
  revoked_at: string | null;
  created_at: string;
}

export interface CreditReadinessOut {
  worker_id: string;
  currency: string;
  is_synthetic: boolean;
  live_lending_enabled: boolean;
  disclosure_version: string;
  net_work_earnings_30d: string;
  essential_obligations_30d: string;
  estimated_monthly_surplus: string;
  active_days_30d: number;
  daily_income_min: string | null;
  daily_income_max: string | null;
  income_variability_spread_pct: string | null;
  verified_record_pct: string;
  affordability_band: string;
  missing_evidence: string[];
  transparent_assumptions: string[];
  prohibited_inputs_note: string;
  partner_decision_attribution: string;
}

export interface PartnerApplicationOut {
  id: string;
  worker_id: string;
  product_type: string;
  partner_name: string;
  provider_mode: string;
  consent_record_id: string | null;
  passport_id: string | null;
  requested_amount: string;
  currency: string;
  disclosure_version: string;
  status: string;
  partner_attribution_note: string;
  created_at: string;
  withdrawn_at: string | null;
}

export interface InsurancePolicyOut {
  id: string;
  worker_id: string;
  provider_name: string;
  policy_kind: string;
  policy_number_masked: string;
  terms_reference: string;
  official_contact: string;
  effective_from: string;
  effective_to: string;
  coverage_amount: string;
  currency: string;
  eligibility_note: string;
  exclusions_reference: string;
  source_status: string;
  duplicate_group_key: string;
  expiry_status: string;
  created_at: string;
}

export interface BenefitDiscoveryItem {
  key: string;
  title: string;
  category: string;
  source_status: string;
  eligibility_note: string;
  official_channel: string;
  auto_enrolled: boolean;
}

export interface InsuranceClaimOut {
  id: string;
  worker_id: string;
  policy_id: string;
  incident_type: string;
  incident_date: string;
  claimed_amount: string;
  currency: string;
  status: string;
  submission_mode: string;
  checklist_json: Array<Record<string, unknown>>;
  created_at: string;
}

export interface CoverageInventoryOut {
  worker_id: string;
  policies: InsurancePolicyOut[];
  duplicate_coverage_warnings: string[];
  benefit_discovery: BenefitDiscoveryItem[];
  safety_notice: string;
}

export interface SavingsRunwayOut {
  worker_id: string;
  currency: string;
  as_of_date: string;
  runway_status: string;
  available_reserve_total: string;
  reserve_target_total: string;
  daily_essential_outflow: string | null;
  denominator_source: string;
  estimated_runway_days: string | null;
  target_runway_days: number;
  target_reserve_needed: string | null;
  unpaid_obligations_total: string;
  unpaid_obligations: Array<{
    id: string;
    title: string;
    amount: string;
    due_date: string;
    is_essential: boolean;
    status: string;
  }>;
  adaptive_plan: {
    low_earnings_week: string;
    typical_week: string;
    target_gap_amount: string;
    estimated_weeks_to_target: string | null;
    note: string;
  };
  missing_data_flags: string[];
  assumptions: string[];
  transfers_executed: boolean;
  automatic_debits_enabled: boolean;
  disclaimer: string;
}

export interface GrievanceCaseOut {
  id: string;
  worker_id: string;
  category: string;
  subject: string;
  responsible_institution: string;
  status: string;
  external_report_confirmed: boolean;
  authorized_channel: string | null;
  resolution_note: string | null;
  created_at: string;
}

export interface TrustDashboardOut {
  worker_id: string;
  active_consents_count: number;
  revoked_consents_count: number;
  audit_events_count: number;
  scamshield_checks_count: number;
  open_cases_count: number;
  verified_resolved_cases_count: number;
  cases: GrievanceCaseOut[];
  official_escalation_channels: string[];
  trust_controls_note: string;
}
