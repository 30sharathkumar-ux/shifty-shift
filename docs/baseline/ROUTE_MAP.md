# REST operations and screen entry points

The [API contract](openapi.json) exposes 60 operations on 50 paths, including the root. Paths below omit `/api/v1` except for the server root. [App.tsx](../../mobile/App.tsx) coordinates state and passes callbacks to [screens](../../mobile/src/screens). [client.ts](../../mobile/src/api/client.ts) issues HTTP requests. These are screen states within one web page.

**Startup** means the [browser trace](smoke.json) recorded HTTP 200 while loading Ravi. A profile switch repeats the worker data requests. **Action** denotes a client callback found in code, with separate observations where exercised. **API only** means no corresponding call in this mobile client. A successful preload establishes data availability, not the outcome of every action.

| Operation | Screen or consumer | Evidence |
|---|---|---|
| GET / | Server links | API only |
| GET /health | API and DB health | Direct 200 |
| GET /demo/profiles | Splash initialization, Profile switcher | Startup, seeds missing profiles |
| POST /demo/profiles/seed | Fixture setup | API only |
| POST /workers | Profile → Edit → Onboarding | Action, creates a worker |
| GET /workers/me | Worker details | API only |
| PATCH /workers/me | Worker changes | API only |
| GET /workers/{worker_id} | Worker by ID | API only |
| PATCH /workers/me/preferences | Profile → Settings & Personas | Action |
| GET /sources | Income → Platforms | Startup |
| POST /sources | Onboarding, Income | Action |
| GET /sources/{source_id} | Source detail | API only |
| GET /earnings | Income → Overview | Startup |
| POST /earnings | Income → Log | Action |
| GET /earnings/{earning_id} | Single earning | API only |
| DELETE /earnings/{earning_id} | Remove earning | API only |
| POST /earnings/import/preview | Income → CSV | Action, text preview |
| POST /earnings/import/upload-preview | Multipart CSV | API only |
| POST /earnings/import/commit | Income → CSV | Action, after review |
| GET /expenses | Income → Overview | Startup |
| POST /expenses | Income → Log | Action |
| GET /expenses/{expense_id} | Single expense | API only |
| DELETE /expenses/{expense_id} | Remove expense | API only |
| POST /extract/document | Income → Scan | Action, produces proposals |
| GET /obligations | Plan → Expenses | Startup |
| POST /obligations | Onboarding, Plan | Action |
| PATCH /obligations/{obligation_id} | Plan → Expenses | Action, toggle status |
| DELETE /obligations/{obligation_id} | Plan → Expenses | Action |
| GET /reserves | Home, Plan | Startup |
| POST /reserves | Onboarding, Plan | Action |
| PATCH /reserves/{reserve_id} | Change goal | API only |
| GET /summary/net-earnings | Home, Income, Plan | Startup |
| GET /summary/cash-flow | Cash-flow calculation | API only |
| POST /summary/safe-to-spend | Home and Plan → Customize | Startup and action |
| GET /summary/trends | Home, Income, Plan | Startup, 21-day query |
| GET /summary/export | Income → Generate Earnings & Cost Summary | Action |
| POST /income-shock/analyze | Home → Income Shock Alert | Startup, can persist alert |
| GET /income-shock/alerts | Alert history | API only |
| PATCH /income-shock/alerts/{alert_id}/dismiss | Home → Dismiss | Action |
| GET /briefing/daily | Home → Daily Proactive Briefing | Startup |
| POST /scenarios/simulate | Plan → What if | Action |
| GET /scenarios | Saved scenarios | API only |
| POST /digital-twin/simulate | Plan → 30d Twin | Action |
| POST /copilot/query | Ask AI text handler | Callback defined, no visible send binding found |
| POST /copilot/confirm-entries | Ask AI, voice dock, Income → Scan | Action, confirmed proposals |
| GET /voice/status | Provider availability | Direct 200 |
| POST /voice/utterance | Ask AI prompt chips and transcript demo | 35% Drop failed, see audit |
| POST /voice/audio | Ask AI, shared voice dock | Action, provider required for transcription |
| POST /scamshield/analyze | Home → Protect or bell → Ask AI → ScamShield | Action |
| GET /consent | Profile → Linked Accounts | Startup |
| POST /consent/{consent_id}/grant | Profile | Action |
| POST /consent/{consent_id}/revoke | Profile | Action |
| GET /audit/events | Profile | Startup |
| GET /integrations/paytm/sample-incentives | Profile | Startup, mock |
| POST /integrations/paytm/payouts | Profile | Action, sandbox |
| GET /integrations/paytm/payouts/{provider_reference} | Payout status | API only |
| GET /trust/bfsi-bundle | Home, Profile | Startup |
| GET /trust/grievances | Profile → Help & Support | Startup |
| POST /trust/grievances | Profile → Help & Support | Action |
| POST /trust/grievances/{ticket_id}/resolve | Profile → Help & Support | Action |

The four bottom tabs are Home, Income, Plan and Profile. The center microphone opens the shared voice overlay. The Home avatar opens Ask AI directly. Splash starts the demo load before Get Started. Profile → Edit opens the create-profile form. No profile was submitted during screenshot capture.
