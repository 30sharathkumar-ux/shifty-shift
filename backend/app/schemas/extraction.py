"""Schemas for receipt and earnings screenshot extraction with confidence scores."""

from decimal import Decimal
from typing import Literal
import uuid

from pydantic import AwareDatetime, BaseModel, Field

from app.schemas.copilot import ProposedEarningEntry, ProposedExpenseEntry


class ExtractedTransactionPreview(BaseModel):
    item_kind: str  # earning, expense
    confidence_score: float = Field(ge=0.0, le=1.0)
    confidence_reasons: list[str] = Field(default_factory=list)
    potential_duplicate: bool = False
    duplicate_reason: str | None = None
    earning: ProposedEarningEntry | None = None
    expense: ProposedExpenseEntry | None = None


class SettlementPreview(BaseModel):
    base_earnings: Decimal | None = None
    incentives: Decimal | None = None
    bonuses: Decimal | None = None
    tips: Decimal | None = None
    deductions: Decimal | None = None
    expected_payout: Decimal | None = None
    expected_payout_at: AwareDatetime | None = None


class DocumentFacts(BaseModel):
    model_config = {"extra": "forbid"}
    medium: Literal["pasted", "pdf", "ocr"]
    merchant: Literal["HPCL", "BPCL", "IOCL", "Shell", "Jio", "Airtel"] | None = None


class DocumentExtractionResponse(BaseModel):
    facts: DocumentFacts | None = None
    settlement: SettlementPreview | None = None
    document_id: str | None = None
    document_type: str  # receipt, earnings_screenshot
    extraction_provider: str  # gemini, openai, deterministic_text_parser
    requires_review: bool = True
    raw_extracted_text: str
    items: list[ExtractedTransactionPreview] = Field(default_factory=list)
    proposed_earnings: list[ProposedEarningEntry] = Field(default_factory=list)
    proposed_expenses: list[ProposedExpenseEntry] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    worker_id: uuid.UUID
    estimated_total_amount: Decimal = Decimal("0.00")
