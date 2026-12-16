import React, { useEffect, useState } from "react";
import {
  Platform,
  Pressable,
  ScrollView,
  Share,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { documentTypes } from "../ingestion/documentShare";
import type { SharedDocument } from "../ingestion/SelectedSmsShare";
import { InboxPanel } from "./InboxPanel";
import { LedgerEvidence } from "./LedgerEvidence";
import { PassportPanel } from "./PassportPanel";
import { ActivityDrilldown } from "./RecordedActivity";
import { SettlementPanel } from "./SettlementPanel";
import { ProfitabilityPanel } from "./ProfitabilityPanel";
import type { ActivityFilter } from "../types/api";
import type { AlertResult } from "../ingestion/bankAlerts";

import {
  AnimatedEntrance,
  CountUpAmount,
  SpringPressable,
  WeeklyBarChart,
} from "../components/MotionPrimitives";
import {
  PrimaryButton,
  QuickChip,
  SectionCard,
  StatusPill,
} from "../components/QuickPrimitives";
import { getStrings } from "../i18n/translations";
import { colors, formatInr, radii, spacing } from "../theme/tokens";
import {
  CsvImportCommitResponse,
  ConsentRecord,
  InboxSelection,
  CsvImportPreviewResponse,
  DocumentExtractionResponse,
  DocumentExtractionRequest,
  DocumentFile,
  DocumentType,
  Earning,
  Expense,
  ExpenseType,
  FinancialTrendsResponse,
  IncomeSource,
  NetEarningsSummary,
  ProposedEarningEntry,
  ProposedExpenseEntry,
  SummaryExportResponse,
  WorkCategory,
} from "../types/api";

interface Props {
  inboxToken: string;
  activitySelection?: ActivityFilter;
  sharedDocument: SharedDocument | null;
  clearSharedDocument: () => void;
  sharedSms: AlertResult | null;
  clearSharedSms: () => void;
  consents: ConsentRecord[];
  onInboxPosted: () => Promise<void>;
  sources: IncomeSource[];
  earnings: Earning[];
  expenses: Expense[];
  trends?: FinancialTrendsResponse | null;
  summary?: NetEarningsSummary | null;
  initialSubTab?: "log" | "scan" | "csv" | "history" | "inbox";
  focusSection?: "earning" | "expense";
  language?: string;
  onAddSource: (payload: { source_name: string; work_category: WorkCategory }) => Promise<void>;
  onAddEarning: (payload: {
    source_id: string;
    gross_amount: string;
    deduction_amount: string;
  }) => Promise<void>;
  onAddExpense: (payload: {
    category: string;
    amount: string;
    expense_type: ExpenseType;
  }) => Promise<void>;
  onPreviewCsv: (sourceId: string, csvContent: string) => Promise<CsvImportPreviewResponse>;
  onCommitCsv: (sourceId: string, csvContent: string) => Promise<CsvImportCommitResponse>;
  onExtractDocument: (payload: DocumentExtractionRequest) => Promise<DocumentExtractionResponse>;
  onConfirmExtracted: (
    earnings: ProposedEarningEntry[],
    expenses: ProposedExpenseEntry[]
  ) => Promise<void>;
  onExportSummary: () => Promise<SummaryExportResponse>;
}

const EXPENSE_PRESETS: Array<{ label: string; category: string; type: ExpenseType }> = [
  { label: "⛽ Petrol / Fuel", category: "Fuel", type: "work_related" },
  { label: "🔧 Repair / Service", category: "Vehicle maintenance", type: "work_related" },
  { label: "📱 Mobile Data", category: "Mobile data", type: "work_related" },
  { label: "🍽️ Tea / Meals", category: "Food", type: "household" },
  { label: "🏠 Groceries", category: "Groceries", type: "household" },
];

const SAMPLE_CSV =
  "date,gross_amount,incentive_amount,tip_amount,deduction_amount,reference_id,notes\n" +
  "2026-12-11,880.00,90.00,30.00,44.00,QB-CSV-201,Evening rain shift\n" +
  "2026-12-12,760.00,50.00,20.00,38.00,QB-CSV-202,Lunch peak shift";

export function IncomeLedgerScreen({
  inboxToken, activitySelection, consents, onInboxPosted,
  sharedDocument, clearSharedDocument, sharedSms, clearSharedSms,
  sources,
  earnings,
  expenses,
  trends,
  summary,
  initialSubTab = "history",
  focusSection = "earning",
  language = "en",
  onAddSource,
  onAddEarning,
  onAddExpense,
  onPreviewCsv,
  onCommitCsv,
  onExtractDocument,
  onConfirmExtracted,
  onExportSummary,
}: Props) {
  const [subTab, setSubTab] = useState<"log" | "scan" | "csv" | "history" | "inbox">(initialSubTab);
  const [draft, setDraft] = useState<InboxSelection | null>(null);
  const t = getStrings(language).income;
  const [scanDocType, setScanDocType] = useState<DocumentType>("receipt");
  const [scanText, setScanText] = useState(
    "HPCL Petrol Station - Fuel Total ₹350.00 Date: 2026-12-13"
  );
  const [extractedDoc, setExtractedDoc] = useState<DocumentExtractionResponse | null>(null);
  const [scanError, setScanError] = useState<string | null>(null);
  const [selectedSourceId, setSelectedSourceId] = useState<string>(sources[0]?.id ?? "");
  const [showAddSource, setShowAddSource] = useState(false);
  const [newSourceName, setNewSourceName] = useState("");
  const [newSourceCat, setNewSourceCat] = useState<WorkCategory>("delivery");
  const [grossAmount, setGrossAmount] = useState("");
  const [deductionAmount, setDeductionAmount] = useState("0");
  const [expenseCategory, setExpenseCategory] = useState("Fuel");
  const [expenseAmount, setExpenseAmount] = useState("");
  const [expenseType, setExpenseType] = useState<ExpenseType>("work_related");
  const [csvText, setCsvText] = useState(SAMPLE_CSV);
  const [pickedFileName, setPickedFileName] = useState<string | null>(null);
  const [csvPreview, setCsvPreview] = useState<CsvImportPreviewResponse | null>(null);
  const [exportedSummary, setExportedSummary] = useState<SummaryExportResponse | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    setSubTab(initialSubTab);
  }, [initialSubTab]);

  useEffect(() => {
    if (sharedSms) setSubTab("inbox");
  }, [sharedSms]);

  const [scanFile, setScanFile] = useState<DocumentFile | null>(null);
  const [extracting, setExtracting] = useState(false);
  useEffect(() => {
    if (!sharedDocument) return;
    setSubTab("scan");
    setExtractedDoc(null);
    setScanError(null);
    setScanFile("file" in sharedDocument ? sharedDocument.file : null);
    setScanText("text" in sharedDocument ? sharedDocument.text : "");
    clearSharedDocument();
  }, [sharedDocument, clearSharedDocument]);

  const activeSourceId = selectedSourceId || sources[0]?.id || "";
  const sourceNameMap = Object.fromEntries(sources.map((s) => [s.id, s.source_name]));

  function prepareReview(selection: InboxSelection) {
    setStatusMessage(null);
    setDraft(selection);
    if (selection.source_id) setSelectedSourceId(selection.source_id);
    setSubTab("inbox");
  }

  function reviewDocument(doc: DocumentExtractionResponse) {
    if (!doc.document_id) return;
    const earning = doc.proposed_earnings[0];
    const expense = doc.proposed_expenses[0];
    if (earning) {
      prepareReview({
        kind: "document", document_id: doc.document_id, source_id: doc.settlement ? activeSourceId : earning.source_id || activeSourceId,
        amount: earning.gross_amount, occurred_at: earning.earned_at, tip_amount: earning.tip_amount,
        facts: doc.facts, confidence: doc.items[0].confidence_score.toFixed(2),
        incentive_amount: earning.incentive_amount, deduction_amount: earning.deduction_amount,
        settlement: doc.settlement ? {
          bonus_amount: doc.settlement.bonuses ?? "0.00",
          expected_payout: doc.settlement.expected_payout,
          expected_payout_at: doc.settlement.expected_payout_at,
        } : undefined,
      });
    } else if (expense) {
      const categories = ["Fuel", "Mobile data", "Food / Groceries", "Vehicle maintenance"];
      prepareReview({
        kind: "document", document_id: doc.document_id, amount: expense.amount,
        category: categories.includes(expense.category) ? expense.category : "Other Expense",
        occurred_at: expense.spent_at, expense_type: expense.expense_type,
        facts: doc.facts, confidence: doc.items[0].confidence_score.toFixed(2),
      });
    }
  }

  const handleSaveEarning = async () => {
    if (!activeSourceId || !grossAmount.trim()) return;
    await onAddEarning({
      source_id: activeSourceId,
      gross_amount: grossAmount.trim(),
      deduction_amount: deductionAmount.trim() || "0",
    });
    setGrossAmount("");
    setStatusMessage("Shift earning saved (labelled manual / self-reported).");
  };

  const handleSaveSource = async () => {
    if (!newSourceName.trim()) return;
    await onAddSource({
      source_name: newSourceName.trim(),
      work_category: newSourceCat,
    });
    setNewSourceName("");
    setShowAddSource(false);
    setStatusMessage("New income platform/source added.");
  };

  const handleSaveExpense = async () => {
    if (!expenseCategory.trim() || !expenseAmount.trim()) return;
    await onAddExpense({
      category: expenseCategory.trim(),
      amount: expenseAmount.trim(),
      expense_type: expenseType,
    });
    setExpenseAmount("");
    setStatusMessage(
      `Saved ${expenseCategory.trim()} under ${
        expenseType === "work_related" ? "Work Cost" : "Household"
      }.`
    );
  };

  const handlePreviewCsv = async () => {
    if (!activeSourceId || !csvText.trim()) return;
    const preview = await onPreviewCsv(activeSourceId, csvText);
    setCsvPreview(preview);
    setStatusMessage(
      `Preview ready: ${preview.ready_count} new, ${preview.duplicate_count} duplicate, ${preview.invalid_count} invalid.`
    );
  };

  const handleCommitCsv = async () => {
    if (!activeSourceId || !csvText.trim()) return;
    const res = await onCommitCsv(activeSourceId, csvText);
    setCsvPreview(null);
    setStatusMessage(
      `Imported ${res.imported_count} payout(s) (${res.skipped_duplicate_count} duplicates skipped).`
    );
  };

  const handlePickCsvFile = async () => {
    const result = await DocumentPicker.getDocumentAsync({
      type: ["text/csv", "text/comma-separated-values", "*/*"],
      copyToCacheDirectory: true,
    });
    if (result.canceled || !result.assets?.length) return;
    const asset = result.assets[0];
    let textContent = "";
    if (asset.file && typeof asset.file.text === "function") {
      textContent = await asset.file.text();
    } else if (asset.uri) {
      const resp = await fetch(asset.uri);
      textContent = await resp.text();
    }
    if (!textContent.trim()) return;
    setCsvText(textContent);
    setPickedFileName(asset.name || "selected.csv");
    setCsvPreview(null);
    if (activeSourceId) {
      const preview = await onPreviewCsv(activeSourceId, textContent);
      setCsvPreview(preview);
      setStatusMessage(
        `Loaded ${asset.name || "CSV"}: ${preview.ready_count} ready, ${preview.duplicate_count} duplicate.`
      );
    }
  };

  const handleGenerateExport = async () => {
    const res = await onExportSummary();
    setExportedSummary(res);
  };

  const handleShareExport = async () => {
    if (!exportedSummary) return;
    if (Platform.OS === "web" && typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(exportedSummary.plain_text_report);
      setStatusMessage("Earnings summary copied to clipboard.");
      return;
    }
    await Share.share({
      title: `ShiftShield Summary — ${exportedSummary.worker_name}`,
      message: exportedSummary.plain_text_report,
    });
  };

  const handleDownloadCsvSummary = () => {
    if (!exportedSummary) return;
    if (Platform.OS === "web" && typeof document !== "undefined") {
      const blob = new Blob([exportedSummary.csv_report], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "shiftshield-summary.csv";
      a.click();
      URL.revokeObjectURL(url);
      setStatusMessage("Downloaded shiftshield-summary.csv.");
    }
  };

  async function extract(payload: Omit<DocumentExtractionRequest, "documentType">) {
    setExtractedDoc(null);
    setScanError(null);
    setExtracting(true);
    try {
      setExtractedDoc(await onExtractDocument({ ...payload, documentType: scanDocType }));
      setScanFile(null);
    } catch (error) {
      setScanError(error instanceof Error ? error.message : "Document extraction failed");
    } finally {
      setExtracting(false);
    }
  }

  async function pickDocument() {
    try {
      const picked = await DocumentPicker.getDocumentAsync({ type: documentTypes, copyToCacheDirectory: true });
      if (picked.canceled) return;
      const asset = picked.assets[0];
      const mimeType = asset.mimeType || asset.file?.type || "";
      if (!documentTypes.includes(mimeType) || (asset.size ?? 0) > 4 * 1024 * 1024) {
        setScanError("Select a PDF, PNG, JPEG or WebP file up to 4 MiB.");
        return;
      }
      setScanFile({
        fileUri: asset.uri, fileName: asset.name, mimeType, webFile: asset.file, size: asset.size,
      });
      setExtractedDoc(null);
      setScanError(null);
    } catch {
      setScanError("Could not open the file picker.");
    }
  }

  const handleConfirmExtractedItems = async () => {
    if (!extractedDoc) return;
    await onConfirmExtracted(extractedDoc.proposed_earnings, extractedDoc.proposed_expenses);
    setExtractedDoc(null);
    setStatusMessage("Extracted transaction confirmed and saved to your ledger.");
  };

  const renderExpenseCard = () => (
    <SectionCard>
      <View style={styles.rowBetween}>
        <Text style={styles.sectionTitle}>{t.logCostTitle}</Text>
        <StatusPill
          label={expenseType === "work_related" ? t.workCostBadge : t.homeCostBadge}
          tone={expenseType === "work_related" ? "info" : "neutral"}
        />
      </View>
      <View style={styles.chipWrap}>
        {EXPENSE_PRESETS.map((preset) => (
          <QuickChip
            key={preset.label}
            label={preset.label}
            selected={expenseCategory === preset.category && expenseType === preset.type}
            onPress={() => {
              setExpenseCategory(preset.category);
              setExpenseType(preset.type);
            }}
          />
        ))}
      </View>
      <View style={styles.chipWrap}>
        <QuickChip
          label={t.workCost}
          selected={expenseType === "work_related"}
          onPress={() => setExpenseType("work_related")}
        />
        <QuickChip
          label={t.householdCost}
          selected={expenseType === "household"}
          onPress={() => setExpenseType("household")}
        />
      </View>
      <View style={styles.chipWrap}>
        {["50", "100", "200", "350", "500", "1000"].map((amt) => (
          <QuickChip
            key={amt}
            label={`₹${amt}`}
            selected={expenseAmount === amt}
            onPress={() => setExpenseAmount(amt)}
          />
        ))}
      </View>
      <PrimaryButton label={`${t.saveCostBtn} · ₹${expenseAmount}`} onPress={handleSaveExpense} tone="navy" />
    </SectionCard>
  );

  const renderEarningCard = () => (
    <SectionCard>
      <View style={styles.rowBetween}>
        <Text style={styles.sectionTitle}>{t.logShiftTitle}</Text>
        <StatusPill label={t.voiceOneTap} tone="neutral" />
      </View>
      <View style={styles.rowBetween}>
        <Text style={styles.helperText}>{t.pickPlatform}</Text>
        <Pressable onPress={() => setShowAddSource((p) => !p)}>
          <Text style={styles.addLink}>{showAddSource ? t.close : t.quickAddSource}</Text>
        </Pressable>
      </View>
      {showAddSource && (
        <View style={styles.inlineBox}>
          <Text style={styles.helperText}>Tap a platform preset to add it:</Text>
          <View style={styles.chipWrap}>
            {[
              { name: "Swiggy", cat: "delivery" as WorkCategory },
              { name: "Zomato", cat: "delivery" as WorkCategory },
              { name: "Uber", cat: "driver" as WorkCategory },
              { name: "Rapido", cat: "driver" as WorkCategory },
              { name: "Urban Company", cat: "home_service" as WorkCategory },
            ].map((p) => (
              <QuickChip
                key={p.name}
                label={p.name}
                selected={newSourceName === p.name}
                onPress={() => {
                  setNewSourceName(p.name);
                  setNewSourceCat(p.cat);
                }}
              />
            ))}
          </View>
          <PrimaryButton
            label={`Add ${newSourceName || "Selected Platform"}`}
            onPress={handleSaveSource}
            tone="navy"
          />
        </View>
      )}
      <View style={styles.chipWrap}>
        {sources.map((src) => (
          <QuickChip
            key={src.id}
            label={src.source_name}
            selected={activeSourceId === src.id}
            onPress={() => setSelectedSourceId(src.id)}
          />
        ))}
      </View>
      <Text style={styles.helperText}>{t.tapGrossHint}</Text>
      <View style={styles.chipWrap}>
        {["300", "500", "800", "900", "1200", "1500"].map((amt) => (
          <QuickChip
            key={amt}
            label={`₹${amt}`}
            selected={grossAmount === amt}
            onPress={() => setGrossAmount(amt)}
          />
        ))}
      </View>
      <View style={styles.chipWrap}>
        {["0", "30", "65", "120"].map((fee) => (
          <QuickChip
            key={fee}
            label={fee === "0" ? t.noFee : `${t.feePrefix}${fee}`}
            selected={deductionAmount === fee}
            onPress={() => setDeductionAmount(fee)}
          />
        ))}
      </View>
      <PrimaryButton
        label={`${t.saveEarningBtn} · ₹${grossAmount}`}
        onPress={handleSaveEarning}
        tone="primary"
      />
    </SectionCard>
  );

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <View style={styles.segmentBar}>
        {(
          [
            { key: "history", label: t.tabOverview },
            { key: "inbox", label: "Inbox" },
            { key: "log", label: t.tabPlatforms },
            { key: "scan", label: t.tabScan },
            { key: "csv", label: t.tabCsv },
          ] as const
        ).map((tab) => (
          <Pressable
            key={tab.key}
            style={[styles.segmentBtn, subTab === tab.key && styles.segmentActive]}
            onPress={() => { setSubTab(tab.key); setDraft(null); setStatusMessage(null); }}
          >
            <Text style={[styles.segmentText, subTab === tab.key && styles.segmentTextActive]}>
              {tab.label}
            </Text>
          </Pressable>
        ))}
      </View>

      {statusMessage && (
        <AnimatedEntrance key={statusMessage} delay={0} distance={8}>
          <View style={styles.toast}>
            <Text style={styles.toastText}>✓ {statusMessage}</Text>
          </View>
        </AnimatedEntrance>
      )}

      {subTab === "inbox" && (
        <InboxPanel
          key={activeSourceId}
          token={inboxToken} sources={sources} sourceId={activeSourceId} consents={consents}
          sharedSms={sharedSms} clearSharedSms={clearSharedSms}
          onSource={(id) => { setSelectedSourceId(id); setCsvPreview(null); setDraft(null); }}
          draft={draft} onClear={(sent) => {
            if (sent) { setCsvPreview(null); setExtractedDoc(null); }
            setDraft(null);
          }}
          onPosted={onInboxPosted}
        />
      )}

      {subTab === "log" && (
        <AnimatedEntrance key={`log-${focusSection}`} delay={20} distance={12}>
          <View style={{ gap: 12 }}>
            {focusSection === "expense" ? (
              <>
                {renderExpenseCard()}
                {renderEarningCard()}
              </>
            ) : (
              <>
                {renderEarningCard()}
                {renderExpenseCard()}
              </>
            )}
          </View>
        </AnimatedEntrance>
      )}

      {subTab === "scan" && (
        <AnimatedEntrance key="scan" delay={20} distance={12}>
          <SectionCard>
            <View style={styles.rowBetween}>
              <Text style={styles.sectionTitle}>{t.scanTitle}</Text>
              <StatusPill label={t.reviewRequired} tone="warning" />
            </View>
            <Text style={styles.helperText}>{t.scanHelper}</Text>

            <View style={styles.chipWrap}>
              {([
                ["receipt", t.expenseReceipt], ["earnings_screenshot", t.earningsScreenshot],
                ["settlement", "Delivery settlement"],
              ] as const).map(([kind, label]) => (
                <QuickChip key={kind} label={label} selected={scanDocType === kind} onPress={() => {
                  if (extracting) return;
                  setScanDocType(kind);
                  setExtractedDoc(null);
                }} />
              ))}
            </View>

            <TextInput multiline accessibilityLabel="Selected receipt text"
              placeholder="Paste the relevant receipt or settlement lines"
              style={styles.previewBox} editable={!extracting} maxLength={16384} value={scanText}
              onChangeText={value => { setScanText(value); setExtractedDoc(null); }} />
            <View style={styles.rowGap}>
              <PrimaryButton label="Choose image or PDF" disabled={extracting} onPress={pickDocument} />
              <PrimaryButton label={t.extractScore} disabled={extracting || !scanText.trim()}
                onPress={() => extract({ documentText: scanText.trim() })} />
            </View>
            {scanFile && (
              <View style={styles.previewBox}>
                <Text style={styles.ledgerTitle}>{scanFile.fileName}</Text>
                <Text style={styles.ledgerMeta}>
                  {scanFile.mimeType === "application/pdf"
                    ? "Extract text on the ShiftShield server."
                    : "Image OCR sends this selected image to the configured external provider. Remove private details before sharing."}
                </Text>
                <PrimaryButton disabled={extracting}
                  label={scanFile.mimeType === "application/pdf" ? "Extract PDF" : "Allow external OCR for this image"}
                  onPress={() => extract({ ...scanFile, allowExternalProcessing: scanFile.mimeType !== "application/pdf" })} />
                <PrimaryButton disabled={extracting} label="Discard selected file" onPress={() => setScanFile(null)} />
              </View>
            )}
            {extracting && <Text accessibilityLiveRegion="polite">Extracting document…</Text>}

            {scanError && (
              <View style={styles.scanErrorBox}>
                <Text style={styles.scanErrorText}>{scanError}</Text>
              </View>
            )}

            {extractedDoc && (
              <AnimatedEntrance delay={20} distance={10}>
                <View style={styles.previewBox}>
                  <View style={styles.rowBetween}>
                    <StatusPill
                      label={`PROVIDER: ${extractedDoc.extraction_provider.toUpperCase()}`}
                      tone="info"
                    />
                    <Text style={styles.ledgerMeta}>
                      Est. total: ₹{formatInr(extractedDoc.estimated_total_amount)}
                    </Text>
                  </View>

                  {extractedDoc.settlement && (
                    <>
                      {Object.entries(extractedDoc.settlement).map(([field, value]) => (
                        <Text key={field} style={styles.ledgerMeta}>
                          {field.replace(/_/g, " ")} · {value ?? "Missing"}
                        </Text>
                      ))}
                      <Text style={styles.ledgerTitle}>Delivery platform for review</Text>
                      <View style={styles.chipWrap}>
                        {sources.map(source => <QuickChip key={source.id} label={source.source_name}
                          selected={source.id === activeSourceId} onPress={() => setSelectedSourceId(source.id)} />)}
                      </View>
                    </>
                  )}
                  {extractedDoc.warnings.map(warning => <Text key={warning} style={styles.ledgerMeta}>{warning}</Text>)}
                  {extractedDoc.items.map((item, idx) => (
                    <View key={idx} style={styles.previewRow}>
                      <View style={styles.rowBetween}>
                        <Text style={styles.ledgerTitle}>
                          {item.earning
                            ? `Earning · ${item.earning.source_name} · ₹${formatInr(
                                item.earning.gross_amount
                              )}`
                            : item.expense
                              ? `Expense · ${item.expense.category} (${item.expense.expense_type}) · ₹${formatInr(
                                  item.expense.amount
                                )}`
                              : item.item_kind}
                        </Text>
                        <StatusPill
                          label={`${Math.round(item.confidence_score * 100)}% OF CHECKS`}
                          tone={item.confidence_score >= 0.8 ? "success" : "warning"}
                        />
                      </View>
                      {item.confidence_reasons.map((r, rIdx) => (
                        <Text key={rIdx} style={styles.ledgerMeta}>
                          • {r}
                        </Text>
                      ))}
                      {item.earning && (
                        <Text style={styles.ledgerMeta}>
                          Earned {item.earning.earned_at.slice(0, 10)} · Incentives ₹{item.earning.incentive_amount}
                          {" · "}Tips ₹{item.earning.tip_amount} · Deductions ₹{item.earning.deduction_amount}
                        </Text>
                      )}
                      {item.expense && <Text style={styles.ledgerMeta}>Spent {item.expense.spent_at.slice(0, 10)}</Text>}
                      {item.potential_duplicate && (
                        <Text style={styles.scanErrorText}>
                          ! Potential duplicate: {item.duplicate_reason}
                        </Text>
                      )}
                    </View>
                  ))}

                  {extractedDoc.document_id && extractedDoc.items.length === 1 && (!extractedDoc.settlement || !!activeSourceId) && (
                    <PrimaryButton label="Review in inbox" onPress={() => reviewDocument(extractedDoc)} />
                  )}
                  {!extractedDoc.settlement && extractedDoc.items.length > 0
                    && extractedDoc.items.every(item => item.confidence_score >= 0.8
                      && !item.earning?.is_ambiguous && !item.expense?.is_ambiguous) && (
                    <PrimaryButton
                      label="Confirm & Save Extracted Entry"
                      onPress={handleConfirmExtractedItems}
                      tone="success"
                    />
                  )}
                </View>
              </AnimatedEntrance>
            )}
          </SectionCard>
        </AnimatedEntrance>
      )}

      {subTab === "csv" && (
        <AnimatedEntrance key="csv" delay={20} distance={12}>
          <SectionCard>
            <View style={styles.rowBetween}>
              <Text style={styles.sectionTitle}>{t.csvTitle}</Text>
              <StatusPill label={t.dedupEnabled} tone="success" />
            </View>
            <Text style={styles.helperText}>
              Target source:{" "}
              <Text style={{ fontWeight: "700", color: colors.text }}>
                {sourceNameMap[activeSourceId] || "Select source"}
              </Text>
              . Re-importing the same file skips duplicates automatically.
            </Text>
            <View style={styles.chipWrap}>
              {sources.map((src) => (
                <QuickChip
                  key={src.id}
                  label={src.source_name}
                  selected={activeSourceId === src.id}
                  onPress={() => {
                    setSelectedSourceId(src.id);
                    setCsvPreview(null);
                  }}
                />
              ))}
            </View>
            <View style={styles.previewBox}>
              <Text style={styles.ledgerMeta} numberOfLines={4}>
                {csvText}
              </Text>
            </View>
            <View style={styles.rowGap}>
              <View style={{ flex: 1 }}>
                <SpringPressable style={styles.outlineBtn} onPress={handlePickCsvFile}>
                  <Text style={styles.outlineBtnText}>{t.pickCsv}</Text>
                </SpringPressable>
              </View>
              <View style={{ flex: 1 }}>
                <SpringPressable
                  style={styles.outlineBtn}
                  onPress={() => {
                    setCsvText(SAMPLE_CSV);
                    setPickedFileName("ravi_quickbite_sample.csv");
                    setCsvPreview(null);
                  }}
                >
                  <Text style={styles.outlineBtnText}>{t.loadSample}</Text>
                </SpringPressable>
              </View>
            </View>
            {pickedFileName && (
              <Text style={styles.helperText}>{pickedFileName}</Text>
            )}
            <PrimaryButton label={t.previewCsv} onPress={handlePreviewCsv} tone="navy" />

            {csvPreview && (
              <AnimatedEntrance delay={20} distance={10}>
                <View style={styles.previewBox}>
                  <View style={styles.rowWrap}>
                    <StatusPill label={`${csvPreview.ready_count} READY`} tone="success" />
                    <StatusPill label={`${csvPreview.duplicate_count} DUPLICATE`} tone="warning" />
                    <StatusPill label={`${csvPreview.invalid_count} INVALID`} tone="danger" />
                  </View>
                  {csvPreview.rows.map((r) => (
                    <View key={r.row_number} style={styles.previewRow}>
                      <Text style={styles.previewLine}>
                        Row {r.row_number}: {r.status.toUpperCase()}{" "}
                        {r.gross_amount ? `· ₹${formatInr(r.gross_amount)}` : ""}
                        {r.reason ? ` (${r.reason})` : ""}
                      </Text>
                    </View>
                  ))}
                  {(csvPreview.ready_count > 0 || !!csvPreview.review_count) && csvPreview.total_rows <= 100 && (
                    <PrimaryButton label={csvPreview.review_count ? "Compare possible duplicates in inbox" : "Review ready rows in inbox"} onPress={() => prepareReview({
                      kind: "csv", source_id: activeSourceId, csv_content: csvText,
                    })} />
                  )}
                  {csvPreview.ready_count > 0 && !csvPreview.review_count && (
                    <PrimaryButton
                      label={`Confirm & Import ${csvPreview.ready_count} Record(s)`}
                      onPress={handleCommitCsv}
                      tone="success"
                    />
                  )}
                </View>
              </AnimatedEntrance>
            )}
          </SectionCard>
        </AnimatedEntrance>
      )}

      {subTab === "history" && (
        <AnimatedEntrance key="history" delay={20} distance={12}>
          <View style={{ gap: 12 }}>
            <ProfitabilityPanel token={inboxToken} sources={sources} />
            <SettlementPanel token={inboxToken} onPosted={onInboxPosted} />
            <ActivityDrilldown token={inboxToken} initialFilter={activitySelection} onPosted={onInboxPosted} />
            {summary && (
              <SectionCard>
                <View style={styles.rowBetween}>
                  <Text style={styles.ledgerMeta}>{t.totalEarnings} ({t.gross})</Text>
                  <StatusPill label={t.tabOverview.toUpperCase()} tone="info" />
                </View>
                <CountUpAmount value={summary.gross_recorded_income} style={styles.totalEarnBig} />
                <Text style={[styles.ledgerMeta, { marginBottom: 4 }]}>
                  {Number(summary.platform_deductions) > 0
                    ? t.deductions + " −₹" + formatInr(summary.platform_deductions)
                    : "Platform deductions unrecorded"} ·{" "}
                  {Number(summary.recorded_work_expenses) > 0
                    ? t.workCosts + " −₹" + formatInr(summary.recorded_work_expenses)
                    : "Work expenses unknown"} ·{" "}
                  Net after recorded costs ₹{formatInr(summary.net_work_earnings)}
                </Text>
                {trends && trends.points.length > 0 && (
                  <WeeklyBarChart
                    items={trends.points.slice(-7).map((pt) => ({
                      label: pt.label.slice(0, 5),
                      value: parseFloat(pt.gross_recorded_income) || 0,
                    }))}
                  />
                )}
                {summary.source_breakdown.length > 0 && (
                  <View style={styles.bySourceWrap}>
                    <Text style={styles.sectionTitle}>{t.bySource}</Text>
                    {summary.source_breakdown.map((sb) => {
                      const grossTotal = parseFloat(summary.gross_recorded_income) || 1;
                      const sharePct = Math.round(
                        ((parseFloat(sb.gross_recorded_income) || 0) / grossTotal) * 100
                      );
                      return (
                        <View key={sb.source_id} style={styles.sourceShareRow}>
                          <View style={styles.sourceAvatar}>
                            <Text style={styles.sourceAvatarText}>
                              {sb.source_name.slice(0, 2).toUpperCase()}
                            </Text>
                          </View>
                          <Text style={styles.ledgerTitle}>{sb.source_name}</Text>
                          <View style={{ flex: 1 }} />
                          <Text style={styles.sourceShareAmt}>
                            ₹{formatInr(sb.gross_recorded_income)}
                          </Text>
                          <View style={styles.shareBadge}>
                            <Text style={styles.shareBadgeText}>{sharePct}%</Text>
                          </View>
                        </View>
                      );
                    })}
                  </View>
                )}
              </SectionCard>
            )}

            <SectionCard>
              <View style={styles.rowBetween}>
                <Text style={styles.sectionTitle}>Shareable Income Summary</Text>
                <StatusPill label="PROVENANCE TAGGED" tone="info" />
              </View>
              <Text style={styles.helperText}>
                Generate a clear summary showing gross payouts, work costs, net earnings, and
                whether entries are self-reported or imported.
              </Text>
              <PrimaryButton
                label="Generate Earnings & Cost Summary"
                onPress={handleGenerateExport}
                tone="primary"
              />
              {exportedSummary && (
                <View style={styles.previewBox}>
                  <Text style={styles.exportText}>{exportedSummary.plain_text_report}</Text>
                  <View style={styles.rowGap}>
                    <View style={{ flex: 1 }}>
                      <SpringPressable style={styles.outlineBtn} onPress={handleShareExport}>
                        <Text style={styles.outlineBtnText}>
                          {Platform.OS === "web" ? "Copy Summary" : "Share Summary"}
                        </Text>
                      </SpringPressable>
                    </View>
                    {Platform.OS === "web" && (
                      <View style={{ flex: 1 }}>
                        <SpringPressable
                          style={styles.outlineBtn}
                          onPress={handleDownloadCsvSummary}
                        >
                          <Text style={styles.outlineBtnText}>Download .CSV</Text>
                        </SpringPressable>
                      </View>
                    )}
                  </View>
                </View>
              )}
            </SectionCard>

            <PassportPanel token={inboxToken} />

            <LedgerEvidence token={inboxToken} onPosted={onInboxPosted} />

            <SectionCard>
              <Text style={styles.sectionTitle}>{t.recentShifts} ({earnings.length})</Text>
              {earnings.map((e) => (
                <View key={e.id} style={styles.ledgerRow}>
                  <View style={{ flex: 1, gap: 2 }}>
                    <Text style={styles.ledgerTitle}>
                      {sourceNameMap[e.source_id] || "Platform"} · ₹{formatInr(e.gross_amount)}
                    </Text>
                    <Text style={styles.ledgerMeta}>
                      +₹{formatInr(e.incentive_amount)} bonus · +₹{formatInr(e.tip_amount)} tip · -₹
                      {formatInr(e.deduction_amount)} fees
                    </Text>
                  </View>
                  <StatusPill
                    label={e.data_provenance === "partner_verified" ? "RECORDED" : e.data_provenance.toUpperCase()}
                    tone={e.data_provenance === "imported" ? "info" : "neutral"}
                  />
                </View>
              ))}
            </SectionCard>

            <SectionCard>
              <Text style={styles.sectionTitle}>Recorded Expenses ({expenses.length})</Text>
              {expenses.map((exp) => (
                <View key={exp.id} style={styles.ledgerRow}>
                  <View style={{ flex: 1, gap: 2 }}>
                    <Text style={styles.ledgerTitle}>
                      {exp.category} — ₹{formatInr(exp.amount)}
                    </Text>
                    {exp.description && <Text style={styles.ledgerMeta}>{exp.description}</Text>}
                  </View>
                  <StatusPill
                    label={exp.expense_type === "work_related" ? "WORK COST" : "HOUSEHOLD"}
                    tone={exp.expense_type === "work_related" ? "info" : "warning"}
                  />
                </View>
              ))}
            </SectionCard>
          </View>
        </AnimatedEntrance>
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
  toast: {
    backgroundColor: colors.emeraldBg,
    borderColor: colors.emeraldBorder,
    borderWidth: 1,
    borderRadius: radii.md,
    padding: 10,
  },
  toastText: { color: colors.emerald, fontSize: 13, fontWeight: "700" },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  rowGap: { flexDirection: "row", gap: 8 },
  rowWrap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  sectionTitle: { fontSize: 15, fontWeight: "800", color: colors.text },
  helperText: { fontSize: 12, color: colors.textSecondary },
  chipWrap: { flexDirection: "row", flexWrap: "wrap", gap: 7 },
  input: {
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radii.md,
    paddingHorizontal: 12,
    paddingVertical: 11,
    fontSize: 14,
    color: colors.text,
    backgroundColor: colors.white,
  },
  multiline: { minHeight: 90, textAlignVertical: "top" },
  outlineBtn: {
    borderWidth: 1,
    borderColor: colors.primary,
    borderRadius: radii.md,
    paddingVertical: 11,
    alignItems: "center",
  },
  outlineBtnText: { color: colors.primary, fontSize: 13, fontWeight: "700" },
  previewBox: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.md,
    padding: 12,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    gap: 8,
  },
  previewRow: { borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 6 },
  previewLine: { fontSize: 12, color: colors.text },
  ledgerRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: "#F1F5F9",
    gap: 8,
  },
  ledgerTitle: { fontSize: 14, fontWeight: "700", color: colors.text },
  ledgerMeta: { fontSize: 12, color: colors.textMuted },
  addLink: { fontSize: 12, fontWeight: "800", color: colors.primary },
  inlineBox: {
    backgroundColor: colors.surfaceMuted,
    borderRadius: radii.md,
    padding: 10,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    gap: 8,
  },
  exportText: { fontSize: 12, color: colors.text, lineHeight: 18 },
  scanErrorBox: {
    backgroundColor: colors.coralBg,
    borderColor: colors.coralBorder,
    borderWidth: 1,
    borderRadius: radii.sm,
    padding: 9,
  },
  scanErrorText: { fontSize: 12, fontWeight: "700", color: colors.coral },
  totalEarnBig: { fontSize: 30, fontWeight: "900", color: colors.navy },
  bySourceWrap: { gap: 8, paddingTop: 10, borderTopWidth: 1, borderTopColor: colors.border },
  sourceShareRow: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 4 },
  sourceAvatar: {
    width: 32,
    height: 32,
    borderRadius: 99,
    backgroundColor: colors.primaryLight,
    alignItems: "center",
    justifyContent: "center",
  },
  sourceAvatarText: { fontSize: 11, fontWeight: "900", color: colors.navy },
  sourceShareAmt: { fontSize: 14, fontWeight: "800", color: colors.navy },
  shareBadge: {
    backgroundColor: "#E0F2FE",
    borderRadius: radii.pill,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  shareBadgeText: { fontSize: 11, fontWeight: "800", color: colors.primary },
});
