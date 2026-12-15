# ShiftShield known issues

Updated 14 December 2026 for [Phase 14](GIGFINDER.md).

## GigFinder

- Current deployment uses fictional offers for local demo profiles and recorded history for other authenticated accounts. No approved platform offer adapter is configured.
- Historical estimates inherit the coverage of confirmed sessions and assigned costs. Simulated rates depend on stated costs and durations. Restricted switching, unsafe or unknown conditions, and expired offers have unavailable projected rates.
- Native Android runtime remains deferred under the emulator storage blocker.

## Historical profitability

- Apply migration 0011_work_sessions on managed stores. Rates depend on confirmed time, distance and explicit ledger assignments. Historical data without a session remains unassigned. Shared costs can stay unallocated without being applied to multiple platforms.
- Matched observations require at least two dates with comparable timed sessions and matching incentive conditions. The reported spread is descriptive. Coverage for unrecorded routes and costs is unknown, as is payout delay without a fully linked payment and due date.
- Native Android runtime remains deferred under the emulator storage blocker.

## Platform settlements

- Apply revision 0010_settlements before starting updated managed stores. Tracking and payment links require worker review. Status uses the recorded due date and available receipts, with no live platform schedule verification.
- A payout receipt can explain the amount received. Comparing incentives and deductions requires retained original and revised platform statements. Reviewing a complaint creates a local draft with the platform's official worker-app contact path.
- Native Android verification remains deferred. Current provider integrations remain mocked or simulated.

## Earnings and cash coverage

- Recorded-only figures depend on the worker's imported and entered records. Missing work costs or receipts are unknown. An old earning with only a planned payout cannot establish that cash arrived.
- Remaining recorded cash measures activity in the chosen period. Opening balances, account balances, forecasts and coverage of work costs are outside this measure. A fee recorded both as a platform deduction and as a separate expense needs worker review.
- Native Android checks remain deferred. Browser verification used a fictional fixture.

## Ledger evidence

- Upgrade managed databases through revision 0009_trust_evidence. Historical imports without saved observations can show only the retained monetary fields. Legacy verification labels are preserved and displayed separately from source trust. No live bank verification path is configured.
- Source details expire after 30 days and are cleaned in hourly batches of up to 100. Owners can also remove details on demand. Posted totals, deduplication identifiers, accounting facts and audit history are retained. Backups and database logs have independent retention.
- Ledger details support classification corrections on eligible standalone observations. Use Inbox reconciliation for shared evidence. Native device validation and production-scale retention throughput remain unverified.

## Cross-source reconciliation

- Revision 0008_reconciliation introduced the reconciliation history. Roll forward once decisions exist. Existing posts are never merged by migration. Refresh a stale comparison after HTTP 409.
- Matching is conservative. A redacted alert arriving beyond the 48-hour window or a different identifier for the same event can be missed. Shared masks, exact timestamps and references can still collide. Check the source before confirming. The [benchmark](phases/PHASE_09_REPORT.md) uses repeated synthetic templates and measures only the scoring function.
- This release supports manual allocations for confirmed INR gig receipts. No automated payout scheduling, full settlement matching or statement balance rebuilding. Release allocations before voiding or moving postings. Only retained, authorized evidence can be newly linked. Direct legacy entries without observations cannot themselves be split or reclassified through Inbox.
- Candidate groups and latest allocation values are queried from the existing ledger and decision log. There is no production load estimate. The per-worker lock serializes writes and SQLite locks writers database-wide. Live provider and native Android checks remain outstanding.

## Extraction and review

- Phase 08 added `0007_extractions`. Older candidates have no extraction snapshot or pending extraction correction controls. Review factual errors against the source before posting.
- Assistance is limited to opted-in ambiguous bank descriptions matching a small vocabulary. Live model quality, token costs and latency remain unverified. One mocked suggestion misclassified a personal garage service as work spending. Another income description was unresolved. Six statuses remained uncertain in both modes. [Evaluation details](phases/PHASE_08_REPORT.md)
- SMS and Gmail retain their narrow privacy filters. General OCR, arbitrary statement formats and counterparty resolution remain limited. External image OCR requires a separately approved, privacy-screened image. The server cannot inspect private text inside a photograph before transmission.
- Extraction corrections require explicit review. Later posting corrections create a replacement and exclude the old feedback from evaluation. Opted-in feedback is eligible only during the evidence and consent window. Physical deletion, training and automatic settlement allocation remain outside this implementation.

## Android device verification

The physical-device QA project and startup scripts were prepared on 15 December 2026. Expo prebuild and the Gradle 9.4.1 wrapper completed. Host checks found an older Android Studio installation, missing API 37 build components, insufficient space, and no attached phone. Gradle Sync, APK compilation, and on-device verification remain pending. [Android Studio setup and exact prerequisites](qa/ANDROID_STUDIO_SETUP.md)

The Android 36.1 x86_64 AVD ShiftShieldSMS05 fails the emulator disk-space check before boot. Its configuration lists a 10 GB data partition and a 512 MB SD card. The only drive had about 1.5 GiB free on retry. ADB listed no attached device. Provide a volume with room for the AVD plus Gradle dependencies and build outputs, or connect a development device and provide build storage. The configured partition size alone does not establish the emulator's precise free-space threshold.

The Expo Android prebuild succeeded. The offline Gradle attempt lacked a cached plugin. The online debug build progressed into Kotlin configuration and was stopped when the system drive dropped below the 700 MiB reserve chosen for this run. No APK was produced.

On a host with space, follow [Selected SMS](SELECTED_SMS.md) with the opt-in flag enabled. Inspect the merged debug manifest and installed permissions, then share a single fictional plain-text alert. Check discard and unsupported input send zero jobs, approval sends only the allowed fields, and disconnect disables confirmation. Repeat with sharing off to check manual paste. Device delivery and native runtime prompts remain unverified.

Phase 06 adds no native build results. The opt-in Android receiver now stages one selected image, PDF or receipt text in addition to bank alerts. Scanned image-only PDFs require a separately selected image or pasted text. Live OCR and real WhatsApp delivery remain unverified. [Document import](SHARED_DOCUMENTS.md)

## Dependency findings

The npm audit returned six moderate package entries across two chains. The current compatible ranges exclude the patched major versions. No forced downgrades or incompatible overrides were applied. See [audit and remediation](phases/PHASE_05_1_REPORT.md#dependency-audit).

## Existing limits

- Bank statement support covers bounded fictional CSV layouts and line-based selectable PDF text. Scanned statements and reference-free rows are outside this parser. Statements, SMS, settlements and simulated AA records retain independent source identities until reconciliation.
- The Account Aggregator adapter runs against offline mock records only. Live AA onboarding, negotiated consent protocols and authorized FIU processing remain pending. [Integration prerequisites](BANK_AND_AA.md)

- Gmail remains disabled by default. Tests use mocked Google and Auth0 endpoints. Live provider approval, authentication and production mobile sign-in remain pending.
- Rate limiting is per API process. Source evidence cleanup clears optional fields from the active database. Backup and log retention remain separate.
- Android and iOS runtime behavior, live voice/OCR and production payment integrations remain outside the verified synthetic environment. Paytm uses sandbox fixtures.
- The baseline favicon 404 and Metro color flag warning were recorded in the [historical audit](BASELINE_AUDIT.md). They were outside the financial fixes.

## Resolved findings

Phase 01 repaired the Ask AI income-drop failure. The schema comparison now passes at migration 0009. Phase 05.1 addressed Plan input and display consistency, repeated summary declarations, the Node module-format warning and intermittent CSV fingerprint rejection.
