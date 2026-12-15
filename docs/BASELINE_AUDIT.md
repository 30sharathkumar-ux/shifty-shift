# ShiftShield · Phase 00 baseline audit

**13 December 2026 · Windows x64 · Synthetic profiles only**

The web build passed, and all 43 existing backend tests passed in two clean environments. All seven screens rendered. One user-facing scenario failed in the exported app, and the additional schema comparison detected index drift. Both findings are reproducible below. Phase 00 added documentation and evidence only.

## Source identity

| Item | Evidence |
|---|---|
| Baseline commit | `449601e2c8420d487478f23a630ec067f71db8ed` from the ZIP comment |
| Archive | `ShiftShield-main.zip`, 1,378,320 bytes, SHA-256 `fdb1ffb1a17b555d2225f7708cd4d673b51af4aa21e10ba87cc054bb85d828f9` |
| Working copy | All 116 archive files matched byte for byte. The only additional source document at intake was [READMEdude.md](../READMEdude.md). Both supplied copies had SHA-256 `96f0eba1f51bc0e989d8b76837f184112d74cc7d4ca238dacdd7363f2ff0ffb2`. |
| Git history | The extracted folder has no .git directory. Git discovers an unrelated ancestor repository. `git ls-files -- .` and `git log -1 --format="%H" -- .` returned no project entries. The ZIP identifies the revision. No local project commit or remote history was available to authenticate it. |

I compared the [README](../README.md), [blueprint](../ShiftShield_Product_Blueprint.md), [demo guide](DEMO_AND_PITCH_GUIDE.md) and [CI](../.github/workflows/ci.yml) with the actual route, schema, model and service modules, migrations, tests, client and screen navigation. The original README remains at its original path. The expanded roadmap is a proposal. Existing test filenames use earlier milestone numbers.

## Execution record

The audit used a disposable copy of the matched sources without installed dependencies, local environment files or databases. The API used the freshly migrated SQLite file. Ports 18002 and 18081 kept the original local app on 8002 and 8081 separate. The static export ran on loopback port 18082.

| Gate | Observed result |
|---|---|
| Backend install | CPython 3.12.16, pip 26.3, uv 0.13.8. Installed from requirements. `pip check` passed. [63 resolved versions](baseline/requirements-win-py312.txt) |
| Compile and migrate | `compileall` and `alembic upgrade head` exited 0. SQLite 3.53.1, 11 application tables. `heads` and `current` both reported `0002_worker_prefs` after `0001_initial`. [Migration snapshot](baseline/migrations.json) |
| Existing pytest suite | [43 passed in 12.17 seconds](baseline/pytest.txt) across 14 test files. One Starlette warning about the deprecated HTTP 422 constant during CSV validation. The fixtures use isolated temporary databases. |
| Pinned replay | A second empty environment installed requirements with the saved constraints. 43 passed in 12.38 seconds, same warning. `uv pip check` confirmed all 63 packages compatible. |
| Frontend install | Node 22.24.0, npm 10.9.4. `npm ci` installed 514 packages. Expo 58.1.3, React 19.3.0, React Native 0.88.2, react-native-web 0.21.4, TypeScript 6.0.3. |
| Typecheck and export | `tsc --noEmit` exited 0. Expo exported 312 modules in 12.697 seconds, one 849 KB JS bundle and two image assets. Metro emitted a color flag warning. |
| API contract | FastAPI 0.168.0, service version 0.1.0. [Sanitized OpenAPI 3.1.0](baseline/openapi.json) contains 90 component schemas, 50 paths and 60 operations including root. All local references resolve. [Screen map](baseline/ROUTE_MAP.md) covers every method and path once. |
| Runtime | Health returned ok, development, mock. Three seeded workers were marked synthetic. All 16 startup calls returned 200 in Metro and in the exported app. [Sanitized browser and transcript results](baseline/smoke.json) |
| Additional checks | `alembic check` exited 1 for the index below. `npm audit --json` reported six moderate findings. The static server returned 404 for favicon.ico. Both application images loaded. |

The OpenAPI snapshot came from GET /openapi.json. Server entries, examples and sensitive string defaults were filtered. Schema names such as access_token describe fields. Captured evidence excludes session values, auth headers, local user paths and database files.

## Screen walkthrough

Chrome 158.0.8127.109, Playwright Core 1.66.0, English, 460 × 980 CSS pixels at 2×. Screenshots show the first visible viewport of the Metro build. The same seven destinations rendered from the static export. The UI auto-selected demo-ravi. The onboarding form shows its built-in fictional defaults and was left unsubmitted.

| Screenshot | How to reach it | Observed state |
|---|---|---|
| [Splash](baseline/screens/splash.png) | Open the app | Four language choices, Get Started, voice entry |
| [Home](baseline/screens/home.png) | Get Started | Ravi, ₹10,070 gross less ₹587 fees and ₹1,229 work costs gives ₹8,254 net. Shock alert displayed. |
| [Ask AI](baseline/screens/ask-ai.png) | Home → worker avatar | Voice Copilot and ScamShield. Prompt failure detailed below. |
| [Income](baseline/screens/income.png) | Income tab | Two platforms, earnings breakdown, overview and history |
| [Plan](baseline/screens/plan.png) | Plan tab | ₹7,574 cash less ₹5,200 essential costs and ₹1,000 reserve gives ₹1,374. |
| [Profile](baseline/screens/profile.png) | Profile tab | Ravi Kumar, languages, goals, linked accounts and settings |
| [Onboarding](baseline/screens/onboarding.png) | Profile → Edit | New-profile form with sample names, work preferences, optional bill and reserve |

## Capability inventory

| Status | Scope and evidence |
|---|---|
| Verified locally | Worker creation, access separation on tested routes, earnings and expenses, CSV preview/commit and repeat import, obligations, reserves, Decimal totals and trends, cash-flow, safe-to-spend, exports. See ledger, engine and planning cases in the [test log](baseline/pytest.txt). |
| Verified on fixtures | Shock alerts and dismissal, scenario API, digital twin, briefing, proposals and confirmation, multilingual transcripts, deterministic text extraction, ScamShield, consent, audit and grievance lifecycle. Grievances reconstruct state from audit events. The test walkthrough uses controlled inputs. |
| Partial | Transcript summary worked. One scenario prompt failed. The daily briefing endpoint computes insights on demand. The scheduled sweep in [main.py](../backend/app/main.py) only updates a timestamp. |
| Mock or sandbox | Paytm sample incentives and payout state transitions, synthetic worker balances and service readiness cards. Provider responses in voice tests use test doubles. No live financial actions were performed. |
| Blocked in this configuration | Voice status returned `not_configured_transcript_fallback` and `not_configured_text_only` for en, kn, hi and ml. Live audio transcription, speech synthesis, external LLM and image OCR require provider configuration. Tests cover missing-provider behavior. |
| Absent from current contract | Generalized inbox connectors, canonical events and evidence, cross-source settlement matching, income passport and scoped Finance MCP tools. The CSV fingerprint only addresses a narrower duplicate case. |
| Unverified | Native Android/iOS builds and microphones, full multilingual accessibility, PostgreSQL, Redis, real providers, production deployment and remote CI. Windows exercised the CI commands locally. |

## Findings to carry forward

1. **Ask AI → 35% Drop fails.** On the exported build, select Ravi, click the Home avatar and tap 35% Drop. The browser reports “Failed to fetch”. POST /api/v1/voice/utterance with “What if I earn 35% less next week?”, English, ₹7,574 available and no expected income returned 500. [scenario_node](../backend/app/services/copilot.py#L1112) references timedelta, missing from the [datetime import](../backend/app/services/copilot.py#L7). Adding expected_income of 3000.00 to the direct probe returned 200 with what_if_scenario. “Show my net earnings” also returned 200. The mobile [transcript handler](../mobile/App.tsx#L696) omits expected income. This branch needs regression coverage. [Probe inputs and results](baseline/smoke.json)
2. **Schema parity check fails after successful migration.** The [initial migration](../backend/alembic/versions/0001_initial_schema.py#L24) adds a UNIQUE constraint plus a nonunique ix_workers_external_auth_id. The [ORM](../backend/app/models/tables.py#L44) expects that named index to be unique. SQLite PRAGMA index_list and index_info confirmed a separate unique autoindex on external_auth_id. Alembic proposes replacing the named index. Preserve uniqueness when reconciling these definitions in a future migration.
3. **Plan displays two income assumptions.** [Startup](../mobile/App.tsx#L159) sends zero expected income for safe-to-spend. The [Plan form](../mobile/src/screens/PlanScreen.tsx#L127) preloads ₹2,709 from up to seven trend points beside a 14-day horizon. That value is absent from the ₹1,374 result until recalculation. The app also uses parseFloat and whole-rupee rounding for some inputs. The blueprint’s ₹1,300 example uses different fixture inputs.
4. **Existing code and environment risks.** Three trend/export schema classes are declared twice in [financial_summary.py](../backend/app/schemas/financial_summary.py#L59). Demo token issuance, a development signing default, wildcard CORS and SQLite create_all remain enabled in the local setup. npm reported moderate findings for @expo/fingerprint, css-select, css-what, expo, minimatch and react-native-svg, including transitive dependencies. No dependency upgrades, migrations or logic fixes were applied.

## Reproduction on Windows

Start in a fresh copy of the project root with uv, Node 22.24.0 and npm 10.9.4 available. Keep provider environment variables unset. The example env file selects PostgreSQL. Leave it uncopied for this SQLite run. Use a new directory for every replay. The original pip install used `-r requirements.txt --quiet --disable-pip-version-check`. The commands below add the captured constraints for repeatability.

~~~powershell
Set-Location backend
uv run --no-project --python 3.12.16 python -m venv .venv
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python.exe -m pip install -r requirements.txt -c ..\docs\baseline\requirements-win-py312.txt
python.exe -m pip check
python.exe -m compileall -q app
$env:DATABASE_URL = 'sqlite:///./baseline_migration_check.db'
alembic.exe upgrade head
alembic.exe heads
alembic.exe current
alembic.exe check
Remove-Item Env:DATABASE_URL
python.exe -m pytest -v
$env:DATABASE_URL = 'sqlite:///./baseline_migration_check.db'
uvicorn.exe app.main:app --host 127.0.0.1 --port 18002
~~~

The extra schema comparison returns 1 on this baseline. Continue with pytest in a shell that allows that exit status. For the second replay from backend, the audit used `uv venv --python 3.12.16 ../replay`, `uv pip install --python ../replay/Scripts/python.exe -r requirements.txt -c ../docs/baseline/requirements-win-py312.txt --quiet`, `../replay/Scripts/python.exe -m pytest -q` and `uv pip check --python ../replay/Scripts/python.exe`.

In a second shell from the root, confirm the Node and npm versions before installing. The first setup inherited Node 24.13.0 and npm 11.6.2. The recorded checks used a fresh npm ci under Node 22. Temporary helper packages initially resolved to an ancestor node_modules and were moved into the isolated tools directory. The parent package manifest and lockfile retained their earlier timestamps.

~~~powershell
Set-Location mobile
node.exe -v
npm.cmd -v
$env:CI = '1'
$env:EXPO_NO_TELEMETRY = '1'
$env:EXPO_PUBLIC_API_BASE_URL = 'http://127.0.0.1:18002/api/v1'
npm.cmd ci
npm.cmd run typecheck
npx.cmd expo export --platform web
npm.cmd run web -- --localhost --port 18081
~~~

Expo rejected the initial combination of --offline and --localhost. The command above succeeded. Open http://localhost:18081 and follow the screenshot table. For the exported app, serve mobile/dist on port 18082 with Python’s HTTP server bound to 127.0.0.1. The API base URL is embedded at export time. Synthetic dates depend on seed time. The [stack ADR](adr/0001-stack.md) records the lock strategy and the [ledger ADR](adr/0002-canonical-ledger.md) records the proposed future migration.
