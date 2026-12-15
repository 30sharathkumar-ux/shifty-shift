# Phase 05.1 · Financial integrity and engineering stabilization

14 December 2026 · Windows x64 · Synthetic fixtures and isolated stores

The financial and queue checks passed locally. Android runtime verification remains blocked and six moderate npm entries remain open. [Verification matrix](#verification-results) · [Reproduction commands](#commands) · [Changed files](#changed-files) · [Known issues](../KNOWN_ISSUES.md)

## Planning contract

Startup and refresh call `initialPlan` with the authenticated summary and worker horizon (14 days if absent). The opening cash estimate uses net work earnings less household spending, paid obligations and other expenses, floored at zero. The client converts the fixed-point API strings to integer paise for this subtraction. The initial expected income is ₹0.00 for the entire period. A historical seven-day sum previously replaced that value in the form, and the form rounded cash to whole rupees.

The last successful response supplies the displayed inputs on entry and return to Plan. Chips create a draft, including an explicit zero income option. A cash, income or horizon mismatch hides the result until a matching response arrives. The client sends only those three inputs plus the existing API currency and provenance defaults. A superseded request cannot replace the newer calculation. Refreshing bills or reserves previously cleared the response immediately after receiving it. These handlers now invalidate the old estimate before refresh. Home also uses the server estimate. What-if uses the displayed Plan baseline, so a percentage drop needs a positive expected income to show a loss.

`POST /api/v1/summary/safe-to-spend` uses the existing Python Decimal engine. It adds expected income to available cash, subtracts essential costs in the selected period and the applicable reserve, and returns either available spending or a positive shortfall. The banner shows all four components. No financial engine, ledger posting, stored money or migration change was required.

## Summary schemas

The earlier and later definitions of FinancialTrendPoint, FinancialTrendsResponse and SummaryExportResponse were identical. The later declarations were the module's active Python bindings. Removed the earlier copies after comparing the blocks. Before and after, the full sorted FastAPI OpenAPI document was 144,033 bytes with SHA-256 `6c7edb5fc541b2e8672aa4c094901ee21c5150f6a6fa7b05632611bd8e7729f5`. The existing TypeScript types and trends/export tests remain compatible.

## Queue verification

PostgreSQL 17.12 ran on loopback port 55451 in a new temporary cluster with 16 MB shared buffers. The queue test fixture creates a random database for each case, runs the real Alembic upgrade and schema check and drops only that database after closing the test connections. It uses independent SQLAlchemy sessions, PostgreSQL's default read committed isolation and the production claim, process, revoke and posting code. Local synthetic auth and fixture connectors supplied the inputs. The normal SQLite suite skips the two PostgreSQL lock-specific cases. CI runs the queue module again with PostgreSQL 17.

| Condition | Observed outcome |
|---|---|
| Four synchronized claimers, one due job | Exactly one lease. Two jobs delivering the same selected event concurrently produced one evidence row, one candidate and zero expenses before review. |
| Two concurrent confirmations | Exactly one expense, totaling ₹325.50. |
| Crash and lease recovery | A live lease blocked reclaim. Moving its deadline into the past allowed a replacement. Three expired attempts ended in dead letter. |
| Stale completion during processing | Paused the first worker after flushing evidence. Expired its lease and reclaimed the job from a second session. Resuming the old worker rolled back all staged rows. The replacement produced one candidate. |
| Partial failure and replay | Failed the second of two ₹200 CSV rows. Zero evidence or candidates survived the failed page. Retry and replay preserved two distinct candidates and zero unconfirmed earnings. |
| Consent revoked during collection | Paused the connector while holding the connection lock and observed the revocation waiting in pg_stat_activity. The in-flight job completed first, the queued job was cancelled, and subsequent enqueue and confirmation returned 409. Zero expenses were posted. |
| Other recovery cases | Transient retry, stale cursors, permanent failure, job cancellation, selection privacy, SMS replay and document review exercised through the API. |

The first PostgreSQL run returned 12 passes and one unexpected 422 for the CSV/document case. A deterministic regression reproduced this on SQLite by making the server-generated CSV digest contain ten consecutive digits. The privacy filter mistook that sequence for a private number. The fix only exempts a reference equal to the server's recomputed fingerprint. A different supplied reference with the same prefix and a long number still returns 422. No queue locking race was demonstrated. No new queue infrastructure was added.

## Dependency audit

The current npm audit reported **six moderate entries**, two direct and four transitive. There were no high or critical entries. The six entries reflect five advisories on two underlying packages and their dependants.

| Installed chain | Practical exposure and compatible action |
|---|---|
| expo 58.1.3 → @expo/fingerprint 0.22.0 → minimatch 10.2.6 | Expo fingerprinting matches build paths and ignore patterns. The affected operations concern pattern expansion and escaping. No application path passes financial messages to minimatch. Review untrusted build configuration. The installed parent requests ^10.2.6. Both findings require at least 11.0.8 for a combined fix, outside that range. |
| react-native-svg 15.16.0 → css-select 5.2.2 → css-what 6.2.2 | Selector parsing and serialization can fail on deeply nested inputs or emit unsafe structural characters. The app uses bundled SVG primitives. No user-supplied SVG/CSS loader was found. css-select requires ^6.1.0, while the fixes start at 8.1.0. react-native-svg 15.16.2 still requires css-select ^5.1.0. |

npm proposed downgrading Expo to 52.0.49 and react-native-svg to 10.0.0. These would cross major versions. No compatible resolution was available within the verified dependency ranges. Retest when upstream parents adopt the patched majors. No forced upgrade or security override was applied.

Advisories for [glob expansion](https://github.com/advisories/GHSA-g3hv-75wg-m249), [escaping](https://github.com/advisories/GHSA-c859-jr93-m5j4), [selector delimiters](https://github.com/advisories/GHSA-4x64-245j-54h4), [parser nesting](https://github.com/advisories/GHSA-2xp8-p559-r942) and [serialization nesting](https://github.com/advisories/GHSA-9j36-46c5-8qff).

## Runtime

Expo 58.1.3 and React Native 0.88.2 both accept Node 22 from 22.13.0 and Node 24 from 24.3.0 in their engine metadata. The project supports the tested patch baselines and compatible later releases within those majors. Node 22.24.0 with npm 10.9.4 is the default in mobile/.nvmrc. CI also exercises Node 24.13.0. The old Node 20+ documentation was inaccurate.

Node reparsed imported TypeScript as ES modules because the nearest package omitted its module type. The mobile/src package boundary declares ES modules explicitly. The Expo app.config.js stays CommonJS. Both Node runs passed 23 SMS and two planning tests without the module warning. No warning flags were suppressed.

## Verification results

| Gate | Local result |
|---|---|
| CPython 3.12.16, pytest, warnings as errors | 91 passed and two PostgreSQL-only cases skipped in 317.54 s. Includes the original 88 tests, the new paise boundary, concurrent claims and generated CSV reference checks. Mocked Gmail contract cases passed. |
| PostgreSQL queue | All 14 passed in 283.43 s, including both lock-specific cases. This overlaps the SQLite suite. |
| Historical data | Fresh SQLite, seeded 0003 and unversioned SQLite coverage passed. A separate seeded PostgreSQL 0003 → 0006 upgrade preserved six earnings, eight expenses, all four worker/period summary snapshots and 14 projections. Alembic detected no drift on either engine. |
| Node 22.24.0 and 24.13.0 | 25/25 on each, TypeScript passed on both. Expo web production export on Node 22 bundled 323 modules, one 1.1 MB JS bundle and two images. |
| Chrome, 460 × 980, disposable SQLite, demo Ravi | 16 startup responses. Initial ₹7,574 + ₹0 − ₹5,200 − ₹1,000 = ₹1,374 over 14 days. Editing hid the old result. ₹4,500 + ₹3,000 over seven days produced ₹1,300. Home → Plan retained the inputs. Income-drop simulation, 30-day twin and bills opened. ₹2,000 and zero income over 14 days produced a ₹4,200 shortfall. Mark Paid reduced essential costs and Undo Paid restored the opening result. Inbox opened. All 53 observed API responses succeeded with no page errors. |
| Web SMS smoke | A separate disposable browser session rejected unrelated text. Preview and discard submitted zero jobs. Approving the fictional HDFC sample sent one job with connection_id, fingerprint, date, amount, direction, economic_type and kind. Disconnect disabled confirmation. |

A first browser assertion expected a whole-rupee string. The component displays two fractional digits. The corrected browser test checks the exact formatted amount and the request including currency and provenance. The Node tests run in CI. The Chrome smoke test requires a local browser and a fresh seeded API. Hosted CI was not run during this session.

## Commands

PowerShell from the project root unless indicated. Paths below identify the isolated tools used on this machine. On another host, substitute the installed PostgreSQL bin directory, a fresh temporary location and the selected Node version. Each block runs in its own shell. Keep DATABASE_URL unset for pytest. The PG seed command targets only the empty disposable cluster created here.

### Backend and contract comparison

```powershell
Set-Location backend
.venv/Scripts/python.exe -c "from app.main import app;import json,hashlib;data=json.dumps(app.openapi(),sort_keys=True).encode(); print(len(data),hashlib.sha256(data).hexdigest())"
.venv/Scripts/python.exe -m pytest -q -W error --tb=short tests/test_ingestion.py -k generated_csv
.venv/Scripts/python.exe -m pytest -q -W error --tb=short
```

The hash command ran on each side of consolidation. The targeted test failed with HTTP 422 before the fix and passed in both final suites.

```powershell
Set-Location backend
$pgBin = "$env:USERPROFILE/OneDrive/Desktop/Paytm ai hackathon/node_modules/@embedded-postgres/windows-x64/native/bin"
$pgData = "$env:TEMP/shift051-pg"
& "$pgBin/initdb.exe" -D $pgData -U shift051 -A trust -E UTF8 --no-locale --no-sync
& "$pgBin/pg_ctl.exe" -D $pgData -l "$pgData/pg.log" -o "-h 127.0.0.1 -p 55451 -c shared_buffers=16MB" -w start
$env:SHIFT_TEST_POSTGRES = 'postgresql+psycopg://shift051@127.0.0.1:55451/postgres'
.venv/Scripts/python.exe -m pytest -q -W error --tb=short tests/test_ingestion.py
@'
import os,sys
sys.path.insert(0, 'tests')
from test_ledger_migration import seed_legacy,snapshot,OLD,HEAD
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from app.models.ledger import LedgerProjection
from sqlalchemy import func,select
url=os.environ["SHIFT_TEST_POSTGRES"]
config=Config("alembic.ini")
config.set_main_option("sqlalchemy.url",url)
engine=create_engine(url)
command.upgrade(config,OLD)
seed_legacy(engine)
before=snapshot(engine)
command.upgrade(config,HEAD)
command.check(config)
after=snapshot(engine)
assert before==after
with engine.connect() as db:
    n=db.scalar(select(func.count()).select_from(LedgerProjection))
    assert n==14
print("Matched",list(map(len,before[0])),len(before[1]),"summaries",n,"projections")
'@ | .venv/Scripts/python.exe -
& "$pgBin/pg_ctl.exe" -D $pgData -m fast -w stop
```

### Mobile tests, audit and web

Run from mobile. Use the system Node 24.13.0 for the first block. The second selects the existing isolated Node 22 installation.

```powershell
node --test tests/bankAlerts.test.mjs tests/planning.test.mjs
node node_modules/typescript/bin/tsc --noEmit
npm.cmd audit --json | ConvertFrom-Json | Select-Object -ExpandProperty vulnerabilities | ConvertTo-Json -Depth 8
npm.cmd outdated expo react-native-svg --fetch-retries=1
npm.cmd view minimatch@10 version --fetch-retries=1
npm.cmd view react-native-svg@15.16.2 dependencies --fetch-retries=1
```

```powershell
$toolDir = "$env:TEMP/ss00-1797186120809/tools/node_modules"
$env:Path = "$toolDir/node-win-x64/bin;$toolDir/.bin;$env:Path"
npm.cmd test
npm.cmd run typecheck
$env:EXPO_NO_TELEMETRY='1'
$env:CI='1'
$env:EXPO_PUBLIC_API_BASE_URL='http://127.0.0.1:18551/api/v1'
node node_modules/expo/bin/cli export --platform web --max-workers 1 --output-dir "$env:TEMP/shift051-final"
```

Run these two servers in separate shells from backend. Use a fresh database for each browser replay. The API base URL is embedded at export time.

```powershell
$env:DATABASE_URL="sqlite:///$env:TEMP/shift051-final.db"
$env:CORS_ORIGINS='["http://127.0.0.1:18552"]'
$env:DEMO_ENABLED='true'
$env:APP_ENV='development'
.venv/Scripts/python.exe -m uvicorn app.main:app --port 18551 --host 127.0.0.1
```

```powershell
.venv/Scripts/python.exe -m http.server 18552 --bind 127.0.0.1 --directory "$env:TEMP/shift051-final"
```

Run from mobile with Chrome and playwright-core available in the external tools directory.

```powershell
$toolDir = "$env:TEMP/ss00-1797186120809/tools/node_modules"
$env:Path = "$toolDir/node-win-x64/bin;$toolDir/.bin;$env:Path"
$env:NODE_PATH=$toolDir
node tests/plan.browser.cjs
```

The earlier SMS smoke used the same export and server commands with temporary names shift051-web and shift051-browser.db. After opening Income → Inbox, connect a demo source, preview unrelated fictional text, use the sample, preview and discard, preview the sample again, approve, wait for Confirm and disconnect via Stop imports. Observe the jobs endpoint and disabled Confirm control.

Both local web servers and the disposable PostgreSQL server were stopped. Automatic approval review blocked recursive cleanup of the temporary database and export directories. The shift051-* artifacts are in the system temporary folder. The native scratch directory contains a node_modules junction pointing to the installed project dependencies.

### Android

The first temporary copy used a dependency junction. Its prebuild stalled and was stopped. A nested copy using the parent dependency directory and Expo's local template completed prebuild in 17.5 s. The generated main manifest contains SEND for text/plain and tools:node="remove" for READ_SMS, RECEIVE_SMS, SEND_SMS, WRITE_SMS, RECEIVE_MMS and RECEIVE_WAP_PUSH. The Expo plugin also emits a SEND_MULTIPLE filter without a MIME type. The parser rejects multiple selections. These are source-manifest and parser checks. No merged APK or native runtime result is claimed.

Run from mobile. The emulator command exited at the disk-space check. ADB listed no device. The SDK image was API 36.1 Google Play x86_64. See [host actions](../KNOWN_ISSUES.md).

```powershell
$toolDir = "$env:TEMP/ss00-1797186120809/tools/node_modules"
$env:Path = "$toolDir/node-win-x64/bin;$toolDir/.bin;$env:Path"
$env:ANDROID_HOME="$env:LOCALAPPDATA/Android/Sdk"
$env:JAVA_HOME="$env:USERPROFILE/.jdks/jbr-21.0.11"
$env:ANDROID_AVD_HOME="$env:TEMP/ss00-1797186120809/phase05-avd"
$env:EXPO_PUBLIC_ANDROID_SMS_SHARE='true'
$env:EXPO_NO_TELEMETRY='1'
$env:CI='1'
& "$env:ANDROID_HOME/platform-tools/adb.exe" devices
& "$env:ANDROID_HOME/emulator/emulator.exe" -avd ShiftShieldSMS05 -no-window -no-snapshot -no-audio -read-only
```

The following reproduces the successful prebuild setup on a fresh temporary path and the online debug build attempt. A preliminary offline Gradle attempt in the first copy could not resolve the uncached Foojay resolver 1.0.0.

```powershell
$toolDir = "$env:TEMP/ss00-1797186120809/tools/node_modules"
$env:Path = "$toolDir/node-win-x64/bin;$toolDir/.bin;$env:Path"
$env:ANDROID_HOME="$env:LOCALAPPDATA/Android/Sdk"
$env:JAVA_HOME="$env:USERPROFILE/.jdks/jbr-21.0.11"
$env:ANDROID_AVD_HOME="$env:TEMP/ss00-1797186120809/phase05-avd"
$env:EXPO_PUBLIC_ANDROID_SMS_SHARE='true'
$env:EXPO_NO_TELEMETRY='1'
$env:CI='1'
$nativeDir = New-Item -ItemType Directory -Path "$env:TEMP/shift051-native"
New-Item -ItemType Junction -Path "$nativeDir/node_modules" -Target "$PWD/node_modules" | Out-Null
$env:EXPO_DEBUG='1'
$env:EXPO_OFFLINE='1'
$probeDir = New-Item -ItemType Directory -Path "$env:TEMP/shift051-native/probe"
Copy-Item app.json,app.config.js,App.tsx,assets,src,package.json,package-lock.json,index.ts,tsconfig.json -Destination $probeDir -Recurse
Set-Location $probeDir
node ../node_modules/expo/bin/cli prebuild --platform android --no-install
Remove-Item Env:EXPO_OFFLINE
Remove-Item Env:EXPO_DEBUG
Set-Location "$env:TEMP/shift051-native/probe/android"
$env:GRADLE_USER_HOME="$env:USERPROFILE/.gradle"
.\gradlew.bat :app:assembleDebug --no-daemon --max-workers=1 -PreactNativeArchitectures=x86_64
```

Gradle 9.4.1 ran with JetBrains Runtime 21.0.11. The online retry advanced into Kotlin build configuration. I monitored the Gradle daemon for this task and stopped it when drive C fell to 731,807,744 free bytes, below my 700 MiB reserve. Gradle reported a disappeared daemon and exited 1. This was an intentional disk safeguard, independent of the emulator's own failed disk check. No debug APK was produced. Native receipt, discard, approval, unsupported payload handling and revocation remain unverified on a device.

## Changed files

| Files | Purpose |
|---|---|
| mobile/App.tsx, mobile/src/planning.ts, mobile/src/screens/PlanScreen.tsx, mobile/src/screens/HomeScreen.tsx | Exact opening funds, shared inputs, result matching, refresh and display consistency |
| backend/app/schemas/financial_summary.py | Keep one definition per public type |
| backend/app/services/selections.py | Distinguish recomputed CSV identities from supplied references |
| backend/tests/test_ingestion.py, backend/tests/test_phase2_csv_and_planning.py | Isolated PostgreSQL option, concurrent transitions, CSV regression and paise boundary |
| mobile/tests/planning.test.mjs, mobile/tests/plan.browser.cjs | Contract and Chrome workflow regressions |
| mobile/.nvmrc, mobile/package.json, mobile/package-lock.json, mobile/src/package.json, .github/workflows/ci.yml | Node ranges, ES module boundary, test scripts and CI runtime matrix. Lockfile metadata only. |
| README.md, docs/IMPLEMENTATION_STATUS.md, docs/KNOWN_ISSUES.md, docs/phases/PHASE_05_1_REPORT.md | Runtime, phase evidence and remaining blockers |

The extracted directory has no project Git history. This list covers the files edited during this phase. No Phase 06 work was started.
