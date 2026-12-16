"""LangGraph supervisor and typed deterministic financial copilot tools (Section 10 & 24).

All numeric outputs come strictly from deterministic Python calculation services.
Write/ledger entries proposed from text or voice always require explicit user confirmation.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import re
from typing import TypedDict
import uuid

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.tables import Earning, Expense, IncomeSource, Obligation, SavingsGoal, Worker
from app.schemas.common import ExpenseType
from app.schemas.copilot import (
    CopilotConfirmEntriesRequest,
    CopilotConfirmEntriesResponse,
    CopilotIntent,
    CopilotQueryRequest,
    CopilotQueryResponse,
    ProposedEarningEntry,
    ProposedExpenseEntry,
    ToolExecutionTrace,
)
from app.schemas.intelligence import DigitalTwinRequest, WhatIfScenarioRequest
from app.services.audit import record_audit_event
from app.services.ledger import claim_operation, post_records
from app.services.digital_twin import TwinEarningPoint, TwinExpensePoint, simulate_digital_twin
from app.services.financial_engine import (
    DetailedObligationInput,
    EarningRecordInput,
    ExpenseRecordInput,
    ObligationInput,
    ReserveInput,
    calculate_net_earnings_summary,
    calculate_safe_to_spend,
    quantize_money,
)
from app.services.income_shock import (
    DailyEarningPoint,
    ShockObligationPoint,
    evaluate_income_shock,
)
from app.mcp.copilot_adapter import CopilotMCPAdapter
from app.services.llm_adapter import call_llm_json, resolve_active_llm_provider
from app.services.multilingual_journeys import (
    EXTRA_HI_MARKERS,
    EXTRA_KN_MARKERS,
    EXTRA_ML_MARKERS,
    detect_multilingual_journey,
    execute_multilingual_journey,
)
from app.services.proactive_briefing import generate_daily_briefing
from app.services.scamshield import analyze_suspicious_message
from app.services.scenarios import run_what_if_calculation
from app.services.trust_bundle import build_gig_worker_bfsi_bundle


class CopilotState(TypedDict):
    worker_id: str
    message: str
    language: str
    available_cash: str | None
    expected_income: str | None
    intent: str
    extracted_params: dict
    tool_traces: list[dict]
    supporting_figures: dict[str, str]
    proposed_earnings: list[dict]
    proposed_expenses: list[dict]
    requires_confirmation: bool
    assumptions: list[str]
    warnings: list[str]
    data_provenance_notes: list[str]
    reply_text: str
    llm_provider_used: str
    ui_action: dict | None
    evidence_references: list[str]
    clarification_needed: bool


_KANNADA_MARKERS = ("nanna", "aagide", "tingalu", "madoke", "agutta", "kadime", "kannada", "eshtu", "beku") + EXTRA_KN_MARKERS
_HINDI_MARKERS = ("mera", "kitna", "kamai", "kharcha", "mahine", "kiraya", "hindi", "paise") + EXTRA_HI_MARKERS
_MALAYALAM_MARKERS = ("ente", "ethra", "varumanam", "chilavu", "malayalam") + EXTRA_ML_MARKERS


def detect_language(text: str, explicit_language: str | None, fallback_language: str) -> str:
    """Detect user language from script or common Romanized markers."""
    if explicit_language:
        return explicit_language.strip().lower()
    lowered = text.lower()
    if any("\u0c80" <= ch <= "\u0cff" for ch in text) or any(m in lowered for m in _KANNADA_MARKERS):
        return "kn"
    if any("\u0900" <= ch <= "\u097f" for ch in text) or any(m in lowered for m in _HINDI_MARKERS):
        return "hi"
    if any("\u0d00" <= ch <= "\u0d7f" for ch in text) or any(m in lowered for m in _MALAYALAM_MARKERS):
        return "ml"
    return fallback_language or "en"


def _extract_amounts_with_context(text: str) -> list[tuple[Decimal, str]]:
    """Extract numeric money amounts paired with nearby phrase context."""
    results: list[tuple[Decimal, str]] = []
    clauses = re.split(r"[,;\n]+|\b(?:and|aur|mattu)\b|और|ಮತ್ತು", text, flags=re.IGNORECASE)
    for clause in clauses:
        matches = re.findall(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)\s*(?!%)", clause, flags=re.IGNORECASE)
        for num_str in matches:
            val = Decimal(num_str)
            if val > Decimal("0"):
                results.append((quantize_money(val), clause.strip()))
    return results


def _classify_intent(text: str) -> tuple[CopilotIntent, dict]:
    lowered = text.lower().strip()
    clean_words = re.sub(r"[^\w\s]", "", lowered).strip()
    params: dict = {}

    # 1. Voice confirm / cancel pending entries or proposals
    if (
        clean_words
        in {
            "confirm",
            "yes",
            "yes please",
            "yes confirm",
            "yes save",
            "yes save it",
            "confirm it",
            "confirm and save",
            "save it",
            "save this",
            "save",
            "save entry",
            "save entries",
            "save bill",
            "save goal",
            "please save",
            "ok",
            "okay",
            "ok save",
            "okay save",
            "sure",
            "yep",
            "yeah",
            "do it",
            "haan",
            "haan save",
            "haan ji",
            "theek hai",
            "kar do",
            "save karo",
            "howdu",
            "howdu save madi",
            "save madi",
            "sari",
            "athe",
            "save cheyyu",
        }
        or re.match(
            r"^(?:yes|yeah|ok|okay|sure|haan|howdu|athe)\b.*\b(?:confirm|save|please|it|this)\b",
            clean_words,
        )
        or re.match(
            r"^(?:yes,?\s+)?(?:please\s+)?(?:confirm|save)\s+(?:the\s+)?(?:entries|entry|bill|goal|this|it)\b",
            clean_words,
        )
        or any(
            k in text
            for k in ("ಹೌದು", "ಸೇವ್ ಮಾಡಿ", "ಸರಿ ಸೇವ್", "हाँ", "सेव कर", "ठीक है", "അതെ", "സേവ് ചെയ്യൂ")
        )
    ):
        params["ui_action"] = {"type": "confirm_pending"}
        return CopilotIntent.VOICE_ACTION, params

    if clean_words in {
        "cancel",
        "no",
        "nope",
        "skip",
        "discard",
        "don't save",
        "dont save",
        "cancel it",
        "beda",
        "nahi",
        "venda",
        "stop",
    } or any(k in text for k in ("ಬೇಡ", "ರದ್ದು", "नहीं", "रद्द", "വേണ്ട", "റദ്ദാക്കൂ")):
        params["ui_action"] = {"type": "cancel_pending"}
        return CopilotIntent.VOICE_ACTION, params

    # 2. Switch language by voice
    lang_map = {
        "kannada": "kn",
        "hindi": "hi",
        "malayalam": "ml",
        "english": "en",
    }
    if any(k in lowered for k in ("switch language", "change language", "speak in", "talk in", "reply in", "nalli matadi", "mein bolo")):
        for name, code in lang_map.items():
            if name in lowered:
                params["ui_action"] = {"type": "switch_language", "language": code}
                return CopilotIntent.VOICE_ACTION, params

    # 3. Switch demo worker profile by voice
    if any(k in lowered for k in ("switch profile", "switch to ", "change profile", "open profile for")):
        for pname in ("ravi", "meera", "arjun"):
            if pname in lowered:
                params["ui_action"] = {"type": "switch_profile", "profile_query": pname}
                return CopilotIntent.VOICE_ACTION, params

    # 4. Propose adding an obligation / bill or emergency reserve goal by voice
    if any(k in lowered for k in ("add bill", "new bill", "add obligation", "add rent", "add emi", "remind bill")):
        amt_m = re.search(r"(?:₹|rs\.?|inr)?\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", lowered)
        if amt_m:
            amt = str(quantize_money(Decimal(amt_m.group(1).replace(",", ""))))
            due_m = re.search(r"in\s+(\d+)\s*days?", lowered)
            due_days = int(due_m.group(1)) if due_m else 7
            category = "rent" if "rent" in lowered else ("emi" if "emi" in lowered else ("utility" if any(u in lowered for u in ("electric", "bill", "water", "recharge")) else "other"))
            title = "Rent" if category == "rent" else ("EMI" if category == "emi" else "Scheduled Bill")
            params["ui_action"] = {
                "type": "propose_obligation",
                "title": title,
                "category": category,
                "amount": amt,
                "due_days": due_days,
                "is_essential": True,
            }
            return CopilotIntent.VOICE_ACTION, params

    if any(k in lowered for k in ("set reserve", "emergency goal", "emergency reserve", "savings goal", "add reserve", "save goal")):
        amt_m = re.search(r"(?:₹|rs\.?|inr)?\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", lowered)
        if amt_m:
            amt = str(quantize_money(Decimal(amt_m.group(1).replace(",", ""))))
            params["ui_action"] = {
                "type": "propose_reserve",
                "goal_name": "Emergency Buffer",
                "target_amount": amt,
            }
            return CopilotIntent.VOICE_ACTION, params

    # 4a. Phase 24 multilingual complete journeys & ambiguity clarification
    explicit_grievance_action = any(k in lowered for k in ("file ", "complain", "complaint", "report fraud", "grievance"))
    j_match = detect_multilingual_journey(text)
    if j_match.journey and not explicit_grievance_action:
        params["multilingual_journey"] = {
            "journey": j_match.journey,
            "confidence": str(j_match.confidence),
            "clarification_reason": j_match.clarification_reason,
            "candidate_amounts": j_match.candidate_amounts,
            "candidate_dates": j_match.candidate_dates,
        }
        return CopilotIntent.GENERAL_HELP, params

    # 4b. Propose filing a grievance / payout dispute by voice
    if any(k in lowered for k in ("grievance", "dispute", "complaint", "complain", "report fraud", "missing payout", "delayed payout")):
        amt_m = re.search(r"(?:₹|rs\.?|inr)?\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", lowered)
        amt = str(quantize_money(Decimal(amt_m.group(1).replace(",", "")))) if amt_m else None
        category = (
            "scam_report"
            if any(w in lowered for w in ("scam", "fraud", "upi", "otp"))
            else ("fee_dispute" if "fee" in lowered else "payout_delay")
        )
        subject = (
            "Fraud / Scam Call Report"
            if category == "scam_report"
            else ("Platform Fee Dispute" if category == "fee_dispute" else "Delayed / Missing Payout Dispute")
        )
        params["ui_action"] = {
            "type": "propose_grievance",
            "category": category,
            "subject": subject,
            "description": text.strip()[:400],
            "disputed_amount": amt,
        }
        return CopilotIntent.GRIEVANCE_ACTION, params

    # 4c. 4-Pillar Gig Worker BFSI Bundle query
    if any(k in lowered for k in ("bfsi", "credit readiness", "insurance", "shock protection", "bundle", "trust score")):
        return CopilotIntent.BFSI_BUNDLE, params

    # 5. Voice navigation commands across all screens & sub-tabs
    nav_triggers = ("open ", "go to ", "show me ", "navigate to ", "switch tab ", "take me to ")
    if any(lowered.startswith(t) or f" {t}" in lowered for t in nav_triggers):
        if any(k in lowered for k in ("digital twin", "twin", "30 day", "30-day")):
            params["ui_action"] = {"type": "navigate", "tab": "Plan", "sub_tab": "twin"}
            return CopilotIntent.VOICE_ACTION, params
        if any(k in lowered for k in ("what if", "what-if", "simulator")):
            params["ui_action"] = {"type": "navigate", "tab": "Plan", "sub_tab": "whatif"}
            return CopilotIntent.VOICE_ACTION, params
        if any(k in lowered for k in ("bills", "obligations", "reserve")):
            params["ui_action"] = {"type": "navigate", "tab": "Plan", "sub_tab": "bills"}
            return CopilotIntent.VOICE_ACTION, params
        if any(k in lowered for k in ("safe to spend", "safe-to-spend", "plan")):
            params["ui_action"] = {"type": "navigate", "tab": "Plan", "sub_tab": "safe"}
            return CopilotIntent.VOICE_ACTION, params
        if any(k in lowered for k in ("scan", "receipt", "screenshot", "camera")):
            params["ui_action"] = {"type": "navigate", "tab": "Income", "sub_tab": "scan"}
            return CopilotIntent.VOICE_ACTION, params
        if "csv" in lowered or "import" in lowered:
            params["ui_action"] = {"type": "navigate", "tab": "Income", "sub_tab": "csv"}
            return CopilotIntent.VOICE_ACTION, params
        if any(k in lowered for k in ("history", "ledger", "overview", "total income", "total earning", "earnings summary")):
            params["ui_action"] = {"type": "navigate", "tab": "Income", "sub_tab": "history"}
            return CopilotIntent.VOICE_ACTION, params
        if "income" in lowered or "earning" in lowered or "expense" in lowered:
            params["ui_action"] = {"type": "navigate", "tab": "Income", "sub_tab": "log"}
            return CopilotIntent.VOICE_ACTION, params
        if "scam" in lowered:
            params["ui_action"] = {"type": "navigate", "tab": "Ask AI", "sub_tab": "scamshield"}
            return CopilotIntent.VOICE_ACTION, params
        if "ask ai" in lowered or "copilot" in lowered:
            params["ui_action"] = {"type": "navigate", "tab": "Ask AI", "sub_tab": "copilot"}
            return CopilotIntent.VOICE_ACTION, params
        if "profile" in lowered or "consent" in lowered or "audit" in lowered:
            params["ui_action"] = {"type": "navigate", "tab": "Profile"}
            return CopilotIntent.VOICE_ACTION, params
        if "home" in lowered or "dashboard" in lowered:
            params["ui_action"] = {"type": "navigate", "tab": "Home"}
            return CopilotIntent.VOICE_ACTION, params

    # 6. ScamShield check by voice
    if any(k in lowered for k in ("check scam", "is this a scam", "scam check", "scamshield", "suspicious message", "check this message")):
        return CopilotIntent.SCAM_CHECK, params

    # 7. Proactive Daily Briefing by voice
    if any(k in lowered for k in ("daily briefing", "morning briefing", "today briefing", "brief me", "proactive alert", "aaj ka briefing", "indina vishaya")):
        return CopilotIntent.DAILY_BRIEFING, params

    # 8. Digital Twin 30-day cashflow simulation by voice
    if any(
        k in lowered
        for k in ("digital twin", "30 day", "30-day", "petrol cost", "fuel cost increase", "fuel goes up", "fuel increases", "payout delay", "delay payment", "delayed payout", "don't work for", "not work for")
    ):
        pct_m = re.search(r"(\d+(?:\.\d{1,2})?)\s*%", lowered)
        if pct_m and any(f in lowered for f in ("petrol", "fuel", "diesel", "cng")):
            params["fuel_cost_change_pct"] = pct_m.group(1)
        days_m = re.search(r"(\d+)\s*days?", lowered)
        if days_m and any(w in lowered for w in ("off", "not work", "don't work", "rest")):
            params["days_off"] = int(days_m.group(1))
        elif days_m and "delay" in lowered:
            params["payout_delay_days"] = int(days_m.group(1))
        repair_m = re.search(r"(?:repair|expense|cost|delay(?:ed)?)\D{0,15}(\d+(?:,\d{3})*(?:\.\d{1,2})?)", lowered)
        if repair_m:
            amt_s = repair_m.group(1).replace(",", "")
            if "delay" in lowered:
                params["delayed_payout_amount"] = amt_s
            else:
                params["repair_expense"] = amt_s
        return CopilotIntent.DIGITAL_TWIN, params

    # Check percentage / what-if patterns
    pct_match = re.search(r"(\d+(?:\.\d{1,2})?)\s*%", lowered)
    if any(k in lowered for k in ("what if", "suppose", "if i earn", "if my income", "scenario", "days off", "repair")):
        if pct_match:
            params["income_drop_pct"] = pct_match.group(1)
        repair_match = re.search(r"(?:repair|expense|cost|spend)\D{0,15}(\d+(?:\.\d{1,2})?)", lowered)
        if repair_match and ("repair" in lowered or "unexpected" in lowered):
            params["unexpected_expense"] = repair_match.group(1)
        days_match = re.search(r"(\d+)\s*days?\s*off", lowered)
        if days_match:
            params["days_off"] = int(days_match.group(1))
        return CopilotIntent.WHAT_IF_SCENARIO, params

    # Check record-entry intent (English + Hindi/Hinglish + Kannada/Kanglish + Malayalam)
    has_earn_verb = any(
        k in lowered
        for k in (
            "i earned",
            "earned ",
            "i got ",
            "got ",
            "made ",
            "received ",
            "credited ",
            "completed ",
            "delivered ",
            "payout ",
            "kamaya",
            "kamai ",
            "mila ",
            "mile ",
            "dudidu",
            "sampadane",
            "bandide",
            "sikthu",
            "sikkide",
            "kitti",
        )
    ) or any(
        k in text
        for k in ("ಸಂಪಾದ", "ಸಿಕ್ಕಿದೆ", "ಬಂದಿದೆ", "ಕಳಿಸ", "कमाय", "मिले", "मिला", "കിട്ടി", "ലഭിച്ചു")
    )
    has_spend_verb = any(
        k in lowered
        for k in (
            "spent ",
            "spend ",
            "paid ",
            "bought ",
            "petrol",
            "diesel",
            "fuel",
            "lunch",
            "dinner",
            "breakfast",
            "groceries",
            "kharch",
            "bharaya",
            "kharchu",
            "kottidini",
            "hakidini",
            "chilavu",
        )
    ) or any(k in text for k in ("ಖರ್ಚು", "ಕೊಟ್ಟೆ", "ಹಾಕಿದೆ", "खर्च", "दिया", "ചെലവ്"))
    has_platform_hint = any(
        p in lowered
        for p in ("swiggy", "zomato", "uber", "ola", "rapido", "zepto", "blinkit", "porter", "quickbite", "cityride")
    )
    amounts = _extract_amounts_with_context(text)
    if (has_earn_verb or has_spend_verb or has_platform_hint) and amounts:
        return CopilotIntent.RECORD_ENTRY, params

    # Term explanation
    if any(k in lowered for k in ("explain ", "what is emi", "meaning of", "what does ")) and any(
        t in lowered for t in ("emi", "net", "safe-to-spend", "reserve", "deduction", "term")
    ):
        return CopilotIntent.EXPLAIN_TERM, params

    # Rent / affordability / safe-to-spend (including Kannada "rent pay madoke agutta")
    if any(
        k in lowered
        for k in ("afford", "safe to spend", "safe-to-spend", "pay rent", "rent pay", "madoke agutta", "emi due", "reserve")
    ):
        if any(k in lowered for k in ("kadime", "drop", "decreased", "fell")):
            params["also_check_shock"] = True
        return CopilotIntent.SAFE_TO_SPEND, params

    # Income shock / drop check
    if any(
        k in lowered
        for k in ("shock", "income drop", "dropped", "kadime", "lower than usual", "baseline", "decreased")
    ):
        return CopilotIntent.INCOME_SHOCK, params

    # Summary / fuel / expense / earnings query
    if any(
        k in lowered
        for k in ("how much", "earn", "income", "fuel", "petrol", "expense", "spent", "summary", "eshtu", "kitna")
    ):
        if any(k in lowered for k in ("fuel", "petrol", "diesel", "cng")):
            params["focus_category"] = "fuel"
        return CopilotIntent.INCOME_SUMMARY, params

    return CopilotIntent.GENERAL_HELP, params


def _load_worker_ledger(db: Session, worker_id: uuid.UUID):
    worker = db.scalar(select(Worker).where(Worker.id == worker_id))
    sources = db.scalars(select(IncomeSource).where(IncomeSource.worker_id == worker_id)).all()
    earnings = db.scalars(
        select(Earning)
        .options(selectinload(Earning.source))
        .where(Earning.worker_id == worker_id)
    ).all()
    expenses = db.scalars(select(Expense).where(Expense.worker_id == worker_id)).all()
    obligations = db.scalars(select(Obligation).where(Obligation.worker_id == worker_id)).all()
    reserves = db.scalars(select(SavingsGoal).where(SavingsGoal.worker_id == worker_id)).all()
    return worker, list(sources), list(earnings), list(expenses), list(obligations), list(reserves)


def run_copilot_query(
    db: Session,
    *,
    worker: Worker,
    request: CopilotQueryRequest,
) -> CopilotQueryResponse:
    """Compile and execute the LangGraph supervisor workflow for a worker query."""
    settings = get_settings()
    detected_lang = detect_language(request.message, request.language, worker.preferred_language)

    def intent_processor_node(state: CopilotState) -> dict:
        lowered = state["message"].lower()
        warnings = list(state["warnings"])
        if any(k in lowered for k in ("upi pin", "otp", "password", "transfer money", "send money", "withdraw")):
            warnings.append(
                "ShiftShield never requests UPI PINs, OTPs, or passwords, and never initiates money transfers."
            )

        # Deterministic intent check first; only call Gemini when helpful or on ambiguous/natural utterances
        intent, params = _classify_intent(state["message"])
        ui_action = params.get("ui_action")
        provider = resolve_active_llm_provider()
        if provider != "deterministic_fallback" and intent not in (
            CopilotIntent.VOICE_ACTION,
            CopilotIntent.GRIEVANCE_ACTION,
            CopilotIntent.BFSI_BUNDLE,
        ):
            llm_out, used = call_llm_json(
                system_prompt=(
                    "Classify the gig worker's voice/text command into JSON: "
                    "{intent: 'income_summary'|'safe_to_spend'|'income_shock'|'what_if_scenario'|'digital_twin'|'daily_briefing'|'scam_check'|'record_entry'|'explain_term'|'voice_action'|'general_help', "
                    "language: 'en'|'kn'|'hi'|'ml', income_drop_pct?: string, fuel_cost_change_pct?: string, days_off?: number, unexpected_expense?: string, repair_expense?: string}."
                ),
                user_prompt=state["message"],
            )
            if llm_out and llm_out.get("intent") in {e.value for e in CopilotIntent}:
                intent = CopilotIntent(llm_out["intent"])
                for k in (
                    "income_drop_pct",
                    "fuel_cost_change_pct",
                    "days_off",
                    "unexpected_expense",
                    "repair_expense",
                ):
                    if llm_out.get(k) is not None:
                        params[k] = llm_out[k]
                return {
                    "intent": intent.value,
                    "language": (
                        request.language.strip().lower()
                        if request.language
                        else (llm_out.get("language") or state["language"])
                    ),
                    "extracted_params": params,
                    "warnings": warnings,
                    "llm_provider_used": used,
                    "ui_action": ui_action,
                }

        return {
            "intent": intent.value,
            "extracted_params": params,
            "warnings": warnings,
            "llm_provider_used": "deterministic_fallback",
            "ui_action": ui_action,
        }

    def route_from_supervisor(state: CopilotState) -> str:
        if state["extracted_params"].get("multilingual_journey"):
            return "multilingual_journey"
        intent = state["intent"]
        if intent == CopilotIntent.RECORD_ENTRY.value:
            return "income_intelligence"
        if intent == CopilotIntent.INCOME_SUMMARY.value:
            return "income_intelligence"
        if intent == CopilotIntent.SAFE_TO_SPEND.value:
            return "financial_health"
        if intent == CopilotIntent.INCOME_SHOCK.value:
            return "income_shock"
        if intent == CopilotIntent.WHAT_IF_SCENARIO.value:
            return "scenario"
        if intent == CopilotIntent.DIGITAL_TWIN.value:
            return "digital_twin"
        if intent == CopilotIntent.DAILY_BRIEFING.value:
            return "daily_briefing"
        if intent == CopilotIntent.SCAM_CHECK.value:
            return "scam_check"
        if intent == CopilotIntent.BFSI_BUNDLE.value:
            return "bfsi_bundle"
        if intent == CopilotIntent.GRIEVANCE_ACTION.value:
            return "grievance_action"
        if intent == CopilotIntent.VOICE_ACTION.value:
            return "voice_action"
        if intent == CopilotIntent.EXPLAIN_TERM.value:
            return "term_explainer"
        return "general_help"

    def income_intelligence_node(state: CopilotState) -> dict:
        w_obj, sources, earnings, expenses, obligations, reserves = _load_worker_ledger(
            db, uuid.UUID(state["worker_id"])
        )
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        assumptions = list(state["assumptions"])
        warnings = list(state["warnings"])
        prov_notes = list(state["data_provenance_notes"])

        if state["intent"] == CopilotIntent.RECORD_ENTRY.value:
            now_utc = datetime.now(timezone.utc)
            proposed_earnings: list[dict] = []
            proposed_expenses: list[dict] = []
            clauses = re.split(r"[,;\n]+|\b(?:and|aur|mattu)\b|और|ಮತ್ತು", state["message"], flags=re.IGNORECASE)

            for clause in clauses:
                cl = clause.strip()
                cl_lower = cl.lower()
                matches = re.findall(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)", cl_lower)
                if not matches:
                    continue
                amount = quantize_money(Decimal(matches[0]))
                if amount <= Decimal("0.00"):
                    continue

                is_spend_clause = any(
                    k in cl_lower
                    for k in (
                        "spent",
                        "spend",
                        "paid ",
                        "bought ",
                        "petrol",
                        "fuel",
                        "diesel",
                        "cng",
                        "food",
                        "lunch",
                        "dinner",
                        "breakfast",
                        "tea",
                        "coffee",
                        "snacks",
                        "chai",
                        "groceries",
                        "milk",
                        "vegetables",
                        "ration",
                        "repair",
                        "service",
                        "maintenance",
                        "puncture",
                        "tyre",
                        "oil",
                        "toll",
                        "parking",
                        "helmet",
                        "raincoat",
                        "data",
                        "recharge",
                        "internet",
                        "wifi",
                        "rent",
                        "electricity",
                        "water",
                        "gas",
                        "medicine",
                        "doctor",
                        "hospital",
                        "kharch",
                        "bharaya",
                        "khana",
                        "kharchu",
                        "kottidini",
                        "hakidini",
                        "oota",
                        "tindi",
                        "chilavu",
                    )
                ) or any(k in cl for k in ("ಖರ್ಚು", "खर्च", "ചെലവ്"))
                is_earn_clause = (
                    any(
                        k in cl_lower
                        for k in (
                            "earn",
                            "income",
                            "received",
                            "payout",
                            "got ",
                            "made ",
                            "credited",
                            "delivered",
                            "completed",
                            "kamaya",
                            "kamai",
                            "mila",
                            "mile",
                            "dudidu",
                            "sampadane",
                            "bandide",
                            "sikthu",
                            "sikkide",
                            "kitti",
                            "swiggy",
                            "zomato",
                            "uber",
                            "ola",
                            "rapido",
                            "zepto",
                            "blinkit",
                            "porter",
                            "quickbite",
                            "cityride",
                            "delivery",
                        )
                    )
                    or any(
                        k in cl
                        for k in ("ಸಂಪಾದ", "ಸಿಕ್ಕಿದೆ", "ಬಂದಿದೆ", "ಕಳಿಸ", "कमाय", "मिले", "मिला", "കിട്ടി", "ലഭിച്ചു")
                    )
                )
                if is_earn_clause and not is_spend_clause:
                    matched_src = None
                    for s in sources:
                        if s.source_name.lower() in cl_lower or s.work_category.lower() in cl_lower:
                            matched_src = s
                            break
                    inferred_known_source = None
                    if matched_src is None:
                        known_platforms = [
                            ("swiggy", "Swiggy"),
                            ("zomato", "Zomato"),
                            ("uber", "Uber"),
                            ("ola", "Ola"),
                            ("rapido", "Rapido"),
                            ("zepto", "Zepto"),
                            ("blinkit", "Blinkit"),
                            ("porter", "Porter"),
                            ("urban company", "Urban Company"),
                            ("quickbite", "QuickBite Delivery"),
                            ("cityride", "CityRide Cabs"),
                        ]
                        for needle, display_name in known_platforms:
                            if needle in cl_lower:
                                inferred_known_source = display_name
                                break
                    is_ambig = matched_src is None and inferred_known_source is None
                    src_name = (
                        matched_src.source_name
                        if matched_src
                        else (inferred_known_source or "Unassigned Source")
                    )
                    proposed_earnings.append(
                        ProposedEarningEntry(
                            source_id=matched_src.id if matched_src else None,
                            source_name=src_name,
                            gross_amount=amount,
                            earned_at=now_utc,
                            notes=f"Extracted from message: {cl}",
                            is_ambiguous=is_ambig,
                            ambiguity_reason=(
                                "Multiple or unspecified income source; please select/confirm source."
                                if is_ambig
                                else None
                            ),
                        ).model_dump(mode="json")
                    )
                elif is_spend_clause:
                    item_rules: list[tuple[tuple[str, ...], str, str, ExpenseType]] = [
                        (("petrol",), "Fuel", "Petrol", ExpenseType.WORK_RELATED),
                        (("diesel",), "Fuel", "Diesel", ExpenseType.WORK_RELATED),
                        (("cng",), "Fuel", "CNG Fuel", ExpenseType.WORK_RELATED),
                        (("fuel",), "Fuel", "Fuel", ExpenseType.WORK_RELATED),
                        (("puncture",), "Vehicle Repair", "Tyre Puncture", ExpenseType.WORK_RELATED),
                        (("tyre",), "Vehicle Repair", "Tyre", ExpenseType.WORK_RELATED),
                        (("oil",), "Vehicle Repair", "Engine Oil", ExpenseType.WORK_RELATED),
                        (("repair", "service", "maintenance"), "Vehicle Repair", "Vehicle Repair", ExpenseType.WORK_RELATED),
                        (("toll",), "Tolls & Parking", "Toll", ExpenseType.WORK_RELATED),
                        (("parking",), "Tolls & Parking", "Parking", ExpenseType.WORK_RELATED),
                        (("helmet", "raincoat"), "Gear", "Safety Gear", ExpenseType.WORK_RELATED),
                        (("data", "recharge", "internet", "wifi"), "Mobile Data", "Mobile Data", ExpenseType.WORK_RELATED),
                        (("lunch",), "Lunch", "Lunch", ExpenseType.HOUSEHOLD),
                        (("dinner",), "Dinner", "Dinner", ExpenseType.HOUSEHOLD),
                        (("breakfast",), "Breakfast", "Breakfast", ExpenseType.HOUSEHOLD),
                        (("tea", "chai"), "Tea", "Tea", ExpenseType.HOUSEHOLD),
                        (("coffee",), "Coffee", "Coffee", ExpenseType.HOUSEHOLD),
                        (("snacks",), "Snacks", "Snacks", ExpenseType.HOUSEHOLD),
                        (("food", "khana", "oota", "tindi"), "Food", "Food", ExpenseType.HOUSEHOLD),
                        (("milk",), "Milk", "Milk", ExpenseType.HOUSEHOLD),
                        (("groceries", "vegetables", "ration"), "Groceries", "Groceries", ExpenseType.HOUSEHOLD),
                        (("rent",), "Rent", "Rent", ExpenseType.HOUSEHOLD),
                        (("electricity", "water", "gas"), "Utilities", "Utilities", ExpenseType.HOUSEHOLD),
                        (("medicine", "doctor", "hospital"), "Medical", "Medical", ExpenseType.HOUSEHOLD),
                    ]
                    cat = ""
                    item_label = ""
                    exp_type = ExpenseType.OTHER
                    ambig = False
                    reason: str | None = None
                    for keywords, rule_cat, rule_label, etype in item_rules:
                        if any(k in cl_lower for k in keywords):
                            cat = rule_cat
                            item_label = rule_label
                            exp_type = etype
                            break
                    if not cat:
                        phrase_m = re.search(
                            r"\b(?:for|on|towards|at)\s+([a-zA-Z][a-zA-Z0-9\s]{1,28})",
                            cl_lower,
                        )
                        if phrase_m:
                            extracted_item = re.sub(
                                r"\b(?:rupees|rs|inr|today|yesterday|now)\b",
                                "",
                                phrase_m.group(1),
                            ).strip(" .,!?")
                            if len(extracted_item) >= 2:
                                cat = extracted_item.title()
                                item_label = cat
                    if not cat:
                        cat = "Other"
                        item_label = "Other"
                        exp_type = ExpenseType.OTHER
                        ambig = True
                        reason = "Expense category/type (work vs household) was ambiguous; please verify."

                    type_note = (
                        "Work cost"
                        if exp_type == ExpenseType.WORK_RELATED
                        else ("Household" if exp_type == ExpenseType.HOUSEHOLD else "Expense")
                    )
                    proposed_expenses.append(
                        ProposedExpenseEntry(
                            category=cat,
                            amount=amount,
                            expense_type=exp_type,
                            spent_at=now_utc,
                            description=f"{item_label} ({type_note})",
                            is_ambiguous=ambig,
                            ambiguity_reason=reason,
                        ).model_dump(mode="json")
                    )

            earned_total = sum((Decimal(str(e["gross_amount"])) for e in proposed_earnings), Decimal("0.00"))
            work_exp_total = sum(
                (
                    Decimal(str(x["amount"]))
                    for x in proposed_expenses
                    if x["expense_type"] == ExpenseType.WORK_RELATED.value
                ),
                Decimal("0.00"),
            )
            household_exp_total = sum(
                (
                    Decimal(str(x["amount"]))
                    for x in proposed_expenses
                    if x["expense_type"] == ExpenseType.HOUSEHOLD.value
                ),
                Decimal("0.00"),
            )
            all_exp_total = sum((Decimal(str(x["amount"])) for x in proposed_expenses), Decimal("0.00"))

            figures["proposed_earned_total"] = f"{quantize_money(earned_total)} INR"
            figures["proposed_work_expenses_total"] = f"{quantize_money(work_exp_total)} INR"
            figures["proposed_household_expenses_total"] = f"{quantize_money(household_exp_total)} INR"
            figures["proposed_remaining_after_recorded_costs"] = f"{quantize_money(earned_total - all_exp_total)} INR"

            traces.append(
                ToolExecutionTrace(
                    tool_name="prepare_ledger_entry_proposal",
                    arguments={"message": state["message"]},
                    summary=f"Extracted {len(proposed_earnings)} earning(s) and {len(proposed_expenses)} expense(s) awaiting user confirmation.",
                ).model_dump()
            )
            assumptions.append("No entries have been saved yet; explicit confirmation is required before writing to the ledger.")
            prov_notes.append("Proposed entries will be stored with provenance='manual' once confirmed.")

            return {
                "proposed_earnings": proposed_earnings,
                "proposed_expenses": proposed_expenses,
                "requires_confirmation": bool(proposed_earnings or proposed_expenses),
                "tool_traces": traces,
                "supporting_figures": figures,
                "assumptions": assumptions,
                "warnings": warnings,
                "data_provenance_notes": prov_notes,
            }

        # INCOME_SUMMARY read-only query via constrained MCP adapter (Phase 23)
        adapter = CopilotMCPAdapter()
        net_res = adapter.invoke(
            db,
            w_obj,
            intent=CopilotIntent.INCOME_SUMMARY.value,
            tool_name="get_net_work_earnings",
            arguments={},
            raise_on_auth_error=False,
        )
        if not net_res.ok or net_res.data is None:
            warnings.append(
                net_res.error_message
                or "MCP tool failure while loading income summary; abstained from numeric estimate."
            )
            traces.append(
                ToolExecutionTrace(
                    tool_name="mcp:get_net_work_earnings",
                    arguments={},
                    summary="MCP tool failure; abstained without estimating amounts.",
                ).model_dump()
            )
            return {
                "tool_traces": traces,
                "supporting_figures": {},
                "assumptions": ["No amounts shown because verified MCP ledger retrieval failed."],
                "warnings": warnings,
                "data_provenance_notes": prov_notes,
                "evidence_references": [],
                "reply_text": "Could not verify your earnings from ShiftShield MCP right now, so no amounts were estimated.",
            }

        sdata = net_res.data
        curr = str(sdata.get("currency", "INR"))
        figures["gross_recorded_income"] = f"{sdata.get('gross_recorded_income', '0.00')} {curr}"
        figures["platform_deductions"] = f"{sdata.get('platform_deductions', '0.00')} {curr}"
        figures["recorded_work_expenses"] = f"{sdata.get('recorded_work_expenses', '0.00')} {curr}"
        figures["net_work_earnings"] = f"{sdata.get('net_work_earnings', '0.00')} {curr}"
        figures["recorded_household_expenses"] = f"{sdata.get('recorded_household_expenses', '0.00')} {curr}"

        ev_refs = list(state.get("evidence_references") or [])
        ev_refs.extend(net_res.evidence_references)

        traces.append(
            ToolExecutionTrace(
                tool_name="mcp:get_net_work_earnings",
                arguments={},
                summary=str(sdata.get("formula_explanation", "Calculated via MCP Finance server.")),
            ).model_dump()
        )
        assumptions.extend(sdata.get("assumptions") or [])
        warnings.extend(sdata.get("warnings") or [])

        if state["extracted_params"].get("focus_category") == "fuel":
            exp_res = adapter.invoke(
                db,
                w_obj,
                intent=CopilotIntent.INCOME_SUMMARY.value,
                tool_name="get_expense_breakdown",
                arguments={"start_date": "2020-01-01"},
                raise_on_auth_error=False,
            )
            if exp_res.ok and exp_res.data is not None:
                fuel_total = sum(
                    (
                        Decimal(str(cat_row.get("amount", "0.00")))
                        for cat_row in exp_res.data.get("categories", [])
                        if any(k in str(cat_row.get("category", "")).lower() for k in ("fuel", "petrol", "cng", "diesel"))
                    ),
                    Decimal("0.00"),
                )
                figures["fuel_expenses_total"] = f"{quantize_money(fuel_total)} {curr}"
                ev_refs.extend(exp_res.evidence_references)
                traces.append(
                    ToolExecutionTrace(
                        tool_name="mcp:get_expense_breakdown",
                        arguments={"start_date": "2020-01-01"},
                        summary=f"Fuel expense total computed via MCP: {figures['fuel_expenses_total']}",
                    ).model_dump()
                )
            else:
                warnings.append(exp_res.error_message or "Could not verify fuel expenses via MCP.")

        if any(k in state["message"].lower() for k in ("payout", "settlement", "pending", "due")):
            set_res = adapter.invoke(
                db,
                w_obj,
                intent=CopilotIntent.INCOME_SUMMARY.value,
                tool_name="get_pending_settlements",
                arguments={},
                raise_on_auth_error=False,
            )
            if set_res.ok and set_res.data is not None:
                srows = set_res.data.get("settlements", [])
                pending_s = [
                    r
                    for r in srows
                    if r.get("status") in ("pending", "partially_received", "overdue", "disputed")
                ]
                pend_tot = sum(
                    (Decimal(str(r.get("difference", "0.00"))) for r in pending_s),
                    Decimal("0.00"),
                )
                figures["pending_settlements_count"] = str(len(pending_s))
                figures["pending_settlements_total"] = f"{quantize_money(pend_tot)} {curr}"
                ev_refs.extend(set_res.evidence_references)
                traces.append(
                    ToolExecutionTrace(
                        tool_name="mcp:get_pending_settlements",
                        arguments={},
                        summary=f"Found {len(pending_s)} pending settlement(s) via MCP.",
                    ).model_dump()
                )

        prov_notes.append("Retrieved via constrained read-only Finance MCP server with deterministic Decimal totals.")

        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "assumptions": assumptions,
            "warnings": warnings,
            "data_provenance_notes": prov_notes,
            "evidence_references": list(dict.fromkeys(ev_refs)),
        }

    def financial_health_node(state: CopilotState) -> dict:
        w_obj, _sources, earnings, _expenses, obligations, reserves = _load_worker_ledger(
            db, uuid.UUID(state["worker_id"])
        )
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        assumptions = list(state["assumptions"])
        warnings = list(state["warnings"])
        prov_notes = list(state["data_provenance_notes"])

        # Optional shock check if user mentioned income decreased alongside rent/affordability
        if state["extracted_params"].get("also_check_shock"):
            shock = evaluate_income_shock(
                worker_id=w_obj.id,
                earnings=[
                    DailyEarningPoint(
                        earned_date=r.earned_at.date(),
                        net_of_deductions_amount=max(
                            Decimal("0.00"),
                            r.gross_amount + r.incentive_amount + r.tip_amount - r.deduction_amount,
                        ),
                        currency=r.currency,
                    )
                    for r in earnings
                ],
                obligations=[
                    ShockObligationPoint(
                        id=o.id,
                        title=o.title,
                        category=o.category,
                        amount=o.amount,
                        currency=o.currency,
                        due_date=o.due_date,
                        is_essential=o.is_essential,
                        status=o.status,
                    )
                    for o in obligations
                ],
                is_synthetic_profile=w_obj.is_synthetic,
            )
            traces.append(
                ToolExecutionTrace(
                    tool_name="run_income_shock_analysis",
                    arguments={"worker_id": str(w_obj.id)},
                    summary=f"Status: {shock.status}, change: {shock.percentage_change}%",
                ).model_dump()
            )
            if shock.percentage_change is not None:
                figures["income_change_pct"] = f"{shock.percentage_change}%"

        avail = Decimal(state["available_cash"]) if state["available_cash"] is not None else Decimal("0.00")
        exp_inc = Decimal(state["expected_income"]) if state["expected_income"] is not None else Decimal("0.00")

        if state["available_cash"] is None:
            warnings.append(
                "Available cash balance was not provided, so Safe-to-Spend used 0.00 INR opening cash; enter your current available cash in Plan for a tailored check."
            )

        sts = calculate_safe_to_spend(
            worker_id=w_obj.id,
            available_funds=avail,
            available_funds_provenance="user_entered" if state["available_cash"] is not None else "estimated",
            expected_income=exp_inc,
            expected_income_provenance="estimated",
            obligations=[
                DetailedObligationInput(
                    title=o.title,
                    category=o.category,
                    amount=o.amount,
                    currency=o.currency,
                    due_date=o.due_date,
                    is_essential=o.is_essential,
                    status=o.status,
                )
                for o in obligations
            ],
            reserves=[
                ReserveInput(target_amount=g.target_amount, currency=g.currency, goal_name=g.goal_name)
                for g in reserves
            ],
            period_days=14,
            is_synthetic_profile=w_obj.is_synthetic,
        )

        figures["available_funds"] = f"{sts.available_funds} {sts.currency}"
        figures["known_essential_obligations_14d"] = f"{sts.known_essential_expenses} {sts.currency}"
        figures["chosen_reserve"] = f"{sts.chosen_reserve} {sts.currency}"
        figures["estimated_safe_to_spend"] = f"{sts.estimated_safe_to_spend} {sts.currency}"
        if sts.is_shortfall:
            figures["estimated_shortfall"] = f"{sts.estimated_shortfall} {sts.currency}"

        traces.append(
            ToolExecutionTrace(
                tool_name="calculate_safe_to_spend",
                arguments={"period_days": 14, "available_funds": str(avail), "expected_income": str(exp_inc)},
                summary=sts.formula_explanation,
            ).model_dump()
        )
        assumptions.extend(sts.assumptions)
        warnings.extend(sts.warnings)
        prov_notes.append("Obligations and reserve targets are read from user-entered records.")

        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "assumptions": assumptions,
            "warnings": warnings,
            "data_provenance_notes": prov_notes,
        }

    def income_shock_node(state: CopilotState) -> dict:
        w_obj, _sources, earnings, _expenses, obligations, _reserves = _load_worker_ledger(
            db, uuid.UUID(state["worker_id"])
        )
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        assumptions = list(state["assumptions"])
        warnings = list(state["warnings"])
        prov_notes = list(state["data_provenance_notes"])

        shock = evaluate_income_shock(
            worker_id=w_obj.id,
            earnings=[
                DailyEarningPoint(
                    earned_date=r.earned_at.date(),
                    net_of_deductions_amount=max(
                        Decimal("0.00"),
                        r.gross_amount + r.incentive_amount + r.tip_amount - r.deduction_amount,
                    ),
                    currency=r.currency,
                )
                for r in earnings
            ],
            obligations=[
                ShockObligationPoint(
                    id=o.id,
                    title=o.title,
                    category=o.category,
                    amount=o.amount,
                    currency=o.currency,
                    due_date=o.due_date,
                    is_essential=o.is_essential,
                    status=o.status,
                )
                for o in obligations
            ],
            is_synthetic_profile=w_obj.is_synthetic,
        )

        figures["shock_status"] = shock.status
        if shock.baseline_daily_avg is not None:
            figures["baseline_daily_avg"] = f"{shock.baseline_daily_avg} {shock.currency}/day"
        if shock.recent_daily_avg is not None:
            figures["recent_daily_avg"] = f"{shock.recent_daily_avg} {shock.currency}/day"
        if shock.percentage_change is not None:
            figures["percentage_change"] = f"{shock.percentage_change}%"
        figures["upcoming_essential_total_14d"] = f"{shock.upcoming_essential_total} {shock.currency}"

        traces.append(
            ToolExecutionTrace(
                tool_name="run_income_shock_analysis",
                arguments={"worker_id": str(w_obj.id)},
                summary=shock.explanation,
            ).model_dump()
        )
        assumptions.extend(shock.assumptions)
        prov_notes.append("Baseline comparison uses recorded ledger entries only.")

        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "assumptions": assumptions,
            "warnings": warnings,
            "data_provenance_notes": prov_notes,
        }

    def scenario_node(state: CopilotState) -> dict:
        w_obj, _sources, earnings, expenses, obligations, reserves = _load_worker_ledger(
            db, uuid.UUID(state["worker_id"])
        )
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        assumptions = list(state["assumptions"])
        warnings = list(state["warnings"])
        prov_notes = list(state["data_provenance_notes"])

        if state["available_cash"] is not None:
            avail = Decimal(state["available_cash"])
        else:
            net_sum = sum(
                (e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount for e in earnings),
                Decimal("0.00"),
            ) - sum((x.amount for x in expenses), Decimal("0.00"))
            avail = max(Decimal("0.00"), quantize_money(net_sum))

        if state["expected_income"] is not None:
            base_inc = Decimal(state["expected_income"])
        else:
            cutoff_7d = datetime.now(timezone.utc).date() - timedelta(days=6)
            recent_7d = sum(
                (
                    e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount
                    for e in earnings
                    if e.earned_at.date() >= cutoff_7d
                ),
                Decimal("0.00"),
            ) - sum(
                (
                    x.amount
                    for x in expenses
                    if x.expense_type == "work_related" and x.spent_at.date() >= cutoff_7d
                ),
                Decimal("0.00"),
            )
            base_inc = quantize_money(recent_7d) if recent_7d > Decimal("0.00") else Decimal("3000.00")

        if state["available_cash"] is None or state["expected_income"] is None:
            warnings.append(
                f"Used recorded ledger baseline ({avail} INR available cash, {base_inc} INR weekly income)."
            )

        params = state["extracted_params"]
        req = WhatIfScenarioRequest(
            scenario_type="copilot_what_if",
            available_cash=avail,
            baseline_expected_income=base_inc,
            period_days=7,
            income_drop_pct=Decimal(str(params.get("income_drop_pct", "0.00"))),
            days_off=int(params.get("days_off", 0)),
            unexpected_expense=Decimal(str(params.get("unexpected_expense", "0.00"))),
            persist_run=False,
        )
        res = run_what_if_calculation(
            worker_id=w_obj.id,
            request=req,
            obligations=[
                DetailedObligationInput(
                    title=o.title,
                    category=o.category,
                    amount=o.amount,
                    currency=o.currency,
                    due_date=o.due_date,
                    is_essential=o.is_essential,
                    status=o.status,
                )
                for o in obligations
            ],
            reserves=[
                ReserveInput(target_amount=g.target_amount, currency=g.currency, goal_name=g.goal_name)
                for g in reserves
            ],
        )

        figures["baseline_expected_income"] = f"{res.baseline_expected_income} {res.currency}"
        figures["scenario_income"] = f"{res.scenario_income} {res.currency}"
        figures["known_essential_obligations"] = f"{res.known_essential_expenses} {res.currency}"
        figures["baseline_projected_discretionary"] = (
            f"-{res.baseline_shortfall} {res.currency}"
            if res.baseline_is_shortfall
            else f"{res.baseline_projected_discretionary} {res.currency}"
        )
        figures["scenario_projected_discretionary"] = (
            f"-{res.scenario_shortfall} {res.currency} (shortfall)"
            if res.scenario_is_shortfall
            else f"{res.scenario_projected_discretionary} {res.currency}"
        )
        figures["net_impact_delta"] = f"{res.net_impact_delta} {res.currency}"

        traces.append(
            ToolExecutionTrace(
                tool_name="run_what_if_scenario",
                arguments=req.model_dump(mode="json"),
                summary=res.formula_explanation,
            ).model_dump()
        )
        assumptions.extend(res.assumptions)
        warnings.extend(res.warnings)
        prov_notes.append("Scenario values are hypothetical calculations; no payments are initiated.")

        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "assumptions": assumptions,
            "warnings": warnings,
            "data_provenance_notes": prov_notes,
        }

    def digital_twin_node(state: CopilotState) -> dict:
        w_obj, _sources, earnings, expenses, obligations, _reserves = _load_worker_ledger(
            db, uuid.UUID(state["worker_id"])
        )
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        assumptions = list(state["assumptions"])
        warnings = list(state["warnings"])
        prov_notes = list(state["data_provenance_notes"])

        if state["available_cash"] is not None:
            avail = Decimal(state["available_cash"])
        else:
            net_cash = sum(
                (e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount for e in earnings),
                Decimal("0.00"),
            ) - sum((x.amount for x in expenses), Decimal("0.00"))
            avail = max(Decimal("0.00"), quantize_money(net_cash))
        params = state["extracted_params"]
        req = DigitalTwinRequest(
            opening_available_cash=avail,
            horizon_days=30,
            fuel_cost_change_pct=Decimal(str(params.get("fuel_cost_change_pct", "0.00"))),
            days_off=int(params.get("days_off", 0)),
            repair_expense=Decimal(str(params.get("repair_expense", "0.00"))),
            delayed_payout_amount=Decimal(str(params.get("delayed_payout_amount", "0.00"))),
            payout_delay_days=int(params.get("payout_delay_days", 0)),
        )
        twin = simulate_digital_twin(
            worker_id=w_obj.id,
            request=req,
            earnings=[
                TwinEarningPoint(
                    earned_date=e.earned_at.date(),
                    net_of_deductions=max(
                        Decimal("0.00"),
                        e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount,
                    ),
                    currency=e.currency,
                )
                for e in earnings
            ],
            expenses=[
                TwinExpensePoint(
                    spent_date=x.spent_at.date(),
                    category=x.category,
                    amount=x.amount,
                    expense_type=x.expense_type,
                    currency=x.currency,
                )
                for x in expenses
            ],
            obligations=[
                DetailedObligationInput(
                    title=o.title,
                    category=o.category,
                    amount=o.amount,
                    currency=o.currency,
                    due_date=o.due_date,
                    is_essential=o.is_essential,
                    status=o.status,
                )
                for o in obligations
            ],
        )

        figures["twin_horizon_days"] = f"{twin.horizon_days} days"
        figures["twin_expected_daily_income"] = f"{twin.income_forecast.daily_expected} {twin.currency}/day"
        figures["twin_ending_expected_balance"] = f"{twin.ending_expected_balance} {twin.currency}"
        figures["twin_lowest_expected_balance"] = f"{twin.lowest_expected_balance} {twin.currency}"
        if twin.first_shortfall_date:
            figures["twin_first_shortfall_date"] = twin.first_shortfall_date.isoformat()

        traces.append(
            ToolExecutionTrace(
                tool_name="simulate_digital_twin",
                arguments=req.model_dump(mode="json"),
                summary=f"30-day Digital Twin ending expected balance {twin.ending_expected_balance} {twin.currency}",
            ).model_dump()
        )
        assumptions.extend(twin.assumptions)
        warnings.extend(twin.warnings)
        prov_notes.append("Digital Twin projection uses exponential smoothing on recorded ledger history.")

        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "assumptions": assumptions,
            "warnings": warnings,
            "data_provenance_notes": prov_notes,
            "ui_action": {"type": "navigate", "tab": "Plan", "sub_tab": "twin"},
        }

    def daily_briefing_node(state: CopilotState) -> dict:
        w_obj, _sources, earnings, expenses, obligations, reserves = _load_worker_ledger(
            db, uuid.UUID(state["worker_id"])
        )
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        assumptions = list(state["assumptions"])
        prov_notes = list(state["data_provenance_notes"])

        briefing = generate_daily_briefing(
            worker=w_obj,
            earnings=earnings,
            expenses=expenses,
            obligations=obligations,
            reserves=reserves,
        )
        figures["briefing_headline"] = briefing.headline
        figures["recent_7d_net_earnings"] = f"{briefing.recent_7d_net_earnings} {briefing.currency}"
        figures["upcoming_14d_obligations"] = f"{briefing.upcoming_14d_obligations} {briefing.currency}"
        figures["reserve_target_total"] = f"{briefing.reserve_target_total} {briefing.currency}"
        if briefing.insights:
            figures["top_insight"] = f"{briefing.insights[0].title}: {briefing.insights[0].message}"

        traces.append(
            ToolExecutionTrace(
                tool_name="generate_daily_briefing",
                arguments={"worker_id": str(w_obj.id)},
                summary=briefing.headline,
            ).model_dump()
        )
        assumptions.extend(briefing.assumptions)
        prov_notes.append("Daily briefing reflects recorded ShiftShield transactions and active scheduled bills.")

        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "assumptions": assumptions,
            "data_provenance_notes": prov_notes,
            "ui_action": {"type": "navigate", "tab": "Home"},
        }

    def scam_check_node(state: CopilotState) -> dict:
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        warnings = list(state["warnings"])

        res = analyze_suspicious_message(state["message"])
        figures["scam_assessment"] = res.assessment_status
        figures["indicators_found"] = str(len(res.indicators))
        if res.indicators:
            figures["top_warning"] = res.indicators[0].title
        warnings.append(res.disclaimer)

        traces.append(
            ToolExecutionTrace(
                tool_name="analyze_suspicious_message",
                arguments={"length": len(state["message"])},
                summary=f"Status: {res.assessment_status} ({len(res.indicators)} indicator(s))",
            ).model_dump()
        )
        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "warnings": warnings,
            "ui_action": {"type": "navigate", "tab": "Ask AI", "sub_tab": "scamshield"},
        }

    def voice_action_node(state: CopilotState) -> dict:
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        action = state.get("ui_action") or state["extracted_params"].get("ui_action") or {}
        action_type = action.get("type", "navigate")
        if action.get("amount"):
            figures["proposed_amount"] = f"{action['amount']} INR"
        if action.get("target_amount"):
            figures["proposed_reserve_target"] = f"{action['target_amount']} INR"

        traces.append(
            ToolExecutionTrace(
                tool_name="execute_voice_ui_action",
                arguments=action,
                summary=f"Prepared voice UI action: {action_type}",
            ).model_dump()
        )
        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "ui_action": action,
            "requires_confirmation": action_type in ("propose_obligation", "propose_reserve"),
        }

    def bfsi_bundle_node(state: CopilotState) -> dict:
        w_obj = db.scalar(select(Worker).where(Worker.id == uuid.UUID(state["worker_id"])))
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        bundle = build_gig_worker_bfsi_bundle(db, worker=w_obj)
        figures["trust_summary"] = bundle.trust_score_summary
        for p in bundle.pillars:
            figures[p.key] = f"{p.status_badge} — {p.primary_metric}"

        traces.append(
            ToolExecutionTrace(
                tool_name="build_gig_worker_bfsi_bundle",
                arguments={"worker_id": str(w_obj.id)},
                summary=bundle.trust_score_summary,
            ).model_dump()
        )
        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "assumptions": [bundle.disclaimer],
            "ui_action": {"type": "navigate", "tab": "Home"},
        }

    def grievance_action_node(state: CopilotState) -> dict:
        traces = list(state["tool_traces"])
        figures = dict(state["supporting_figures"])
        action = state.get("ui_action") or state["extracted_params"].get("ui_action") or {}
        if action.get("disputed_amount"):
            figures["disputed_amount"] = f"{action['disputed_amount']} INR"
        figures["grievance_category"] = str(action.get("category", "payout_delay"))
        figures["grievance_subject"] = str(action.get("subject", "Payout Dispute"))
        traces.append(
            ToolExecutionTrace(
                tool_name="prepare_grievance_ticket",
                arguments=action,
                summary=f"Staged grievance ticket ({figures['grievance_category']}) awaiting confirmation.",
            ).model_dump()
        )
        return {
            "tool_traces": traces,
            "supporting_figures": figures,
            "ui_action": action,
            "requires_confirmation": True,
        }

    def term_explainer_node(state: CopilotState) -> dict:
        traces = list(state["tool_traces"])
        traces.append(
            ToolExecutionTrace(
                tool_name="explain_financial_term",
                arguments={"language": state["language"], "query": state["message"]},
                summary="Provided educational budgeting explanation without personalized investment/credit advice.",
            ).model_dump()
        )
        return {
            "tool_traces": traces,
            "assumptions": [
                "Educational explanation only; not regulated credit, tax, or investment advice."
            ],
        }

    def general_help_node(state: CopilotState) -> dict:
        return {
            "assumptions": [
                "Copilot calls deterministic ShiftShield tools for earnings, expenses, shock radar, and what-if simulations."
            ]
        }

    def multilingual_journey_node(state: CopilotState) -> dict:
        from app.services.multilingual_journeys import JourneyMatch

        w_obj = db.scalar(select(Worker).where(Worker.id == uuid.UUID(state["worker_id"])))
        meta = state["extracted_params"].get("multilingual_journey") or {}
        match = JourneyMatch(
            journey=meta.get("journey"),
            confidence=Decimal(str(meta.get("confidence", "0.90"))),
            clarification_reason=meta.get("clarification_reason"),
            candidate_amounts=list(meta.get("candidate_amounts") or []),
            candidate_dates=list(meta.get("candidate_dates") or []),
        )
        res = execute_multilingual_journey(
            db,
            worker=w_obj,
            language=state["language"],
            match=match,
            adapter=CopilotMCPAdapter(),
        )
        res["tool_traces"] = list(state["tool_traces"]) + list(res.get("tool_traces") or [])
        res["warnings"] = list(state["warnings"]) + list(res.get("warnings") or [])
        return res

    def response_agent_node(state: CopilotState) -> dict:
        if state.get("reply_text"):
            return {
                "reply_text": state["reply_text"],
                "llm_provider_used": state.get("llm_provider_used") or "deterministic_fallback",
            }
        from decimal import Decimal

        lang = state["language"]
        intent = state["intent"]
        figs = state["supporting_figures"]

        def _as_decimal(raw: object) -> Decimal:
            cleaned = str(raw or "").replace("INR", "").replace("₹", "").replace(",", "").strip()
            try:
                return Decimal(cleaned) if cleaned else Decimal("0")
            except Exception:
                return Decimal("0")

        def _say_rupees(raw: object, default: str = "₹0") -> str:
            text = str(raw or "").strip()
            if not text:
                return default
            cleaned = text.replace("INR", "").replace("₹", "").replace(",", "").strip()
            try:
                val = Decimal(cleaned)
            except Exception:
                return text
            sign = "-" if val < 0 else ""
            abs_val = abs(val)
            whole = int(abs_val)
            if abs_val == Decimal(whole):
                return f"{sign}₹{whole:,}"
            formatted = f"{abs_val:,.2f}".rstrip("0").rstrip(".")
            return f"{sign}₹{formatted}"

        def _native_platform(name: str, target_lang: str) -> str:
            low = (name or "").strip().lower()
            plat_map = {
                "swiggy": {"kn": "ಸ್ವಿಗ್ಗಿ", "hi": "स्विगी", "ml": "സ്വിഗ്ഗി"},
                "zomato": {"kn": "ಝೊಮ್ಯಾಟೊ", "hi": "ज़ोमैटो", "ml": "സൊമാറ്റോ"},
                "uber": {"kn": "ಉಬರ್", "hi": "उबर", "ml": "ഉബർ"},
                "ola": {"kn": "ಓಲಾ", "hi": "ओला", "ml": "ഒല"},
                "rapido": {"kn": "ರಾಪಿಡೋ", "hi": "रैपिडो", "ml": "റാപ്പിഡോ"},
                "zepto": {"kn": "ಝೆಪ್ಟೋ", "hi": "ज़ेप्टो", "ml": "സെപ്റ്റോ"},
                "blinkit": {"kn": "ಬ್ಲಿಂಕಿಟ್", "hi": "ब्लिंकिट", "ml": "ബ്ലിങ്കിറ്റ്"},
                "porter": {"kn": "ಪೋರ್ಟರ್", "hi": "पोर्टर", "ml": "പോർട്ടർ"},
            }
            if target_lang in ("kn", "hi", "ml"):
                for key, localized in plat_map.items():
                    if key in low:
                        return localized[target_lang]
                return {"kn": "ಕೆಲಸದಿಂದ", "hi": "काम से", "ml": "ജോലിയിൽ നിന്ന്"}[target_lang]
            return name

        def _native_expense_label(cat_name: str, target_lang: str) -> str:
            low = (cat_name or "").strip().lower()
            exp_map = {
                "petrol": {"kn": "ಪೆಟ್ರೋಲ್", "hi": "पेट्रोल", "ml": "പെട്രോൾ"},
                "diesel": {"kn": "ಡೀಸೆಲ್", "hi": "डीज़ल", "ml": "ഡീസൽ"},
                "cng": {"kn": "ಸಿಎನ್‌ಜಿ", "hi": "सीएनजी", "ml": "സിഎൻജി"},
                "fuel": {"kn": "ಇಂಧನ", "hi": "ईंधन", "ml": "ഇന്ധനം"},
                "vehicle repair": {"kn": "ವಾಹನ ದುರಸ್ತಿ", "hi": "वाहन मरम्मत", "ml": "വാഹന അറ്റകുറ്റപ്പണി"},
                "tyre": {"kn": "ಟೈರ್", "hi": "टायर", "ml": "ടയർ"},
                "toll": {"kn": "ಟೋಲ್", "hi": "टोल", "ml": "ടോൾ"},
                "parking": {"kn": "ಪಾರ್ಕಿಂಗ್", "hi": "पार्किंग", "ml": "പാർക്കിംഗ്"},
                "mobile data": {"kn": "ಮೊಬೈಲ್ ಡೇಟಾ", "hi": "मोबाइल डेटा", "ml": "മൊബൈൽ ഡാറ്റ"},
                "lunch": {"kn": "ಮಧ್ಯಾಹ್ನದ ಊಟ", "hi": "दोपहर का खाना", "ml": "ഉച്ചഭക്ഷണം"},
                "dinner": {"kn": "ರಾತ್ರಿ ಊಟ", "hi": "रात का खाना", "ml": "അത്താഴം"},
                "breakfast": {"kn": "ತಿಂಡಿ", "hi": "नाश्ता", "ml": "പ്രഭാതഭക്ഷണം"},
                "tea": {"kn": "ಚಹಾ", "hi": "चाय", "ml": "ചായ"},
                "coffee": {"kn": "ಕಾಫಿ", "hi": "कॉफ़ी", "ml": "കാപ്പി"},
                "snacks": {"kn": "ತಿಂಡಿ", "hi": "नाश्ता", "ml": "ലഘുഭക്ഷണം"},
                "food": {"kn": "ಊಟ", "hi": "खाना", "ml": "ഭക്ഷണം"},
                "milk": {"kn": "ಹಾಲು", "hi": "दूध", "ml": "പാൽ"},
                "groceries": {"kn": "ದಿನಸಿ", "hi": "किराना", "ml": "പലചരക്ക്"},
                "rent": {"kn": "ಬಾಡಿಗೆ", "hi": "किराया", "ml": "വാടക"},
                "utilities": {"kn": "ಬಿಲ್", "hi": "बिजली-पानी", "ml": "യൂട്ടിലിറ്റി ബിൽ"},
                "medical": {"kn": "ಔಷಧಿ", "hi": "दवाई", "ml": "മരുന്ന്"},
            }
            if target_lang in ("kn", "hi", "ml"):
                for key, loc in exp_map.items():
                    if key in low:
                        return loc[target_lang]
                return {"kn": "ಖರ್ಚು", "hi": "खर्च", "ml": "ചെലവ്"}[target_lang]
            return cat_name or "expense"

        if intent == CopilotIntent.RECORD_ENTRY.value:
            earnings = state.get("proposed_earnings") or []
            expenses = state.get("proposed_expenses") or []
            earned_val = _as_decimal(figs.get("proposed_earned_total"))
            work_val = _as_decimal(figs.get("proposed_work_expenses_total"))
            house_val = _as_decimal(figs.get("proposed_household_expenses_total"))

            platforms: list[str] = []
            for item in earnings:
                plat = (
                    (item.get("source_name") or item.get("platform"))
                    if isinstance(item, dict)
                    else (getattr(item, "source_name", None) or getattr(item, "platform", None))
                )
                if plat and str(plat) != "Unassigned Source" and str(plat) not in platforms:
                    platforms.append(str(plat))

            expense_items: list[tuple[str, Decimal, str]] = []
            for x in expenses:
                desc = x.get("description") if isinstance(x, dict) else getattr(x, "description", "")
                cat = x.get("category") if isinstance(x, dict) else getattr(x, "category", "Expense")
                label = str(desc).split(" (", 1)[0].strip() if desc and " (" in str(desc) else str(cat or "Expense")
                amt = _as_decimal(x.get("amount") if isinstance(x, dict) else getattr(x, "amount", 0))
                etype = x.get("expense_type") if isinstance(x, dict) else getattr(x, "expense_type", "other")
                if amt > 0:
                    expense_items.append((label, amt, str(etype)))

            if lang == "kn":
                kn_parts: list[str] = []
                if earned_val > 0:
                    plat_txt = (
                        f" ({', '.join(_native_platform(p, 'kn') for p in platforms)})"
                        if platforms
                        else ""
                    )
                    kn_parts.append(f"ಚೆನ್ನಾಗಿದೆ ಗೆಳೆಯ! {_say_rupees(earned_val)} ಆದಾಯ ಸಿಕ್ಕಿದೆ{plat_txt}")
                for cat, amt, etype in expense_items:
                    tag = "ಕೆಲಸದ ಖರ್ಚು" if etype == "work_related" else "ಮನೆ ಖರ್ಚು"
                    kn_parts.append(f"• {_native_expense_label(cat, 'kn')}: {_say_rupees(amt)} ({tag})")
                if not kn_parts and work_val > 0:
                    kn_parts.append(f"• ಕೆಲಸದ ಖರ್ಚು: {_say_rupees(work_val)}")
                if not kn_parts and house_val > 0:
                    kn_parts.append(f"• ಮನೆ ಖರ್ಚು: {_say_rupees(house_val)}")
                if not kn_parts:
                    kn_parts.append("ನಿಮ್ಮ ಇಂದಿನ ವಿವರ ಸಿದ್ಧವಾಗಿದೆ")
                kn_parts.append("ಇದನ್ನು ಸೇವ್ ಮಾಡಲಾ?")
                reply = "\n".join(kn_parts)
            elif lang == "hi":
                hi_parts: list[str] = []
                if earned_val > 0:
                    plat_txt = (
                        f" ({', '.join(_native_platform(p, 'hi') for p in platforms)})"
                        if platforms
                        else ""
                    )
                    hi_parts.append(f"बहुत बढ़िया दोस्त! {_say_rupees(earned_val)} की कमाई मिली{plat_txt}")
                for cat, amt, etype in expense_items:
                    tag = "काम का खर्च" if etype == "work_related" else "घर का खर्च"
                    hi_parts.append(f"• {_native_expense_label(cat, 'hi')}: {_say_rupees(amt)} ({tag})")
                if not hi_parts and work_val > 0:
                    hi_parts.append(f"• काम का खर्च: {_say_rupees(work_val)}")
                if not hi_parts and house_val > 0:
                    hi_parts.append(f"• घर का खर्च: {_say_rupees(house_val)}")
                if not hi_parts:
                    hi_parts.append("आपकी आज की एंट्री तैयार है")
                hi_parts.append("क्या मैं इसे सेव कर दूँ?")
                reply = "\n".join(hi_parts)
            elif lang == "ml":
                ml_parts: list[str] = []
                if earned_val > 0:
                    plat_txt = (
                        f" ({', '.join(_native_platform(p, 'ml') for p in platforms)})"
                        if platforms
                        else ""
                    )
                    ml_parts.append(f"അടിപൊളി സുഹൃത്തേ! {_say_rupees(earned_val)} വരുമാനം ലഭിച്ചു{plat_txt}")
                for cat, amt, etype in expense_items:
                    tag = "ജോലി ചെലവ്" if etype == "work_related" else "വീട്ടു ചെലവ്"
                    ml_parts.append(f"• {_native_expense_label(cat, 'ml')}: {_say_rupees(amt)} ({tag})")
                if not ml_parts and work_val > 0:
                    ml_parts.append(f"• ജോലി ചെലവ്: {_say_rupees(work_val)}")
                if not ml_parts and house_val > 0:
                    ml_parts.append(f"• വീട്ടിലെ ചെലവ്: {_say_rupees(house_val)}")
                if not ml_parts:
                    ml_parts.append("നിങ്ങളുടെ ഇന്നത്തെ വിവരങ്ങൾ തയ്യാറാണ്")
                ml_parts.append("ഇത് സേവ് ചെയ്യട്ടെ?")
                reply = "\n".join(ml_parts)
            else:
                lines_en: list[str] = []
                if earned_val > 0:
                    plat_txt = f" from {' & '.join(platforms)}" if platforms else ""
                    lines_en.append(f"Nice work! Got {_say_rupees(earned_val)}{plat_txt}.")
                if expense_items:
                    if len(expense_items) == 1 and earned_val == 0:
                        cat, amt, etype = expense_items[0]
                        tag = " (Work cost)" if etype == "work_related" else (" (Household)" if etype == "household" else "")
                        lines_en.append(f"Got it — noted {_say_rupees(amt)} for {cat}{tag}.")
                    else:
                        for cat, amt, etype in expense_items:
                            tag = " (Work)" if etype == "work_related" else (" (Home)" if etype == "household" else "")
                            lines_en.append(f"• {_say_rupees(amt)} for {cat}{tag}")
                if not lines_en:
                    lines_en.append("Got your shift entry ready.")
                lines_en.append("Should I save this for you?")
                reply = "\n".join(lines_en)
        elif intent == CopilotIntent.INCOME_SUMMARY.value:
            gross_t = _say_rupees(figs.get("gross_recorded_income"))
            net_t = _say_rupees(figs.get("net_work_earnings"))
            ded = _as_decimal(figs.get("platform_deductions"))
            wrk = _as_decimal(figs.get("recorded_work_expenses"))
            if "fuel_expenses_total" in figs:
                fuel_t = _say_rupees(figs["fuel_expenses_total"])
                if lang == "kn":
                    reply = (
                        f"ನಿಮ್ಮ ಪೆಟ್ರೋಲ್ ಮತ್ತು ಆದಾಯದ ಲೆಕ್ಕ:\n"
                        f"• ಪೆಟ್ರೋಲ್ ಖರ್ಚು: {fuel_t}\n"
                        f"• ಒಟ್ಟು ಗಳಿಕೆ: {gross_t}\n"
                        f"• ಉಳಿಯುವ ನಿವ್ವಳ ಹಣ: {net_t}"
                    )
                elif lang == "hi":
                    reply = (
                        f"आपका पेट्रोल और कमाई का हिसाब:\n"
                        f"• पेट्रोल खर्च: {fuel_t}\n"
                        f"• कुल कमाई: {gross_t}\n"
                        f"• असली बचत: {net_t}"
                    )
                elif lang == "ml":
                    reply = (
                        f"നിങ്ങളുടെ ഇന്ധനവും വരുമാനവും:\n"
                        f"• ഇന്ധന ചെലവ്: {fuel_t}\n"
                        f"• ആകെ വരുമാനം: {gross_t}\n"
                        f"• കൈയിൽ ബാക്കിയുള്ളത്: {net_t}"
                    )
                else:
                    reply = (
                        f"Here's your fuel & pay check:\n"
                        f"• Fuel spent: {fuel_t}\n"
                        f"• Gross earned: {gross_t}\n"
                        f"• You keep: {net_t} net"
                    )
            else:
                if lang == "kn":
                    lines = ["ನಿಮ್ಮ ಗಳಿಕೆಯ ವಿವರ:", f"• ಒಟ್ಟು ಗಳಿಕೆ: {gross_t}"]
                    if ded > 0:
                        lines.append(f"• ಆ್ಯಪ್ ಕಡಿತ: {_say_rupees(ded)}")
                    if wrk > 0:
                        lines.append(f"• ಕೆಲಸದ ಖರ್ಚು: {_say_rupees(wrk)}")
                    lines.append(f"• ನಿವ್ವಳ ಆದಾಯ: {net_t}")
                    reply = "\n".join(lines)
                elif lang == "hi":
                    lines = ["आपकी कमाई का पूरा हिसाब:", f"• कुल कमाई: {gross_t}"]
                    if ded > 0:
                        lines.append(f"• प्लेटफॉर्म कटौती: {_say_rupees(ded)}")
                    if wrk > 0:
                        lines.append(f"• काम का खर्च: {_say_rupees(wrk)}")
                    lines.append(f"• असली बचत: {net_t}")
                    reply = "\n".join(lines)
                elif lang == "ml":
                    lines = ["നിങ്ങളുടെ വരുമാന കണക്ക്:", f"• ആകെ വരുമാനം: {gross_t}"]
                    if ded > 0:
                        lines.append(f"• പ്ലാറ്റ്‌ഫോം കിഴിവ്: {_say_rupees(ded)}")
                    if wrk > 0:
                        lines.append(f"• ജോലി ചെലവ്: {_say_rupees(wrk)}")
                    lines.append(f"• കൈയിൽ ലഭിക്കുന്നത്: {net_t}")
                    reply = "\n".join(lines)
                else:
                    lines = ["Here's your earnings breakdown:", f"• Gross earned: {gross_t}"]
                    if ded > 0:
                        lines.append(f"• Platform cuts: {_say_rupees(ded)}")
                    if wrk > 0:
                        lines.append(f"• Work costs: {_say_rupees(wrk)}")
                    lines.append(f"• Take-home pay: {net_t}")
                    reply = "\n".join(lines)
        elif intent == CopilotIntent.SAFE_TO_SPEND.value:
            bills_txt = _say_rupees(figs.get("known_essential_obligations_14d"))
            reserve_txt = _say_rupees(figs.get("chosen_reserve"))
            has_shock = "income_change_pct" in figs
            shock_pct = figs.get("income_change_pct", "")
            if lang == "kn":
                shock_line = f"\n• ಆದಾಯ ಬದಲಾವಣೆ: {shock_pct}" if has_shock else ""
                if "estimated_shortfall" in figs:
                    reply = (
                        f"ಸ್ವಲ್ಪ ಜಾಗ್ರತೆ ಗೆಳೆಯ:\n"
                        f"• ಮುಂದಿನ ಬಿಲ್‌ಗಳು: {bills_txt}\n"
                        f"• ತುರ್ತು ಮೀಸಲು: {reserve_txt}\n"
                        f"• ಅಂದಾಜು ಕೊರತೆ: {_say_rupees(figs['estimated_shortfall'])}{shock_line}\n"
                        "ಬೇರೆ ಯೋಜನೆ ನೋಡೋಣವಾ?"
                    )
                else:
                    reply = (
                        f"ಚಿಂತೆ ಬೇಡ ಗೆಳೆಯ!\n"
                        f"• ಸುರಕ್ಷಿತ ಖರ್ಚು ಮಿತಿ: {_say_rupees(figs.get('estimated_safe_to_spend'))}\n"
                        f"• ಮುಂದಿನ ಬಿಲ್‌ಗಳು: {bills_txt}\n"
                        f"• ಮೀಸಲು ಹಣ: {reserve_txt}{shock_line}"
                    )
            elif lang == "hi":
                shock_line = f"\n• कमाई में बदलाव: {shock_pct}" if has_shock else ""
                if "estimated_shortfall" in figs:
                    reply = (
                        f"थोड़ा ध्यान रखना दोस्त:\n"
                        f"• आने वाले बिल: {bills_txt}\n"
                        f"• इमरजेंसी बचत: {reserve_txt}\n"
                        f"• संभावित कमी: {_say_rupees(figs['estimated_shortfall'])}{shock_line}\n"
                        "क्या हम योजना बदलकर देखें?"
                    )
                else:
                    reply = (
                        f"निश्चिंत रहो दोस्त!\n"
                        f"• सुरक्षित खर्च सीमा: {_say_rupees(figs.get('estimated_safe_to_spend'))}\n"
                        f"• आने वाले बिल: {bills_txt}\n"
                        f"• बचत सुरक्षित: {reserve_txt}{shock_line}"
                    )
            elif lang == "ml":
                shock_line = f"\n• വരുമാന മാറ്റം: {shock_pct}" if has_shock else ""
                if "estimated_shortfall" in figs:
                    reply = (
                        f"അൽപ്പം ശ്രദ്ധിക്കണം സുഹൃത്തേ:\n"
                        f"• വരാനുള്ള ബില്ലുകൾ: {bills_txt}\n"
                        f"• കരുതൽ നിധി: {reserve_txt}\n"
                        f"• കുറവ് വരാൻ സാധ്യത: {_say_rupees(figs['estimated_shortfall'])}{shock_line}\n"
                        "മറ്റൊരു പ്ലാൻ നോക്കട്ടെ?"
                    )
                else:
                    reply = (
                        f"സമാധാനമായിരിക്കൂ സുഹൃത്തേ!\n"
                        f"• സുരക്ഷിതമായി ചെലവാക്കാവുന്നത്: {_say_rupees(figs.get('estimated_safe_to_spend'))}\n"
                        f"• വരാനുള്ള ബില്ലുകൾ: {bills_txt}\n"
                        f"• മാറ്റിവച്ച കരുതൽ: {reserve_txt}{shock_line}"
                    )
            else:
                shock_line = f"\n• Pay shift: {shock_pct} vs usual week" if has_shock else ""
                if "estimated_shortfall" in figs:
                    reply = (
                        f"Heads up friend — cash looks tight:\n"
                        f"• Upcoming bills: {bills_txt}\n"
                        f"• Reserve target: {reserve_txt}\n"
                        f"• Estimated shortfall: {_say_rupees(figs['estimated_shortfall'])}{shock_line}\n"
                        "Want to test an adjustment plan?"
                    )
                else:
                    reply = (
                        f"You're good! Safe to spend {_say_rupees(figs.get('estimated_safe_to_spend'))}:\n"
                        f"• Upcoming bills: {bills_txt}\n"
                        f"• Reserve kept: {reserve_txt}{shock_line}"
                    )
        elif intent == CopilotIntent.INCOME_SHOCK.value:
            trace_summary = state["tool_traces"][-1]["summary"] if state["tool_traces"] else ""
            if lang == "kn":
                reply = "ನಿಮ್ಮ ಆದಾಯ ಸುರಕ್ಷತಾ ಸ್ಥಿತಿ ಈಗ ಪರಿಶೀಲಿಸಲಾಗಿದೆ."
            elif lang == "hi":
                reply = "आपकी कमाई सुरक्षा स्थिति अभी जांच ली गई है।"
            elif lang == "ml":
                reply = "നിങ്ങളുടെ വരുമാന സുരക്ഷാ നില ഇപ്പോൾ പരിശോധിച്ചു."
            elif trace_summary:
                reply = f"Income Shock Radar update:\n• {trace_summary}"
            else:
                reply = f"Your Income Shock Radar looks {figs.get('shock_status', 'steady')} right now."
        elif intent == CopilotIntent.WHAT_IF_SCENARIO.value:
            base_t = _say_rupees(figs.get("baseline_expected_income"))
            scen_t = _say_rupees(figs.get("scenario_income"))
            delta_t = _say_rupees(figs.get("net_impact_delta"))
            if lang == "kn":
                reply = (
                    f"ಹೀಗಾದರೆ ಲೆಕ್ಕ ಹೀಗಿರುತ್ತದೆ:\n"
                    f"• ನಿರೀಕ್ಷಿತ ಆದಾಯ: {base_t} → {scen_t}\n"
                    f"• ಕೈಯಲ್ಲಿರುವ ಹಣದ ವ್ಯತ್ಯಾಸ: {delta_t}"
                )
            elif lang == "hi":
                reply = (
                    f"अगर ऐसा हुआ तो:\n"
                    f"• अनुमानित कमाई: {base_t} → {scen_t}\n"
                    f"• खाली नकदी पर असर: {delta_t}"
                )
            elif lang == "ml":
                reply = (
                    f"ഇങ്ങനെ സംഭവിച്ചാൽ:\n"
                    f"• പ്രതീക്ഷിക്കുന്ന വരുമാനം: {base_t} → {scen_t}\n"
                    f"• ബാക്കി പണത്തിലെ മാറ്റം: {delta_t}"
                )
            else:
                reply = (
                    f"If that happens:\n"
                    f"• Expected pay: {base_t} -> {scen_t}\n"
                    f"• Free cash impact: {delta_t}"
                )
        elif intent == CopilotIntent.DIGITAL_TWIN.value:
            daily_t = _say_rupees(figs.get("twin_expected_daily_income"))
            end_t = _say_rupees(figs.get("twin_ending_expected_balance"))
            sf_date = figs.get("twin_first_shortfall_date")
            if lang == "kn":
                sf_line = f"{sf_date} ಸುಮಾರಿಗೆ ಹಣ ಕಡಿಮೆಯಾಗಬಹುದು" if sf_date else "ಕೊರತೆ ಇಲ್ಲ — ಎಲ್ಲವೂ ಸುರಕ್ಷಿತವಾಗಿದೆ!"
                reply = (
                    f"ಮುಂದಿನ 30 ದಿನಗಳ ಲೆಕ್ಕ:\n"
                    f"• ದಿನದ ಸರಾಸರಿ: {daily_t}\n"
                    f"• ಕೊನೆಯ ಬ್ಯಾಲೆನ್ಸ್: {end_t}\n"
                    f"• {sf_line}"
                )
            elif lang == "hi":
                sf_line = f"{sf_date} के आसपास नकदी कम पड़ सकती है" if sf_date else "कोई कमी नहीं — सब सुरक्षित है!"
                reply = (
                    f"अगले 30 दिनों का अनुमान:\n"
                    f"• रोज़ की औसत कमाई: {daily_t}\n"
                    f"• आखिरी बैलेंस: {end_t}\n"
                    f"• {sf_line}"
                )
            elif lang == "ml":
                sf_line = f"{sf_date} തിയതിയോടെ പണം കുറയാൻ സാധ്യതയുണ്ട്" if sf_date else "ഒരു കുറവുമില്ല — എല്ലാം സുരക്ഷിതമാണ്!"
                reply = (
                    f"അടുത്ത 30 ദിവസത്തെ കണക്ക്:\n"
                    f"• ദിവസേനയുള്ള ശരാശരി: {daily_t}\n"
                    f"• അവസാന ബാലൻസ്: {end_t}\n"
                    f"• {sf_line}"
                )
            else:
                shortfall_line = (
                    f"Watch out around {sf_date} — cash dips low"
                    if sf_date
                    else "Smooth sailing — no shortfall ahead!"
                )
                reply = (
                    f"Your 30-day outlook:\n"
                    f"• Daily average: {daily_t}\n"
                    f"• Ending balance: {end_t}\n"
                    f"• {shortfall_line}"
                )
        elif intent == CopilotIntent.DAILY_BRIEFING.value:
            if lang == "kn":
                reply = "ನಮಸ್ಕಾರ ಗೆಳೆಯ! ಇಂದಿನ ನಿಮ್ಮ ಹಣಕಾಸಿನ ವರದಿ ಸಿದ್ಧವಾಗಿದೆ."
            elif lang == "hi":
                reply = "नमस्ते दोस्त! आज की आपकी वित्तीय रिपोर्ट तैयार है।"
            elif lang == "ml":
                reply = "നമസ്കാരം സുഹൃത്തേ! ഇന്നത്തെ നിങ്ങളുടെ സാമ്പത്തിക വിവരങ്ങൾ തയ്യാറാണ്."
            else:
                lines = ["Hey! Here's your check-in:", f"• {figs.get('briefing_headline')}"]
                if "top_insight" in figs:
                    lines.append(f"• Heads up: {figs['top_insight']}")
                reply = "\n".join(lines)
        elif intent == CopilotIntent.SCAM_CHECK.value:
            count = int(figs.get("indicators_found", "0"))
            if count > 0:
                if lang == "kn":
                    reply = (
                        f"ಎಚ್ಚರ ಗೆಳೆಯ — {count} ಮೋಸದ ಸೂಚನೆ ಕಂಡಿದೆ!\n"
                        "• ಯಾರಿಗೂ ನಿಮ್ಮ ಯುಪಿಐ ಪಿನ್ ಅಥವಾ ಓಟಿಪಿ ಕೊಡಬೇಡಿ\n"
                        "• ಹಣ ಪಡೆಯಲು ಎಂದಿಗೂ ಮುಂಗಡ ಹಣ ಕಟ್ಟಬೇಡಿ"
                    )
                elif lang == "hi":
                    reply = (
                        f"सावधान दोस्त — {count} खतरे के संकेत मिले हैं!\n"
                        "• कभी भी अपना यूपीआई पिन या ओटीपी साझा न करें\n"
                        "• भुगतान पाने के लिए कोई शुल्क न भेजें"
                    )
                elif lang == "ml":
                    reply = (
                        f"സൂക്ഷിക്കൂ സുഹൃത്തേ — {count} തട്ടിപ്പ് സൂചനകൾ കണ്ടെത്തി!\n"
                        "• ഒരിക്കലും യുപിഐ പിൻ അല്ലെങ്കിൽ ഒടിപി പങ്കുവയ്ക്കരുത്\n"
                        "• പണം ലഭിക്കാൻ പണം അങ്ങോട്ട് അയക്കരുത്"
                    )
                else:
                    reply = (
                        f"Careful friend — spotted {count} red flag(s)!\n"
                        f"• Alert: {figs.get('top_warning')}\n"
                        "• Never share your UPI PIN or OTP"
                    )
            else:
                if lang == "kn":
                    reply = "ಯಾವುದೇ ಮೋಸದ ಲಕ್ಷಣ ಕಾಣಲಿಲ್ಲ.\n• ಆದರೂ ನಿಮ್ಮ ಅಧಿಕೃತ ಆ್ಯಪ್ ಒಳಗೆ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ"
                elif lang == "hi":
                    reply = "कोई सीधा धोखाधड़ी संकेत नहीं मिला।\n• फिर भी अपने आधिकारिक ऐप में जांच ज़रूर करें"
                elif lang == "ml":
                    reply = "വ്യക്തമായ തട്ടിപ്പ് ലക്ഷണങ്ങളൊന്നും കണ്ടില്ല.\n• എന്നാലും നിങ്ങളുടെ ഔദ്യോഗിക ആപ്പിൽ ഉറപ്പുവരുത്തുക"
                else:
                    reply = (
                        "No obvious scam traps spotted.\n"
                        "• Still double-check inside your official Swiggy, Zomato, or bank app"
                    )
        elif intent == CopilotIntent.BFSI_BUNDLE.value:
            if lang == "kn":
                reply = (
                    "ನಿಮ್ಮ ಸಂಪೂರ್ಣ ಸುರಕ್ಷಾ ಪ್ಯಾಕೇಜ್:\n"
                    "• ಪಾವತಿಗಳು ಸಕ್ರಿಯವಾಗಿವೆ\n"
                    "• ಸಾಲದ ಅರ್ಹತೆ ಸಿದ್ಧವಾಗಿದೆ\n"
                    "• ಆಘಾತ ರಕ್ಷಣೆ ಮತ್ತು ಉಳಿತಾಯ ಸಕ್ರಿಯವಾಗಿದೆ"
                )
            elif lang == "hi":
                reply = (
                    "आपका पूरा सुरक्षा बंडल:\n"
                    "• भुगतान और बचत चालू हैं\n"
                    "• क्रेडिट तैयारी और झटका सुरक्षा सक्रिय है"
                )
            elif lang == "ml":
                reply = (
                    "നിങ്ങളുടെ പൂർണ്ണ സുരക്ഷാ പാക്കേജ്:\n"
                    "• പേയ്‌മെന്റും സമ്പാദ്യവും സജീവമാണ്\n"
                    "• വായ്പാ യോഗ്യതയും സുരക്ഷയും തയ്യാറാണ്"
                )
            else:
                reply = (
                    f"Here's your Gig Worker Bundle:\n"
                    f"• Payments: {figs.get('payments')}\n"
                    f"• Credit: {figs.get('credit_readiness')}\n"
                    f"• Shock Cover: {figs.get('insurance_protection')}\n"
                    f"• Savings: {figs.get('savings')}"
                )
        elif intent == CopilotIntent.GRIEVANCE_ACTION.value:
            amt_txt_en = f" for {_say_rupees(figs['disputed_amount'])}" if "disputed_amount" in figs else ""
            amt_only = _say_rupees(figs["disputed_amount"]) if "disputed_amount" in figs else ""
            if lang == "kn":
                reply = f"{amt_only} ದೂರು ಸಿದ್ಧವಾಗಿದೆ.\nಸೇವ್ ಮಾಡಲು 'ಹೌದು ಸೇವ್ ಮಾಡಿ' ಎಂದು ಹೇಳಿ."
            elif lang == "hi":
                reply = f"{amt_only} की शिकायत तैयार है।\nदर्ज करने के लिए 'हाँ कन्फर्म करो' बोलें।"
            elif lang == "ml":
                reply = f"{amt_only} പരാതി തയ്യാറാണ്.\nരേഖപ്പെടുത്താൻ 'അതെ സേവ് ചെയ്യൂ' എന്ന് പറയൂ."
            else:
                reply = (
                    f"Got your {figs.get('grievance_subject', 'ticket')}{amt_txt_en} ready.\n"
                    "Say 'Yes confirm' to file it safely."
                )
        elif intent == CopilotIntent.VOICE_ACTION.value:
            act = state.get("ui_action") or {}
            act_type = act.get("type")
            tab_raw = str(act.get("tab", "Home"))
            sub_raw = str(act.get("sub_tab") or "")
            tab_names = {
                "Home": {"kn": "ಮುಖಪುಟ", "hi": "होम स्क्रीन", "ml": "ഹോം പേജ്"},
                "Income": {"kn": "ಆದಾಯ ಪುಟ", "hi": "कमाई वाला पेज", "ml": "വരുമാന പേജ്"},
                "Plan": {"kn": "ಯೋಜನೆ ಪುಟ", "hi": "योजना वाला पेज", "ml": "പ്ലാൻ പേജ്"},
                "Ask AI": {"kn": "ಸಹಾಯಕ ಪುಟ", "hi": "सहायक पेज", "ml": "സഹായി പേജ്"},
                "Protect": {"kn": "ರಕ್ಷಣೆ ಪುಟ", "hi": "सुरक्षा पेज", "ml": "സുരക്ഷാ പേജ്"},
                "Profile": {"kn": "ಪ್ರೊಫೈಲ್ ಪುಟ", "hi": "प्रोफ़ाइल पेज", "ml": "പ്രൊഫൈൽ പേജ്"},
            }
            sub_names = {
                "twin": {"kn": "30 ದಿನದ ಯೋಜನೆ", "hi": "30 दिन की योजना", "ml": "30 ദിവസത്തെ പ്ലാൻ"},
                "whatif": {"kn": "ಮುಂದೇನಾಗಬಹುದು ಲೆಕ್ಕ", "hi": "क्या होगा अगर जांच", "ml": "സാഹചര്യ പരിശോധന"},
                "safe": {"kn": "ಸುರಕ್ಷಿತ ಖರ್ಚು", "hi": "सुरक्षित खर्च", "ml": "സുരക്ഷിത ചെലവ്"},
                "bills": {"kn": "ಬಿಲ್‌ಗಳು", "hi": "बिल और बचत", "ml": "ബില്ലുകൾ"},
                "scamshield": {"kn": "ಮೋಸ ರಕ್ಷಣೆ", "hi": "धोखाधड़ी सुरक्षा", "ml": "തട്ടിപ്പ് സുരക്ഷ"},
            }
            if act_type == "confirm_pending":
                reply = {
                    "kn": "ಸರಿ ಗೆಳೆಯ, ಈಗಲೇ ಸೇವ್ ಮಾಡುತ್ತಿದ್ದೇನೆ!",
                    "hi": "ठीक है दोस्त, अभी सेव कर रहा हूँ!",
                    "ml": "തീർച്ചയായും സുഹൃത്തേ, ഇപ്പോൾ സേവ് ചെയ്യുന്നു!",
                }.get(lang, "On it — saving that for you now!")
            elif act_type == "cancel_pending":
                reply = {
                    "kn": "ಪರವಾಗಿಲ್ಲ ಗೆಳೆಯ, ಬಿಟ್ಟಿದ್ದೇನೆ — ಏನೂ ಸೇವ್ ಆಗಿಲ್ಲ.",
                    "hi": "कोई बात नहीं दोस्त, छोड़ दिया — कुछ भी सेव नहीं हुआ।",
                    "ml": "സാരമില്ല സുഹൃത്തേ, ഒഴിവാക്കി — ഒന്നും സേവ് ചെയ്തിട്ടില്ല.",
                }.get(lang, "No worries, skipped it — nothing was saved.")
            elif act_type == "switch_language":
                target_l = str(act.get("language", lang)).lower()
                reply = {
                    "kn": "ಖಂಡಿತ! ಭಾಷೆಯನ್ನು ಕನ್ನಡಕ್ಕೆ ಬದಲಾಯಿಸಿದ್ದೇನೆ.",
                    "hi": "बिल्कुल! भाषा को हिन्दी में बदल दिया है।",
                    "ml": "തീർച്ചയായും! ഭാഷ മലയാളത്തിലേക്ക് മാറ്റിയിട്ടുണ്ട്.",
                }.get(target_l, f"Sure thing, switched voice to {target_l.upper()}.")
            elif act_type == "switch_profile":
                reply = {
                    "kn": "ಸರಿ ಗೆಳೆಯ, ಖಾತೆಯನ್ನು ಬದಲಾಯಿಸುತ್ತಿದ್ದೇನೆ.",
                    "hi": "ठीक है दोस्त, खाता बदल रहा हूँ।",
                    "ml": "ശരി സുഹൃത്തേ, അക്കൗണ്ട് മാറ്റുന്നുണ്ട്.",
                }.get(lang, f"Got it, switching over to {str(act.get('profile_query', '')).title()}.")
            elif act_type == "propose_obligation":
                amt_t = _say_rupees(act.get("amount"))
                days_n = act.get("due_days", 7)
                if lang == "kn":
                    reply = f"ಸರಿ ಗೆಳೆಯ — {days_n} ದಿನಗಳಲ್ಲಿ ಕಟ್ಟಬೇಕಾದ {amt_t} ಬಿಲ್ ಸಿದ್ಧವಾಗಿದೆ.\nಇದನ್ನು ಸೇರಿಸಲಾ?"
                elif lang == "hi":
                    reply = f"ठीक है दोस्त — {days_n} दिन में आने वाला {amt_t} का बिल तैयार है।\nक्या इसे जोड़ दूँ?"
                elif lang == "ml":
                    reply = f"ശരി സുഹൃത്തേ — {days_n} ദിവസത്തിനകം അടയ്ക്കേണ്ട {amt_t} ബിൽ തയ്യാറാണ്.\nഇത് ചേർക്കട്ടെ?"
                else:
                    reply = (
                        f"Got it — bill ready:\n"
                        f"• {act.get('title', 'Bill')}: {amt_t} (due in {days_n} days)\n"
                        "Should I add it?"
                    )
            elif act_type == "propose_reserve":
                amt_t = _say_rupees(act.get("target_amount"))
                if lang == "kn":
                    reply = f"ಒಳ್ಳೆಯ ಗುರಿ ಗೆಳೆಯ! {amt_t} ತುರ್ತು ನಿಧಿ ಗುರಿ ಇಡಲಾ?\nಸೇವ್ ಮಾಡಲು ಹೌದು ಎಂದು ಹೇಳಿ."
                elif lang == "hi":
                    reply = f"बढ़िया लक्ष्य दोस्त! {amt_t} का इमरजेंसी फंड सेट कर दूँ?\nसेव करने के लिए हाँ बोलें।"
                elif lang == "ml":
                    reply = f"നല്ല ലക്ഷ്യം സുഹൃത്തേ! {amt_t} കരുതൽ നിധി വെക്കട്ടെ?\nസേവ് ചെയ്യാൻ അതെ എന്ന് പറയൂ."
                else:
                    reply = f"Nice goal! Set emergency reserve to {amt_t}?\nSay yes to save."
            elif act_type == "navigate":
                if lang in ("kn", "hi", "ml"):
                    loc_target = (
                        sub_names.get(sub_raw, {}).get(lang)
                        or tab_names.get(tab_raw, {}).get(lang)
                        or tab_names["Home"][lang]
                    )
                    reply = {
                        "kn": f"ನಿಮಗಾಗಿ {loc_target} ತೆರೆಯುತ್ತಿದ್ದೇನೆ.",
                        "hi": f"आपके लिए {loc_target} खोल रहा हूँ।",
                        "ml": f"നിങ്ങൾക്കായി {loc_target} തുറക്കുന്നു.",
                    }[lang]
                else:
                    friendly_en = {
                        "log": "Income Log",
                        "history": "Income Overview",
                        "scan": "Receipt Scanner",
                        "csv": "CSV Import",
                        "twin": "30-Day Digital Twin",
                        "whatif": "What-If Simulator",
                        "safe": "Safe-to-Spend Plan",
                        "bills": "Bills & Reserve",
                        "scamshield": "ScamShield",
                        "copilot": "Ask AI",
                    }
                    label = friendly_en.get(sub_raw) or tab_raw
                    reply = f"Opening {label} for you."
            else:
                reply = {
                    "kn": "ಸಂಪೂರ್ಣವಾಗಿದೆ!",
                    "hi": "हो गया दोस्त!",
                    "ml": "പൂർത്തിയായി!",
                }.get(lang, "All done!")
        elif intent == CopilotIntent.EXPLAIN_TERM.value:
            if lang == "kn":
                reply = (
                    "ಇಎಂಐ ಎಂದರೆ ಪ್ರತಿ ತಿಂಗಳು ಕಟ್ಟಬೇಕಾದ ಸಾಲದ ಕಂತು.\n"
                    "• ನಿಮ್ಮ ದುಡಿಮೆಯಿಂದ ಇದು ಆರಾಮಾಗಿ ಕಟ್ಟಲು ಆಗುತ್ತದೆಯೇ ಎಂದು ನಾನು ನೋಡಿಕೊಳ್ಳುತ್ತೇನೆ."
                )
            elif lang == "hi":
                reply = (
                    "ईएमआई हर महीने चुकाई जाने वाली तय लोन किस्त होती है।\n"
                    "• मैं इसे आपके आने वाले बिलों में ट्रैक करता हूँ ताकि कमाई से आसानी से भर सके।"
                )
            elif lang == "ml":
                reply = (
                    "ഇഎംഐ എന്നാൽ എല്ലാ മാസവും അടയ്ക്കേണ്ട നിശ്ചിത വായ്പാ തവണയാണ്.\n"
                    "• നിങ്ങളുടെ വരുമാനം കൊണ്ട് ഇത് അടയ്ക്കാൻ സാധിക്കുമെന്ന് ഞാൻ ഉറപ്പാക്കും."
                )
            else:
                reply = (
                    "EMI is your fixed monthly loan payment (like for a bike).\n"
                    "• I track it under upcoming bills so your shifts cover it."
                )
        else:
            if lang == "kn":
                reply = (
                    "ನಮಸ್ಕಾರ ಗೆಳೆಯ! ನಾನು ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ?\n"
                    "• ಇಂದಿನ ಆದಾಯ ಅಥವಾ ಪೆಟ್ರೋಲ್ ಖರ್ಚು ಹೇಳಿ\n"
                    "• ಸುರಕ್ಷಿತ ಖರ್ಚು ಮತ್ತು ಬಿಲ್ ನೋಡಿ\n"
                    "• ಅನುಮಾನಾಸ್ಪದ ಸಂದೇಶ ಪರೀಕ್ಷಿಸಿ\n"
                    "• 30 ದಿನದ ಯೋಜನೆ ತೆರೆಯಿರಿ"
                )
            elif lang == "hi":
                reply = (
                    "नमस्ते दोस्त! बताओ क्या मदद करूँ?\n"
                    "• आज की कमाई या पेट्रोल खर्च बताओ\n"
                    "• सुरक्षित खर्च और बिल जांचो\n"
                    "• संदिग्ध संदेश की जांच करो\n"
                    "• 30 दिन की योजना खोलो"
                )
            elif lang == "ml":
                reply = (
                    "നമസ്കാരം സുഹൃത്തേ! എന്ത് സഹായമാണ് വേണ്ടത്?\n"
                    "• ഇന്നത്തെ വരുമാനമോ ഇന്ധന ചെലവോ പറയൂ\n"
                    "• സുരക്ഷിത ചെലവും ബില്ലുകളും നോക്കൂ\n"
                    "• സംശയാസ്പദ സന്ദേശം പരിശോധിക്കൂ\n"
                    "• 30 ദിവസത്തെ പ്ലാൻ തുറക്കൂ"
                )
            else:
                reply = (
                    "Hey friend! What can I help with?\n"
                    "• Log today's pay or fuel\n"
                    "• Check safe-to-spend & bills\n"
                    "• Scan a suspicious message\n"
                    "• Open your 30-day plan"
                )

        provider = resolve_active_llm_provider()
        if provider != "deterministic_fallback" and intent != CopilotIntent.VOICE_ACTION.value and (
            figs or intent in (CopilotIntent.GENERAL_HELP.value, CopilotIntent.EXPLAIN_TERM.value)
        ):
            prompt_figs = {
                k: v
                for k, v in figs.items()
                if not (
                    intent == CopilotIntent.RECORD_ENTRY.value
                    and k
                    in (
                        "proposed_earned_total",
                        "proposed_work_expenses_total",
                        "proposed_household_expenses_total",
                    )
                    and _as_decimal(v) == 0
                )
            }
            llm_reply, used = call_llm_json(
                system_prompt=(
                    "You are ShiftShield, a warm, supportive close friend helping a gig worker manage daily money. "
                    "STRICT SCRIPT & LANGUAGE RULE — output 100% EXCLUSIVELY in the target language:\n"
                    "- If Language is 'kn': write PURE Kannada script (ಕನ್ನಡ) ONLY — translate EVERY label, term, warning, and brand name (e.g. ಸ್ವಿಗ್ಗಿ, ಝೊಮ್ಯಾಟೊ, ಯುಪಿಐ, ಓಟಿಪಿ) into Kannada script. ZERO English words or Latin letters.\n"
                    "- If Language is 'hi': write PURE Devanagari Hindi (हिन्दी) ONLY — translate EVERY label, term, warning, and brand name (e.g. स्विगी, ज़ोमैटो, यूपीआई, ओटीपी) into Devanagari Hindi. ZERO English words or Latin letters.\n"
                    "- If Language is 'ml': write PURE Malayalam script (മലയാളം) ONLY — translate EVERY label, term, warning, and brand name (e.g. സ്വിഗ്ഗി, സൊമാറ്റോ, യുപിഐ, ഒടിപി) into Malayalam script. ZERO English words or Latin letters.\n"
                    "- If Language is 'en': write natural friendly English.\n"
                    "Format your output so it NEVER looks like one dense line: start with 1 short warm greeting/headline line, "
                    "followed by 2 to 4 short lines using '\\n' (with '• ' for items or figures, <= 240 chars total, no asterisks). "
                    "NEVER mention zero counts or zero amounts like '0 expense entries' or '0.00 INR', and write ₹ amounts with digits like ₹500 (never 'INR'). "
                    "For RECORD_ENTRY, ALWAYS keep the exact item and platform names from Fallback reply (e.g. Petrol, Dinner, Lunch, Swiggy) — NEVER generalize them into 'work expenses' or 'household'. "
                    "ONLY cite exact numbers from supporting_figures; NEVER invent or calculate new numbers."
                ),
                user_prompt=(
                    f"Language: {lang}\nIntent: {intent}\nUser message: {state['message']}\n"
                    f"Supporting figures: {prompt_figs}\nFallback reply: {reply}"
                ),
            )
            if llm_reply and isinstance(llm_reply.get("reply_text"), str) and llm_reply["reply_text"].strip():
                candidate = llm_reply["reply_text"].strip()
                # Guarantee zero English leakage when non-English native language is selected
                if lang in ("kn", "hi", "ml") and re.search(r"[A-Za-z]{2,}", candidate):
                    return {"reply_text": reply, "llm_provider_used": "deterministic_fallback"}
                return {"reply_text": candidate, "llm_provider_used": used}

        return {"reply_text": reply, "llm_provider_used": "deterministic_fallback"}

    builder = StateGraph(CopilotState)
    builder.add_node("intent_processor", intent_processor_node)
    builder.add_node("income_intelligence", income_intelligence_node)
    builder.add_node("financial_health", financial_health_node)
    builder.add_node("income_shock", income_shock_node)
    builder.add_node("scenario", scenario_node)
    builder.add_node("digital_twin", digital_twin_node)
    builder.add_node("daily_briefing", daily_briefing_node)
    builder.add_node("scam_check", scam_check_node)
    builder.add_node("bfsi_bundle", bfsi_bundle_node)
    builder.add_node("grievance_action", grievance_action_node)
    builder.add_node("voice_action", voice_action_node)
    builder.add_node("term_explainer", term_explainer_node)
    builder.add_node("general_help", general_help_node)
    builder.add_node("multilingual_journey", multilingual_journey_node)
    builder.add_node("response_agent", response_agent_node)

    builder.add_edge(START, "intent_processor")
    builder.add_conditional_edges(
        "intent_processor",
        route_from_supervisor,
        {
            "income_intelligence": "income_intelligence",
            "financial_health": "financial_health",
            "income_shock": "income_shock",
            "scenario": "scenario",
            "digital_twin": "digital_twin",
            "daily_briefing": "daily_briefing",
            "scam_check": "scam_check",
            "bfsi_bundle": "bfsi_bundle",
            "grievance_action": "grievance_action",
            "voice_action": "voice_action",
            "term_explainer": "term_explainer",
            "general_help": "general_help",
            "multilingual_journey": "multilingual_journey",
        },
    )
    for node_name in (
        "income_intelligence",
        "financial_health",
        "income_shock",
        "scenario",
        "digital_twin",
        "daily_briefing",
        "scam_check",
        "bfsi_bundle",
        "grievance_action",
        "voice_action",
        "term_explainer",
        "general_help",
        "multilingual_journey",
    ):
        builder.add_edge(node_name, "response_agent")
    builder.add_edge("response_agent", END)

    graph = builder.compile()
    final_state = graph.invoke(
        {
            "worker_id": str(worker.id),
            "message": request.message,
            "language": detected_lang,
            "available_cash": str(request.available_cash) if request.available_cash is not None else None,
            "expected_income": str(request.expected_income) if request.expected_income is not None else None,
            "intent": CopilotIntent.GENERAL_HELP.value,
            "extracted_params": {},
            "tool_traces": [],
            "supporting_figures": {},
            "proposed_earnings": [],
            "proposed_expenses": [],
            "requires_confirmation": False,
            "assumptions": [],
            "warnings": [],
            "data_provenance_notes": [],
            "reply_text": "",
            "llm_provider_used": "deterministic_fallback",
            "ui_action": None,
            "evidence_references": [],
            "clarification_needed": False,
        }
    )

    return CopilotQueryResponse(
        intent=CopilotIntent(final_state["intent"]),
        detected_language=final_state["language"],
        reply_text=final_state["reply_text"],
        requires_confirmation=final_state["requires_confirmation"],
        proposed_earnings=[ProposedEarningEntry(**e) for e in final_state["proposed_earnings"]],
        proposed_expenses=[ProposedExpenseEntry(**x) for x in final_state["proposed_expenses"]],
        tool_traces=[ToolExecutionTrace(**t) for t in final_state["tool_traces"]],
        supporting_figures=final_state["supporting_figures"],
        assumptions=final_state["assumptions"],
        warnings=final_state["warnings"],
        llm_provider_used=final_state["llm_provider_used"],
        data_provenance_notes=final_state["data_provenance_notes"],
        ui_action=final_state.get("ui_action"),
        evidence_references=final_state.get("evidence_references") or [],
        clarification_needed=bool(final_state.get("clarification_needed", False)),
    )


def confirm_proposed_entries(
    db: Session,
    *,
    worker: Worker,
    payload: CopilotConfirmEntriesRequest,
    idempotency_key: str | None = None,
) -> CopilotConfirmEntriesResponse:
    """Persist user-confirmed copilot-extracted earnings and expenses."""
    if not payload.confirmed:
        raise ValueError("Explicit confirmation is required before saving proposed entries")

    # Validate the entire batch before creating any sources or ledger rows.
    source_ids = {entry.source_id for entry in payload.earnings if entry.source_id is not None}
    owned_sources = {}
    if source_ids:
        rows = db.scalars(select(IncomeSource).where(
            IncomeSource.worker_id == worker.id, IncomeSource.id.in_(source_ids)
        ))
        owned_sources = {row.id: row for row in rows}
        if owned_sources.keys() != source_ids:
            raise ValueError("Referenced income source not found for worker")

    operation = claim_operation(db, worker.id, idempotency_key, payload)
    if operation and operation.result:
        return CopilotConfirmEntriesResponse(
            **operation.result, summary_after_save=_confirmation_summary(db, worker),
        )
    earnings, expenses = [], []

    for item in payload.earnings:
        source: IncomeSource | None = None
        if item.source_id is not None:
            source = owned_sources[item.source_id]
        else:
            source = db.scalar(
                select(IncomeSource).where(
                    IncomeSource.worker_id == worker.id,
                    IncomeSource.source_name.ilike(f"%{item.source_name}%"),
                )
            )
            if source is None:
                source = IncomeSource(
                    worker_id=worker.id,
                    source_name=item.source_name,
                    work_category="other",
                    connection_type="manual",
                    connection_status="active",
                )
                db.add(source)
                db.flush()

        earning = Earning(
            worker_id=worker.id,
            source_id=source.id,
            gross_amount=item.gross_amount,
            incentive_amount=item.incentive_amount,
            tip_amount=item.tip_amount,
            deduction_amount=item.deduction_amount,
            currency=item.currency,
            earned_at=item.earned_at,
            verification_status="manual",
            data_provenance="manual",
            notes=item.notes or "Confirmed from AI copilot entry",
        )
        earnings.append(earning)

    for exp_item in payload.expenses:
        expense = Expense(
            worker_id=worker.id,
            category=exp_item.category,
            amount=exp_item.amount,
            currency=exp_item.currency,
            expense_type=exp_item.expense_type.value,
            spent_at=exp_item.spent_at,
            source="voice_entry",
            data_provenance="manual",
            description=exp_item.description or "Confirmed from AI copilot entry",
        )
        expenses.append(expense)

    post_records(db, worker, earnings + expenses)
    saved_earning_ids = [record.id for record in earnings]
    saved_expense_ids = [record.id for record in expenses]

    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="copilot_entries_confirmed",
        resource_type="ledger",
        event_metadata={
            "saved_earnings_count": len(saved_earning_ids),
            "saved_expenses_count": len(saved_expense_ids),
        },
    )
    # Validate the new summary before committing the batch.
    db.flush()
    response = CopilotConfirmEntriesResponse(
        saved_earning_ids=saved_earning_ids,
        saved_expense_ids=saved_expense_ids,
        summary_after_save=_confirmation_summary(db, worker),
    )
    if operation:
        operation.result = response.model_dump(mode="json", exclude={"summary_after_save"})
    db.commit()
    return response


def _confirmation_summary(db: Session, worker: Worker):
    _w, _s, all_earnings, all_expenses, all_obs, all_res = _load_worker_ledger(db, worker.id)
    return calculate_net_earnings_summary(
        worker_id=worker.id,
        earnings=[
            EarningRecordInput(
                source_id=r.source_id,
                source_name=r.source.source_name,
                work_category=r.source.work_category,
                gross_amount=r.gross_amount,
                incentive_amount=r.incentive_amount,
                tip_amount=r.tip_amount,
                deduction_amount=r.deduction_amount,
                currency=r.currency,
                verification_status=r.verification_status,
                data_provenance=r.data_provenance,
            )
            for r in all_earnings
        ],
        expenses=[
            ExpenseRecordInput(
                category=x.category,
                amount=x.amount,
                currency=x.currency,
                expense_type=x.expense_type,
            )
            for x in all_expenses
        ],
        obligations=[
            ObligationInput(
                amount=o.amount,
                currency=o.currency,
                is_essential=o.is_essential,
                status=o.status,
            )
            for o in all_obs
        ],
        reserves=[ReserveInput(target_amount=g.target_amount, currency=g.currency) for g in all_res],
        is_synthetic_profile=worker.is_synthetic,
    )

