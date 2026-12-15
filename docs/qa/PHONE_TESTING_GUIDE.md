# Test ShiftShield on your Android phone

Start with the [Android Studio setup](ANDROID_STUDIO_SETUP.md). Open the installed ShiftShield development build, choose the localhost Metro project, then tap **Get Started**. Select **Ravi Kumar (Demo)** from **Profile → Settings & Personas** if another worker is active.

## Use the QA sandbox

1. Start only the QA backend for this run. On the PC, `http://127.0.0.1:8002/api/v1/health` should show the app name **ShiftShield Android QA**, environment **development** and payout mode **mock**. The Expo app should show synthetic profiles.
2. Use the [feature matrix](FEATURE_TEST_MATRIX.md) as the run sheet. Record the app revision or date, phone model and Android version, scenario, outcome, screenshot or redacted Logcat excerpt. Run consent revocation, evidence removal and profile switching after the earlier sharing and reconciliation scenarios.
3. Keep inputs fictional. Use the copied QA files through the system file picker or share sheet. Leave any external OCR approval off in this sandbox. Use **Ask AI** text or its transcript simulation to test the deterministic copilot.
4. Restarting services preserves your checked and posted activity. To start a new run, stop the QA API first. Rename the single isolated `.qa/android-phone.sqlite3` file to a backup name and run `Start-QaBackend.ps1 -SeedOnly` or start the backend again. Keep the backup if you want to reproduce a result.
5. Clear the app's recent UI state with the development menu's **Reload** when needed. Reconnect USB and run the device script again if reverse mappings were lost. Clearing phone app storage does not reset the host QA ledger.

## Seeded checks

| Area | What to look for |
|---|---|
| Profiles | Three standard fictional profiles. Ravi also has **QA Fictional Delivery** and **QA Fictional Rides**. |
| Inbox | Select **QA Fictional Delivery**. A ₹125.01 Gmail-origin pending item is an offline fixture. The connection is a synthetic grant. |
| Canonical evidence | Two distinct ₹850 receipt events. One has three evidence records and the other has one. Confirmed receipts leave earnings separate. |
| Settlement | QA Fictional Delivery expects ₹3,200 and has ₹2,800 linked. The difference starts at ₹400. A separate ₹300 receipt is ready to link. The due date is the day after the first seed, in Kolkata. |
| Profitability | Two shared morning work dates yield ₹100/hour and ₹150/hour for the two QA platforms. A ₹35.11 expense remains unallocated. The dates are relative to the first seed, so use the date range covering those shifts. |
| GigFinder | The simulator supplies six fictional scenarios on demand. Route A shows ₹900 gross and ₹276/hour. Route B shows ₹750 gross and ₹440/hour. |

The [typed sample settlement](../../demo_data/android-qa/fictional-settlement.txt), [selectable-text PDF](../../demo_data/android-qa/fictional-settlement.pdf), [bank statement CSV](../../demo_data/phase07_bank_statement.csv) and [classification review CSV](../../demo_data/phase08_bank_review.csv) are safe to copy to your phone's Downloads folder. A fixture text file can also be opened and its contents copied into Scan. To test SMS sharing, share selected plain text from an app that uses Android's Share action. Sharing a file with a text extension can produce a file URI instead of selected text.

Use this alert in a temporary note:

```text
Payout received INR 850.00 on 2026-12-15 ref QA-SHARE-001
```

For the negative test use fictional text `Your OTP is 123456`. It should be rejected locally. Dismiss or discard the preview before approving any allowed import. Switch to another synthetic source when testing repeat notifications so the seeded ledger remains a useful reference.

## Meaning of each result

- **PASS** means the step and expected result were observed in this run on the stated target.
- **FAIL** means the step ran and the result differed. Keep the reproduction input and timestamp.
- **MOCKED** means the synthetic or mocked path was observed. Record its result and the provider mode.
- **BLOCKED** means a required build, device, permission, credential or approved integration was unavailable.
- **MISSING** means this client does not currently implement the tested behavior.

Use the fixture UI and API paths for the workflow. Keep these separate from live provider checks. The isolated QA config has no approved Gmail OAuth, model, speech or OCR network provider. Gmail-origin review data and mock contract tests cover separate parts of that integration. The existing microphone recorder relies on browser APIs, so native live recording and native voice playback are outside the Android workflow currently available. Use transcript simulation, text, or the supported audio file picker to test the UI. Test live speech or OCR only in its separately authorized environment.

[Feature matrix](FEATURE_TEST_MATRIX.md) · [Build and connection troubleshooting](BUILD_TROUBLESHOOTING.md)
