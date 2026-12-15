"""ScamShield suspicious-message analyzer (Sections 7.7, 15, 18).

Deterministic rule-based pattern detection. Never labels any message definitively safe.
"""

import re

from app.schemas.safety import ScamIndicator, ScamShieldAnalyzeResponse


_RULES = [
    (
        "upi_pin_otp_request",
        "high",
        "Request for UPI PIN, OTP, CVV, or password",
        "Legitimate platforms, banks, and payment apps never ask you to share your UPI PIN, OTP, CVV, or password.",
        re.compile(r"\b(upi\s*pin|pin|otp|cvv|mpin|password|passcode)\b", re.IGNORECASE),
    ),
    (
        "unlock_fee_or_collect_request",
        "high",
        "Payment or fee requested to unblock account or receive payout",
        "Requests to pay a small fee, verify a collect request, or enter your PIN to receive money are common UPI/payout scams.",
        re.compile(
            r"(pay\s*(?:₹|rs\.?|inr)?\s*\d+.*\b(unblock|unlock|verify|activate|receive|claim)\b)|"
            r"\b(unblock|unlock|kyc\s*fee|verification\s*fee|collect\s*request|scan\s*qr\s*to\s*receive)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "remote_access_request",
        "high",
        "Request to install screen-sharing or remote-access software",
        "Remote access apps allow scammers to view your screen, OTPs, and payment apps.",
        re.compile(r"\b(anydesk|teamviewer|quicksupport|screen\s*share|remote\s*access)\b", re.IGNORECASE),
    ),
    (
        "artificial_urgency",
        "medium",
        "Urgency or account-suspension threat",
        "Scam messages often pressure you to act immediately or threaten account/wallet suspension within minutes or hours.",
        re.compile(
            r"\b(urgent|immediately|within\s*\d+\s*(?:min|minutes|hour|hours)|"
            r"account\s*(?:blocked|suspended|frozen|deactivated)|kyc\s*expired|last\s*warning)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "brand_impersonation_cue",
        "medium",
        "Financial brand or platform reference paired with action request",
        "Verify messages claiming to be from Paytm, a bank, RBI, or a gig platform only inside the official app.",
        re.compile(
            r"\b(paytm|rbi|npci|upi\s*team|bank\s*manager|swiggy\s*support|zomato\s*support|uber\s*support)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "suspicious_link",
        "medium",
        "URL or shortened link in message",
        "Unrecognized links or URL shorteners can lead to phishing pages; avoid tapping links in unsolicited messages.",
        re.compile(r"(https?://\S+|\b(?:bit\.ly|tinyurl\.com|t\.co|rb\.gy)/\S+)", re.IGNORECASE),
    ),
]


def analyze_suspicious_message(message_text: str) -> ScamShieldAnalyzeResponse:
    """Inspect message text for common scam indicators without guaranteeing safety."""
    indicators: list[ScamIndicator] = []
    for code, severity, title, explanation, pattern in _RULES:
        match = pattern.search(message_text)
        if match:
            indicators.append(
                ScamIndicator(
                    code=code,
                    severity=severity,
                    title=title,
                    explanation=explanation,
                    matched_evidence=match.group(0)[:80],
                )
            )

    high_count = sum(1 for ind in indicators if ind.severity == "high")
    if high_count > 0:
        status = "high_risk_indicators"
    elif indicators:
        status = "suspicious_indicators"
    else:
        status = "no_known_indicators_found"

    recommended_steps = [
        "Never share your UPI PIN, OTP, CVV, or app password with anyone.",
        "Do not send money, approve collect requests, or scan a QR code to receive a payout or unblock an account.",
        "Do not install screen-sharing apps (such as AnyDesk or TeamViewer) for support callers.",
        "Check your account status directly inside the official platform or payment app rather than via message links.",
    ]

    official_reporting_guidance = [
        "Verify directly using the Help/Support section inside your official Paytm, bank, or gig-platform app.",
        "If you suspect fraud or shared sensitive details, contact your bank immediately and report via India's Cybercrime Helpline (1930) or https://cybercrime.gov.in/.",
    ]

    if indicators:
        disclaimer = (
            f"Detected {len(indicators)} suspicious indicator(s) based on message text patterns. "
            "Verify independently through official channels."
        )
    else:
        disclaimer = (
            "No known scam indicators matched in this text, but automated text checks cannot guarantee "
            "that a message is safe. Always verify unexpected payment or account requests independently."
        )

    return ScamShieldAnalyzeResponse(
        assessment_status=status,
        is_guaranteed_safe=False,
        indicators=indicators,
        recommended_steps=recommended_steps,
        official_reporting_guidance=official_reporting_guidance,
        disclaimer=disclaimer,
    )
