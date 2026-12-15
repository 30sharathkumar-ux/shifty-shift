"""Document extraction API endpoint for receipts and earnings screenshots."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
import sys

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session
from PIL import Image
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Worker
from app.schemas.extraction import DocumentExtractionResponse, DocumentFacts
from app.services.audit import record_audit_event
from app.services.document_extractor import (
    ExtractionConfigError,
    extract_document_transactions,
)

router = APIRouter(prefix="/extract", tags=["document-extraction"])

MAX_IMAGE_BYTES = 4 * 1024 * 1024
IMAGE_FORMATS = {"image/png": "PNG", "image/jpeg": "JPEG", "image/jpg": "JPEG", "image/webp": "WEBP"}


def validated_image(data: bytes, media_type: str) -> None:
    try:
        with Image.open(BytesIO(data), formats=[IMAGE_FORMATS[media_type]]) as image:
            if image.width * image.height > 12_000_000 or getattr(image, "n_frames", 1) != 1:
                raise ValueError("Unsupported image dimensions or frames")
            image.verify()
            # Force decoding as well. Some format verifiers only inspect headers.
        with Image.open(BytesIO(data), formats=[IMAGE_FORMATS[media_type]]) as image:
            image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(422) from None


def pdf_text(data: bytes) -> str:
    if not data.startswith(b"%PDF-"):
        raise HTTPException(422)
    try:
        result = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).resolve().parents[2] / "services" / "receipt_pdf.py")],
            input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, check=True,
        )
    except (subprocess.SubprocessError, OSError):
        raise HTTPException(422) from None
    if not result.stdout.strip():
        raise HTTPException(422, "This PDF has no readable text. Select an image or paste the relevant lines.")
    return result.stdout.decode()


@router.post("/document", response_model=DocumentExtractionResponse)
async def extract_from_document(
    document_type: str = Form(default="receipt"),
    document_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    allow_external_processing: bool = Form(default=False),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> DocumentExtractionResponse:
    """Extract proposed transactions with confidence scores from receipt/screenshot text or image."""
    image_bytes: bytes | None = None
    if document_type not in {"receipt", "earnings_screenshot", "settlement"}:
        raise HTTPException(422)
    if document_text and len(document_text.encode()) > 16384:
        raise HTTPException(413)
    if document_text and file:
        raise HTTPException(422)
    image_mime: str | None = None
    original: bytes | None = None

    if file is not None:
        content_type = (file.content_type or "").lower()
        if content_type not in {*IMAGE_FORMATS, "application/pdf"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Select a PNG, JPEG, WebP or PDF document",
            )
        try:
            original = await file.read(MAX_IMAGE_BYTES + 1)
        finally:
            await file.close()
        if len(original) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Uploaded document exceeds 4 MiB",
            )
        if content_type == "application/pdf":
            document_text = await run_in_threadpool(pdf_text, original)
        else:
            await run_in_threadpool(validated_image, original, content_type)
            if not allow_external_processing:
                raise HTTPException(403)
            image_bytes = original
            image_mime = "image/jpeg" if content_type == "image/jpg" else content_type

    try:
        result = await run_in_threadpool(
            extract_document_transactions,
            db,
            worker_id=current_worker.id,
            document_type=document_type,
            document_text=document_text,
            image_bytes=image_bytes,
            image_mime_type=image_mime,
        )
    except ExtractionConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Check the original, dates, private fields and INR amounts.",
        ) from exc

    merchants = [name for name in ("HPCL", "BPCL", "IOCL", "Shell", "Jio", "Airtel")
                 if re.search(r"\b" + name + r"\b", document_text or "", re.I)]
    result.facts = DocumentFacts(
        medium="ocr" if image_bytes else "pdf" if original else "pasted",
        merchant=merchants[0] if len(merchants) == 1 else None,
    )
    result.document_id = sha256(original or (document_text or "").strip().encode()).hexdigest()
    result.raw_extracted_text = ""
    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="document_extracted_for_review",
        resource_type="extraction",
        event_metadata={
            "document_type": document_type,
            "provider": result.extraction_provider,
            "item_count": len(result.items),
        },
    )
    db.commit()
    return result
