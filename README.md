# ShiftShield

Open the [live scratchpad](http://127.0.0.1:8000/scratchpad.html) while the server is running. Adjust the income drop and extra cost, then run the checks. Keep the tab open through cleanup so the temporary synthetic profile can be deleted.

See [Upgrades and test evidence](UPGRADES.md) for phases 7–15, including model setup, OCR, recovery and automation.

A local hackathon demo for workers with irregular income. See the [original blueprint](ShiftShield_Product_Blueprint%20%281%29.md), [milestone report](MILESTONES.md) and [presenter guide](demo/REHEARSAL.md).

## Run on Windows

The prepared workspace includes installed dependencies and a web export. Start the app from the repository root in PowerShell if the server is stopped.

```powershell
npm.cmd start
```

Open [ShiftShield](http://127.0.0.1:8000) and select **Ravi**. Choose **Test a scenario** and run the default 35% drop. The comparison should show ₹1,300 and ₹250. The [API explorer](http://127.0.0.1:8000/docs) exposes the request and response models.

**Use fictional information only.** Demo signup creates a separate bearer session. The web app stores its token in session storage for the tab. Native builds use SecureStore. Choose **Profile → Delete demo profile → Confirm** before closing the tab to remove the account and its data. Closing a tab can leave inaccessible synthetic rows in the local database. Each sample selection creates a fresh copy relative to today's date in India.

### Fresh installation

Tested with Python 3.11, Node 24, npm 11 and Edge on Windows x64. Install from the lockfiles in a clean checkout.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
npm.cmd --prefix mobile ci
npm.cmd run build
npm.cmd start
```

The launcher starts PostgreSQL on loopback port 55439 when needed, applies the numbered schema migrations and serves the exported app and API together on port 8000. A fresh database can take a minute to initialise. The password and cluster live under `%LOCALAPPDATA%\ShiftShieldDemo` outside this repository. Avoid sharing that directory. To use a separate disposable PostgreSQL database, set `DATABASE_URL` and a stable Fernet `SHIFT_PROFILE_KEY` in the backend process before launch. It must allow schema creation. The tests use the same database with fresh demo accounts and clean up their own profiles.

Ctrl+C stops the foreground API. The local database runs separately. After the API stops, the bundled PostgreSQL utility can shut down this project's cluster without erasing it.

```powershell
& ".\node_modules\@embedded-postgres\windows-x64\native\bin\pg_ctl.exe" stop -D "$env:LOCALAPPDATA\ShiftShieldDemo\pg17" -m fast
```

### Development and tests

Run these in another terminal after startup. Edge tests run headlessly against the loopback app. The paced test takes roughly five minutes.

```powershell
npm.cmd test
.\.venv\Scripts\ruff.exe check backend tests
npm.cmd --prefix mobile run check
npm.cmd run e2e
npm.cmd --prefix mobile run speech
npm.cmd --prefix mobile run upgrades
npm.cmd run rehearse
```

For web changes, run `npm.cmd run build` before restarting. Export replaces the served folder and can briefly return 404 during a rebuild. For hot reload run `npm.cmd --prefix mobile start -- --web` on port 8081 alongside FastAPI. Android bundle export uses `npm.cmd run android`. It produces a JavaScript/Hermes bundle under `mobile/android-export`. An installable APK requires a native build. Expo development uses `10.0.2.2:8000` for the Android emulator. The optional public variable `EXPO_PUBLIC_API_URL` changes the client API origin. Keep keys out of public variables.

## Data and calculations

- Each record carries an INR amount, date, origin and unverified status. Source and reference identify a payout when available. Earnings use work date. The optional payout date stays separate.
- Gross adds base earnings, bonuses and tips across sources over seven days ending today. Net subtracts platform deductions and recorded work expenses. Household spending stays separate. Enter a fee once. If a source supplies an amount after deductions, leave those deductions blank and treat the recorded gross as incomplete.
- The plan covers today through six days ahead. Available cash is a manually reconciled balance after historical costs. Ledger entries do not automatically change that balance. Refresh cash and expected receipts when conditions change. All listed bills due in the window count as essential. Monthly bills use the last valid day of a shorter month. Overdue bills outside the window require manual reconciliation.
- Closing funds equal cash plus estimated inflows less upcoming essentials. Subtracting the chosen reserve yields estimated discretionary funds. Negative results indicate a possible shortfall. Missing cash or income stays unknown. The estimate cannot establish whether a payment will arrive before rent falls due.
- Radar compares gross daily averages from the last seven calendar days and the prior fourteen. All 21 days must contain income and the earlier total must be positive. The default threshold is a 25% drop. Set backend `DROP_THRESHOLD` to a positive integer percentage before launch to change it. The metric describes recorded history only.
- The simulator scales expected earnings by the remaining percentage and working days out of seven, then subtracts fixed losses and receipts delayed beyond the window. Income floors at zero. Extra expenses enter once per simulation. Scenarios and alerts are calculated on request and never booked as earnings.
- LangGraph routes one supported question at a time to read-only Python logic. Replies use English, Kannada or Hindi templates. Microphone and playback use supported browsers or a custom native build. Browser speech recognition may involve a browser provider. Use text for an offline walkthrough.

### CSV example

Choose **Profile → Allow CSV access**, confirm, then open **Income**. Select [shifts.csv](demo/shifts.csv) with Ravi's sources, or paste CSV text. Preview the entries and confirm. Sample dates are fixed, so historical rows may appear only in All records. Revocation blocks subsequent previews and imports while keeping existing entries.

Required headers are `day,source,amount`. Optional headers are `label,tips,bonus,deduction,reference,currency,payout`. Use ISO dates, exact existing source names, positive INR base amounts and up to two decimal places. Limit the file to 100,000 UTF-8 bytes and 250 rows. The server validates the batch and rolls back previews. A reference is unique per worker and source. Without one, the importer compares normalised row hashes. Supply distinct references when two legitimate shifts have identical fields. A manual entry without a reference cannot be reconciled reliably against a CSV.

## Scope

This standalone demo uses synthetic records, plaintext loopback HTTP and a local database. It has no production identity recovery, managed encryption at rest, live bank or gig-platform connections, bundled hosted model credentials, real payment provider, or deployment hardening. Mock incentive events write only to the event history. No payment instruction leaves the app. The user-facing scan explains text indicators and cannot establish message authenticity. See the milestone report for remaining validation.
