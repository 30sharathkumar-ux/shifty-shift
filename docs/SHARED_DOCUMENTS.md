# Phase 06 shared receipts and delivery settlements

Open **Income → Scan**. Paste relevant text or select one PDF, PNG, JPEG or WebP file. The Android share configuration also accepts these formats behind the existing opt-in flag. It stages one selected document without requesting extraction. Supported bank alerts still open Inbox. URLs and batches are excluded. The app uses the operating system share sheet and file picker and has no WhatsApp account or chat access.

Select **Delivery settlement** for a platform statement. Use one labeled field per line and write an explicit zero when a component does not apply.

```text
Fictional delivery platform
Earned date: 2026-12-10
Base earnings: INR 1000.00
Incentives: INR 75.00
Bonuses: INR 20.00
Tips: INR 12.50
Deductions: INR 35.00
Expected payout: INR 1072.50
Expected payout date: 2026-12-17
```

Verify the fields and choose the delivery platform. **Review in inbox** stages structured data. **Queue for review** uses the selected consented connection. **Confirm** posts the earning once. The ledger includes bonuses in incentives and the candidate retains the separate bonus. The stated expected amount must match the components and the expected date becomes the planned payout time. A settlement leaves the received timestamp empty. Import a separate payment alert as evidence of receipt. Missing components or conflicting amounts require correction before the earning can be queued. OCR results are unverified and low-confidence entries go through inbox review.

## Processing and consent

Text and selectable PDF text are parsed on the ShiftShield server. PDF uploads are limited to 4 MiB, ten pages, 16 KiB of extracted text and an eight-second parser process. Encrypted, malformed and image-only PDFs are rejected. For scanned pages, select an image or paste text. Images must decode as PNG, JPEG or WebP and are limited to 4 MiB, 12 megapixels and one frame.

**Allow external OCR for this image** authorizes transmission to the configured vision provider for the selected image. The authenticated multipart endpoint requires `allow_external_processing=true` before calling vision. PDF and pasted text do not use external processing. Known private codes are rejected in text extraction. Remove private information from images before approving external OCR. Raw files and text do not enter the review queue or application audit events.

The optional WhatsApp Business webhook was omitted, so webhook signature and replay checks do not apply. The inbox replay path has separate tests. Native share delivery remains unverified. [Known issues](KNOWN_ISSUES.md)

Phase 08 shows the fraction of preview checks met and retains a separate [evidence band](FINANCIAL_EXTRACTION.md). Missing dates and contradictory totals require corrected input. External OCR accepts only a bounded transcript for deterministic parsing. Confirmation keeps the existing imported provenance and worker consent checks. The server uses pypdf for selectable text and Pillow for image decoding and media validation. Neither requires a native mobile dependency.

## Verification commands

With the backend virtual environment selected, run `python -m pytest -q -W error --tb=short` from backend. Run `npm test`, `npm run typecheck` and `npx expo export --platform web` from mobile. The generated fictional PDF and images and mocked vision cover limits, consent, privacy, low confidence, payout reconciliation, replay and the absence of a received date. [Backend tests](../backend/tests/test_shared_documents.py)

With `SHIFT_TEST_POSTGRES` set to a disposable PostgreSQL instance whose user can create test databases, run `python -m pytest -q -W error --tb=short tests/test_ingestion.py tests/test_shared_documents.py`. All 17 passed on PostgreSQL 17.12. The tests run Alembic and check schema parity for each database before use. SQLite passed 94 tests with two PostgreSQL-only skips. The mobile suite passed 26 tests. Chrome verified file staging and discard, paste, confidence display, queueing and confirmation using a disposable SQLite API.
