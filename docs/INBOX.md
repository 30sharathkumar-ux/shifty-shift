# Phase 03 · Import inbox

[Backend queue](../backend/app/services/ingestion.py) · [Connector interface](../backend/app/integrations/connectors.py) · [Review UI](../mobile/src/screens/InboxPanel.tsx) · [Integration tests](../backend/tests/test_ingestion.py)

The separate Phase 04 staging connector uses these queue contracts. [Gmail setup and fixtures](GMAIL.md)

Phase 05 adds a local preview for pasted and Android-shared bank alerts. Approved fields use the same message queue. [Selected SMS and build setup](SELECTED_SMS.md)

Phase 07 adds user-selected bank statements and simulated deposit retrieval in **Income → Inbox**. Both use scoped consent, the durable queue, and versioned candidate review. [Bank evidence and simulated AA](BANK_AND_AA.md)

## Phase 09 reconciliation

**Confirm** checks the latest posted events. Choose **Link to this transaction** to add evidence once or **Keep separate and post** for a different payment. A contradictory match cannot be linked. For CSV fingerprint conflicts, use **Compare possible duplicates in inbox**. **Review matches** opens posted evidence, reversible decisions, partial receipt allocations and history. [Rules, worked example and API](RECONCILIATION.md)

## Phase 08 review

**Show evidence** expands the parser version and origins of each normalized field. **Correct classification** displays only applicable choices. **Confirm as** posts the chosen classification once. Optional one-time AI assistance for eligible bank descriptions and permission to evaluate corrections are independent. [Sample, API and privacy boundaries](FINANCIAL_EXTRACTION.md)

## Run the demo

Use the local synthetic login. Start the API and Expo as usual. The API starts the worker when the local demo is enabled. No mailbox, device permission, API key or external worker process is needed.

1. In **Income → Inbox**, select a demo platform with granted consent and choose **Connect demo source**. A source created from Platforms also has a consent record.
2. Choose **Retry examples → Fail once** on a fresh connection. The first attempt schedules a retry. The second delivers a ₹245.50 fuel expense. Confirm it to add one expense or reject it to leave the ledger untouched.
3. Choose **Sync sample** again to see a ₹850 payout receipt. Confirming this item adds no earnings. After the second page, the sample is up to date.
4. Use **Selected SMS → Use sample → Preview locally → Approve and queue**. Repeating the same example reuses its existing candidate, even after review. Try **Permanent failure** to see a failed job and the reason category.
5. From **CSV**, preview the sample and select **Review ready rows in inbox**. From **Scan**, extract the sample receipt and choose **Review in inbox**. Select **Queue for review** for either preview. Check the amounts before confirming. The separate direct-save controls retain their existing immediate posting behavior.
6. To test cancellation last, disconnect a demo source and select **Stop imports**. Pending candidates may still be rejected. That connection is terminal, so use a different source to run a new demonstration.

[Example of a successful retry awaiting review](fixtures/inbox-review.png)

## Contracts

All routes use the authenticated worker under `/api/v1`. Job submission requires an `Idempotency-Key` header and returns 202 with the job ID and status. Use a fresh opaque key per intent. For transport retries keep the key, connection and request body unchanged. Changed content with an existing job key returns 409. Schema version 1 and the existing [ledger review rules](data-contracts.md) apply.

| Route | Behavior |
|---|---|
| POST /connections/{id}/sync | One bounded connector page. Optional scenario is normal, transient or permanent. |
| GET /connections/{id}/health | Ready, expired, unavailable or revoked, plus last successful sync and whether another fixture page exists. |
| POST /connections/{id}/revoke | Revoke locally, cancel queued, running and retrying jobs, clear their payloads, then invoke the connector's revoke operation. Consent revocation follows the same path. |
| POST /inbox/jobs | Submit an approved SMS preview, document selection, CSV batch or legacy fixture message. |
| GET /inbox/jobs | Worker-scoped history, optionally filtered by connection_id. Default 50, maximum 100 per page. |
| GET /inbox/jobs/{id} | Attempts, next availability, processed count, safe error category and completion time. Private payloads, cursors and lease IDs are excluded. |
| GET /inbox/candidates | Optional connection_id and review_state filters. An earning breakdown includes gross, incentive, tip, deduction and optional payout time. |
| POST /earnings/import/commit | With connection_id and confirmed=true, queue ready INR rows for individual review. Omit connection_id for the original 201 immediate commit. |
| POST /extract/document | The preview includes a content-derived document_id. The client sends only selected transaction fields and that ID to the queue. |

Example message body, substituting the connection and source UUIDs from the demo account

```json
{
  "schema_version": 1,
  "kind": "message",
  "connection_id": "00000000-0000-0000-0000-000000000003",
  "source_id": "00000000-0000-0000-0000-000000000004",
  "text": "Fuel paid INR 325.50 on 2026-12-13 ref demo-03"
}
```

The local parser accepts a single controlled financial line starting with Fuel, Petrol, Repair, Grocery, Earnings or Payout received. Include an INR amount and YYYY-MM-DD date. Give distinct transactions distinct references. Without a reference, identical kind, amount text and date share an identity within the connection. Only earnings require a source. Unknown formats, additional prose and private codes fail validation. This is a narrow fixture parser with no automatic inbox access.

## Durability and privacy

- Revision [0005_ingestion_jobs](../backend/alembic/versions/0005_ingestion_jobs.py) adds a table with a same-worker connection foreign key and a unique worker/key digest. Event deduplication separately uses the connection, worker and external event ID. The same event with conflicting financial content stops the batch. The processed count includes recognized replays.
- The scheduler polls every second and processes up to four jobs per tick. A conditional update reserves a 45-second lease and increments the attempt counter. Expired leases are reclaimable. Success requires the current lease. Transient failures wait 2 then 4 seconds. The third failure or lease expiry ends in dead_letter. Permanent failures go there immediately. Dispatch a new request after resolving the cause. The failed job remains visible.
- Each attempt rechecks synthetic ownership, consent, scope, source and expiry. The runner and revocation serialize on the connection. A batch already holding the lock can finish before revocation commits. After revocation, no further collection or confirmation is allowed. Evidence, pending candidates, cursor advancement and completion commit together. A stale cursor cannot consume the next page. Failed pages roll back in full.
- POST /inbox/jobs accepts a declared JSON body up to 320 KiB. A selected message is limited to 2 KiB. CSV review accepts up to 256 KiB and 100 rows, using the existing preview classifier. The separate extraction preview accepts 16 KiB of text or 4 MiB of image data. Its sample text path uses the deterministic extractor. Configured image OCR remains optional.
- Raw messages, document text, images, file names and CSV notes never enter the job table. Pending jobs hold only sanitized financial fields or a fixture scenario. Completion, cancellation and dead-letter transitions erase payloads and job cursors. Job records retain digests, IDs, counts, dates and controlled error categories. Existing evidence has a 30-day access cutoff. Phase 10 clears optional evidence details after expiry or on owner request. [TrustLedger retention](TRUST_LEDGER.md)
- Use `alembic upgrade head` on managed stores after backing up and stopping writers. The unversioned SQLite demo creates the new table at startup. Downgrade to 0004 is allowed only when the job table is empty. With job history, preserve the database and roll forward. Never delete job history to force a downgrade.

Run `python -m pytest -q -W error tests/test_ingestion.py` in backend. Coverage includes interrupted batch rollback, lease recovery, bounded retries, duplicate delivery, filtering, isolation, both revocation paths and confirmation using CSV and document fixtures. The production connector registry currently has no live provider.
