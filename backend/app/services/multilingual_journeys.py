"""Multilingual complete financial journeys and clarification helpers (Phase 24)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
import re
from typing import Any

from sqlalchemy.orm import Session

from app.mcp.copilot_adapter import CopilotMCPAdapter, format_rupee_amount
from app.models.tables import Worker
from app.schemas.copilot import CopilotIntent, ToolExecutionTrace
from app.services.financial_engine import quantize_money


EXTRA_KN_MARKERS = ("ivattu", "hesaru", "dudime", "baki", "ulidide", "rakshane", "vime")
EXTRA_HI_MARKERS = ("aaj", "kamai", "bima", "bachat", "kitne din", "kahan", "atka", "hisab")
EXTRA_ML_MARKERS = ("innathe", "varumanam", "ethra", "divasam", "baki", "suraksha")

_AMBIGUOUS_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)\s*(?:/|or|ya|athava|allenkil|-)\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)",
    flags=re.IGNORECASE,
)
_AMBIGUOUS_DATE_RE = re.compile(
    r"\b(?:today|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday|ivattu|ninne|aaj|kal|innale|innu)\s+"
    r"(?:or|ya|athava|allenkil)\s+"
    r"(?:today|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday|ivattu|ninne|aaj|kal|innale|innu)\b",
    flags=re.IGNORECASE,
)


@dataclass
class JourneyMatch:
    journey: str | None
    confidence: Decimal
    clarification_reason: str | None = None
    candidate_amounts: list[str] = field(default_factory=list)
    candidate_dates: list[str] = field(default_factory=list)


def detect_multilingual_journey(message: str) -> JourneyMatch:
    """Detect structured multilingual financial journeys or ambiguity needing clarification."""
    text = message.strip()
    lowered = text.lower()

    amt_pair = _AMBIGUOUS_AMOUNT_RE.search(lowered)
    date_pair = _AMBIGUOUS_DATE_RE.search(lowered)
    if amt_pair or date_pair or any(
        k in lowered
        for k in ("maybe around", "not sure whether", "gottilla", "pata nahi", "ariyilla", "around rs")
    ):
        c_amts = [amt_pair.group(1), amt_pair.group(2)] if amt_pair else []
        c_dates = [date_pair.group(0)] if date_pair else []
        return JourneyMatch(
            journey="clarify_ambiguous",
            confidence=Decimal("0.92"),
            clarification_reason="Ambiguous amount or date in utterance",
            candidate_amounts=c_amts,
            candidate_dates=c_dates,
        )

    # Vague entry attempt without any numeric amount
    if (
        any(k in lowered for k in ("log my shift", "record my earning", "add my income", "entry madu", "kamai likho", "varumanam cherkku"))
        and not re.search(r"\d", lowered)
    ):
        return JourneyMatch(
            journey="clarify_ambiguous",
            confidence=Decimal("0.88"),
            clarification_reason="Missing numeric amount for ledger entry",
        )

    if any(
        k in lowered
        for k in (
            "pending payout",
            "pending settlement",
            "settlement status",
            "unpaid payout",
            "delayed payout",
            "settlement dispute",
            "payout status",
            "atka",
            "payout baki",
            "settlement baki",
            "ಪೇಔಟ್",
            "पेआउट",
            "സെറ്റിൽമെന്റ്",
        )
    ) and "income summary" not in lowered:
        return JourneyMatch(journey="settlement_dispute", confidence=Decimal("0.95"))

    if any(
        k in lowered
        for k in (
            "insurance coverage",
            "my coverage",
            "my policies",
            "bima",
            "vime",
            "accident cover",
            "health cover",
            "policy expiry",
            "coverage check",
            "ವಿಮೆ",
            "बीमा",
            "ഇൻഷുറൻസ്",
        )
    ):
        return JourneyMatch(journey="coverage_lookup", confidence=Decimal("0.94"))

    if any(
        k in lowered
        for k in (
            "runway",
            "reserve days",
            "how many days",
            "kitne din",
            "eshtu dina",
            "ethra divasam",
            "savings progress",
            "emergency fund",
            "emergency reserve",
            "bachat",
            "ಬಚತ್",
            "ಬ್ಯಾಕ್ಅಪ್",
            "बचत",
            "കരുതൽ",
        )
    ) and not any(k in lowered for k in ("set reserve", "add reserve", "what if")):
        return JourneyMatch(journey="savings_runway", confidence=Decimal("0.93"))

    return JourneyMatch(journey=None, confidence=Decimal("0.00"))


def execute_multilingual_journey(
    db: Session,
    *,
    worker: Worker,
    language: str,
    match: JourneyMatch,
    adapter: CopilotMCPAdapter | None = None,
) -> dict[str, Any]:
    """Execute a Phase 24 financial journey via scoped MCP tools and deterministic formatting."""
    lang = language if language in ("en", "kn", "hi", "ml") else "en"
    mcp = adapter or CopilotMCPAdapter()
    traces: list[dict] = []
    figures: dict[str, str] = {"journey_confidence": str(match.confidence)}
    evidence_refs: list[str] = []
    assumptions: list[str] = []
    warnings: list[str] = []

    if match.journey == "clarify_ambiguous":
        amts = " / ".join(format_rupee_amount(a) for a in match.candidate_amounts) if match.candidate_amounts else ""
        dates = ", ".join(match.candidate_dates) if match.candidate_dates else ""
        detail_bits = [b for b in (amts, dates) if b]
        detail_str = f" ({'; '.join(detail_bits)})" if detail_str_ready(detail_bits) else ""

        if lang == "kn":
            reply = f"ಕ್ಷಮಿಸಿ, ನಿಖರ ಮೊತ್ತ ಅಥವಾ ದಿನಾಂಕ ಸ್ಪಷ್ಟವಾಗಿಲ್ಲ{detail_str}. ದಯವಿಟ್ಟು ನಿಖರ ಸಂಖ್ಯೆ ಮತ್ತು ದಿನಾಂಕ ತಿಳಿಸಿ — ಖಚಿತಪಡಿಸದೆ ನಾನು ಸೇವ್ ಮಾಡುವುದಿಲ್ಲ."
        elif lang == "hi":
            reply = f"माफ़ कीजिए, सही रकम या तारीख़ साफ़ नहीं है{detail_str}। कृपया पक्की रकम और तारीख़ बताएं — बिना पुष्टि के मैं सेव नहीं करूँगा।"
        elif lang == "ml":
            reply = f"ക്ഷമിക്കണം, കൃത്യമായ തുകയോ തീയതിയോ വ്യക്തമല്ല{detail_str}. ദയവായി കൃത്യമായ തുകയും തീയതിയും പറയൂ — സ്ഥിരീകരിക്കാതെ ഞാൻ സേവ് ചെയ്യില്ല."
        else:
            reply = f"I want to be exact before saving — could you confirm the exact amount or date{detail_str}? Nothing has been saved yet."

        figures["clarification_reason"] = match.clarification_reason or "Ambiguous input"
        traces.append(
            ToolExecutionTrace(
                tool_name="clarify_ambiguous_input",
                arguments={"language": lang, "candidates": detail_bits},
                summary="Requested worker clarification without writing to ledger.",
            ).model_dump()
        )
        return {
            "intent": CopilotIntent.GENERAL_HELP.value,
            "clarification_needed": True,
            "requires_confirmation": False,
            "reply_text": reply,
            "tool_traces": traces,
            "supporting_figures": figures,
            "evidence_references": [],
            "assumptions": ["No ledger records created until unambiguous confirmation."],
            "warnings": warnings,
            "ui_action": None,
        }

    if match.journey == "settlement_dispute":
        s_res = mcp.invoke(
            db,
            worker,
            intent=CopilotIntent.GRIEVANCE_ACTION.value,
            tool_name="get_pending_settlements",
            arguments={},
            raise_on_auth_error=False,
        )
        g_res = mcp.invoke(
            db,
            worker,
            intent=CopilotIntent.GRIEVANCE_ACTION.value,
            tool_name="get_disputed_transactions",
            arguments={},
            raise_on_auth_error=False,
        )
        if not s_res.ok:
            warnings.append(s_res.error_message or "Could not load settlement status.")
            return _tool_failure_payload(
                lang=lang,
                intent=CopilotIntent.GRIEVANCE_ACTION.value,
                traces=traces,
                warnings=warnings,
                error_msg=s_res.error_message,
            )

        rows = (s_res.data or {}).get("settlements", [])
        pending_rows = [
            r
            for r in rows
            if r.get("status") in ("pending", "partially_received", "overdue", "disputed")
        ]
        pending_total = sum(
            (Decimal(str(r.get("difference", "0.00"))) for r in pending_rows),
            Decimal("0.00"),
        )
        case_count = int((g_res.data or {}).get("count", 0)) if g_res.ok else 0

        figures["pending_settlements_count"] = str(len(pending_rows))
        figures["pending_settlements_total"] = f"{quantize_money(pending_total)} INR"
        figures["open_grievance_cases"] = str(case_count)
        evidence_refs.extend(s_res.evidence_references)
        if g_res.ok:
            evidence_refs.extend(g_res.evidence_references)
        traces.append(
            ToolExecutionTrace(
                tool_name="mcp:get_pending_settlements",
                arguments={},
                summary=f"{len(pending_rows)} pending settlement(s), {case_count} grievance case(s).",
            ).model_dump()
        )
        pend_txt = format_rupee_amount(pending_total)
        if lang == "kn":
            reply = (
                f"ಬಾಕಿ ಇರುವ ಪೇಔಟ್ ವಿವರ:\n"
                f"• ಬಾಕಿ ಪೇಔಟ್‌ಗಳು: {len(pending_rows)} ({pend_txt})\n"
                f"• ತೆರೆದ ದೂರುಗಳು: {case_count}"
            )
        elif lang == "hi":
            reply = (
                f"आपके बकाया पेआउट की स्थिति:\n"
                f"• बकाया पेआउट: {len(pending_rows)} ({pend_txt})\n"
                f"• खुले विवाद केस: {case_count}"
            )
        elif lang == "ml":
            reply = (
                f"നിങ്ങളുടെ പെൻഡിംഗ് പേഔട്ട് വിവരങ്ങൾ:\n"
                f"• ബാക്കിയുള്ള പേഔട്ടുകൾ: {len(pending_rows)} ({pend_txt})\n"
                f"• പരാതി കേസുകൾ: {case_count}"
            )
        else:
            reply = (
                f"Pending settlement status:\n"
                f"• Pending settlements: {len(pending_rows)} ({pend_txt})\n"
                f"• Dispute / grievance cases: {case_count}"
            )

        return {
            "intent": CopilotIntent.GRIEVANCE_ACTION.value,
            "clarification_needed": False,
            "requires_confirmation": False,
            "reply_text": reply,
            "tool_traces": traces,
            "supporting_figures": figures,
            "evidence_references": list(dict.fromkeys(evidence_refs)),
            "assumptions": ["No grievance or external dispute submitted automatically; read-only lookup only."],
            "warnings": warnings,
            "ui_action": {"type": "navigate", "tab": "Income", "sub_tab": "history"},
        }

    if match.journey == "coverage_lookup":
        cov_res = mcp.invoke(
            db,
            worker,
            intent=CopilotIntent.BFSI_BUNDLE.value,
            tool_name="get_insurance_coverage",
            arguments={},
            raise_on_auth_error=False,
        )
        if not cov_res.ok:
            warnings.append(cov_res.error_message or "Could not load insurance coverage.")
            return _tool_failure_payload(
                lang=lang,
                intent=CopilotIntent.BFSI_BUNDLE.value,
                traces=traces,
                warnings=warnings,
                error_msg=cov_res.error_message,
            )

        data = cov_res.data or {}
        policies = data.get("policies", [])
        active_cnt = sum(1 for p in policies if p.get("expiry_status") in ("active", "expiring_soon"))
        expiring_cnt = int(data.get("expiring_soon_count", 0))
        claims_cnt = len(data.get("claims", []))

        figures["insurance_policies_total"] = str(len(policies))
        figures["insurance_policies_active"] = str(active_cnt)
        figures["insurance_expiring_soon"] = str(expiring_cnt)
        figures["insurance_claims_count"] = str(claims_cnt)
        evidence_refs.extend(cov_res.evidence_references)
        traces.append(
            ToolExecutionTrace(
                tool_name="mcp:get_insurance_coverage",
                arguments={},
                summary=f"{len(policies)} policy record(s), {expiring_cnt} expiring soon.",
            ).model_dump()
        )
        if lang == "kn":
            reply = (
                f"ನಿಮ್ಮ ವಿಮೆ ರಕ್ಷಣೆ ವಿವರ:\n"
                f"• ದಾಖಲಾದ ಪಾಲಿಸಿಗಳು: {len(policies)} (ಸಕ್ರಿಯ: {active_cnt})\n"
                f"• ಶೀಘ್ರ ಮುಕ್ತಾಯವಾಗುವವು: {expiring_cnt} | ಕ್ಲೈಮ್‌ಗಳು: {claims_cnt}"
            )
        elif lang == "hi":
            reply = (
                f"आपकी बीमा सुरक्षा की जानकारी:\n"
                f"• दर्ज पॉलिसी: {len(policies)} (सक्रिय: {active_cnt})\n"
                f"• जल्द समाप्त होने वाली: {expiring_cnt} | क्लेम: {claims_cnt}"
            )
        elif lang == "ml":
            reply = (
                f"നിങ്ങളുടെ ഇൻഷുറൻസ് കവറേജ് വിവരങ്ങൾ:\n"
                f"• പോളിസികൾ: {len(policies)} (സജീവം: {active_cnt})\n"
                f"• ഉടൻ കാലാവധി തീരുന്നത്: {expiring_cnt} | ക്ലെയിമുകൾ: {claims_cnt}"
            )
        else:
            reply = (
                f"Insurance coverage summary:\n"
                f"• Policies recorded: {len(policies)} (active: {active_cnt})\n"
                f"• Expiring soon: {expiring_cnt} | Claim drafts/records: {claims_cnt}"
            )
        assumptions.append("Coverage status reflects recorded partner/employer/government entries; verify directly before filing.")
        return {
            "intent": CopilotIntent.BFSI_BUNDLE.value,
            "clarification_needed": False,
            "requires_confirmation": False,
            "reply_text": reply,
            "tool_traces": traces,
            "supporting_figures": figures,
            "evidence_references": list(dict.fromkeys(evidence_refs)),
            "assumptions": assumptions,
            "warnings": warnings,
            "ui_action": {"type": "navigate", "tab": "Profile"},
        }

    # savings_runway journey
    run_res = mcp.invoke(
        db,
        worker,
        intent=CopilotIntent.SAFE_TO_SPEND.value,
        tool_name="get_financial_runway",
        arguments={},
        raise_on_auth_error=False,
    )
    goal_res = mcp.invoke(
        db,
        worker,
        intent=CopilotIntent.SAFE_TO_SPEND.value,
        tool_name="get_savings_progress",
        arguments={},
        raise_on_auth_error=False,
    )
    if not run_res.ok:
        warnings.append(run_res.error_message or "Could not compute savings runway.")
        return _tool_failure_payload(
            lang=lang,
            intent=CopilotIntent.SAFE_TO_SPEND.value,
            traces=traces,
            warnings=warnings,
            error_msg=run_res.error_message,
        )

    rdata = run_res.data or {}
    reserve_raw = rdata.get("available_reserve_total", "0.00")
    reserve_str = format_rupee_amount(reserve_raw)
    daily_ess_raw = rdata.get("daily_essential_outflow", "0.00")
    daily_ess_str = format_rupee_amount(daily_ess_raw)
    est_days = rdata.get("estimated_runway_days")
    runway_status = str(rdata.get("runway_status", "unknown"))

    figures["available_reserve"] = f"{reserve_raw} INR"
    figures["daily_essential_outflow"] = f"{daily_ess_raw or '0.00'} INR"
    figures["estimated_runway_days"] = str(est_days) if est_days is not None else "unknown"
    figures["runway_status"] = runway_status
    evidence_refs.extend(run_res.evidence_references)
    if goal_res.ok:
        evidence_refs.extend(goal_res.evidence_references)
        figures["savings_goals_count"] = str(len((goal_res.data or {}).get("goals", [])))
    traces.append(
        ToolExecutionTrace(
            tool_name="mcp:get_financial_runway",
            arguments={},
            summary=f"Runway status={runway_status}, estimated_days={figures['estimated_runway_days']}",
        ).model_dump()
    )

    days_lbl = f"{est_days}" if est_days is not None else "unknown"
    if lang == "kn":
        reply = (
            f"ನಿಮ್ಮ ಉಳಿತಾಯ ಮತ್ತು ರನ್‌ವೇ:\n"
            f"• ಲಭ್ಯ ಮೀಸಲು ಹಣ: {reserve_str}\n"
            f"• ದಿನದ ಅಗತ್ಯ ಖರ್ಚು: {daily_ess_str}\n"
            f"• ಅಂದಾಜು ದಿನಗಳು: {days_lbl}"
        )
    elif lang == "hi":
        reply = (
            f"आपकी बचत और रनवे हिसाब:\n"
            f"• उपलब्ध इमरजेंसी बचत: {reserve_str}\n"
            f"• रोज़ाना ज़रूरी खर्च: {daily_ess_str}\n"
            f"• अनुमानित दिन: {days_lbl}"
        )
    elif lang == "ml":
        reply = (
            f"നിങ്ങളുടെ കരുതൽ നിധിയും ദിവസങ്ങളും:\n"
            f"• ലഭ്യമായ കരുതൽ തുക: {reserve_str}\n"
            f"• പ്രതിദിന അവശ്യ ചെലവ്: {daily_ess_str}\n"
            f"• ഏകദേശ ദിവസങ്ങൾ: {days_lbl}"
        )
    else:
        reply = (
            f"Savings & financial runway:\n"
            f"• Available reserve: {reserve_str}\n"
            f"• Daily essentials: {daily_ess_str}\n"
            f"• Estimated runway days: {days_lbl}"
        )

    return {
        "intent": CopilotIntent.SAFE_TO_SPEND.value,
        "clarification_needed": False,
        "requires_confirmation": False,
        "reply_text": reply,
        "tool_traces": traces,
        "supporting_figures": figures,
        "evidence_references": list(dict.fromkeys(evidence_refs)),
        "assumptions": list(rdata.get("assumptions") or []),
        "warnings": warnings,
        "ui_action": {"type": "navigate", "tab": "Plan", "sub_tab": "bills"},
    }


def detail_str_ready(bits: list[str]) -> bool:
    return bool(bits and any(b.strip() for b in bits))


def _tool_failure_payload(
    *,
    lang: str,
    intent: str,
    traces: list[dict],
    warnings: list[str],
    error_msg: str | None,
) -> dict[str, Any]:
    if lang == "kn":
        reply = "ಕ್ಷಮಿಸಿ, ದಾಖಲೆಗಳಿಂದ ನಿಖರ ವಿವರಗಳನ್ನು ಪಡೆಯಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಯಾವುದೇ ಅಂದಾಜು ಮೊತ್ತ ತೋರಿಸುತ್ತಿಲ್ಲ."
    elif lang == "hi":
        reply = "माफ़ कीजिए, सिस्टम से पक्का डेटा अभी नहीं मिल पाया। कोई अंदाज़न रकम नहीं दिखाई जा रही है।"
    elif lang == "ml":
        reply = "ക്ഷമിക്കണം, വിവരങ്ങൾ ലഭ്യമായില്ല. ഉറപ്പില്ലാത്ത തുകകൾ കാണിക്കുന്നില്ല."
    else:
        reply = "I could not verify the live figures from ShiftShield tools right now, so I have not estimated any amounts."
    traces.append(
        ToolExecutionTrace(
            tool_name="mcp:tool_error_abstention",
            arguments={},
            summary=error_msg or "Abstained from numeric answer due to MCP failure.",
        ).model_dump()
    )
    return {
        "intent": intent,
        "clarification_needed": False,
        "requires_confirmation": False,
        "reply_text": reply,
        "tool_traces": traces,
        "supporting_figures": {},
        "evidence_references": [],
        "assumptions": ["Abstained rather than estimating missing values."],
        "warnings": warnings,
        "ui_action": None,
    }
