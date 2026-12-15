# ShiftShield upgrades, phases 7–15

Start with the [setup guide](README.md). On an older checkout, install both npm lockfiles and the updated Python requirements, rebuild the web export and restart the API. The API applies migrations 002–004 automatically. Keep this demo on loopback with fictional data.

This guide describes the original demo at commit `e23cd26`. Its browser smoke scripts and Dockerfile target that version of the UI. The current [legacy API job](.github/workflows/check.yml) still lints the original API and runs its PostgreSQL tests. The [main CI workflow](.github/workflows/ci.yml) verifies the canonical API and current Expo app, including web and Android JavaScript exports.

## Quick tour

1. Select Ravi. Home shows a forecast and its historical error separately from available cash.
2. Open Income, select **Choose and scan** and open [the synthetic receipt](demo/receipt.png). Review the extracted ₹180.00 petrol expense before saving. The sample date is fixed and may fall outside this week.
3. In Plan, choose **Compare 30 days**. Change the payout delay to seven days and select a day below the line to inspect its bills.
4. In Ask AI, choose Hindi or Kannada. The model switch applies to the question text only. The default runs local rules.
5. In Profile, select a briefing frequency and confirm. Check the inbox below the dashboard. Try **Connect sample feed**, inspect the fictional shift, import it once and disconnect.
6. To return later, create and privately save a one-time recovery code in Profile before signing out. Redeem it from the welcome screen. Generate a fresh code after each use. Deleting the profile removes its dependent records.

## Engineering record

| Phase | Implementation | Checks and limits |
|---|---|---|
| 7 | `backend/routing.py`, `copilot.py`, `mobile/Ask.tsx` | A simulated HTTP provider exercised typed route selection, invalid output, timeout, blocked requests and opt-in. Model quality is unverified. Tools remain read-only and Python calculates all amounts. |
| 8 | `backend/ocr.py`, `read.cjs`, `mobile/Receipt.tsx`, `Forms.tsx` | Tesseract read the sample PNG locally. Tests check ambiguous totals, unsupported content, no write before review and duplicate rejection. OCR confidence describes text recognition only. |
| 9 | `mobile/Ask.tsx`, `app.json`, `backend/copilot.py` | Hindi joins Kannada and English. Tests cover typed transcripts, suggested prompts and mocked Web Speech events. A device build with the speech recognition plugin is required for native microphone access. Actual language support depends on installed services. |
| 10 | `backend/briefings.py`, `002.sql`, `mobile/Briefings.tsx` | Tested two daily slots, idempotence, isolation and deletion on opt-out. The API checks every five minutes. Home polls the inbox every minute. No external pushes or background delivery while the API is stopped. |
| 11 | `backend/timeline.py`, `mobile/Timeline.tsx` | Checked the 30 points, delayed receipts, days off, one-time costs and missing inputs. Day one includes today. Each successive seven-day block assumes the same estimate. A gap means falling below the reserve. |
| 12 | `backend/forecast.py`, `mobile/Dashboard.tsx` | A simple exponential smoother uses three to eight complete weeks of gross income. Each held-out week uses only previous weeks. Ravi's single held-out error is ₹2,450 and the next estimate is ₹5,775. The displayed spread uses the largest observed error. It cannot establish statistical coverage. |
| 13 | `backend/identity.py`, `db.py`, `003.sql`, `mobile/Identity.tsx`, `Dockerfile` | Single-use recovery, replacement, expiry on logout, isolation and sealed new profiles were tested. No hosted identity service or public deployment. Docker was unavailable locally. |
| 14 | `.github/workflows/check.yml`, `mobile/upgrades.mjs` | The original workflow defined lint, PostgreSQL tests, web and Android exports, Chromium browser checks and an image build. The matching demo can be checked out at `e23cd26`. |
| 15 | `backend/feed.py`, `004.sql`, `mobile/Feed.tsx` | Synthetic provider only. Tested explicit permission, preview revision binding, revocation, duplicate import and a ₹410 net increment. The earlier mock incentive remains separate. No live account access or payment credentials. |

## Operational settings

- **Model routing** uses a server-side `SHIFT_LLM_URL` pointing to a chat-completions endpoint with JSON-schema support. Set `SHIFT_LLM_MODEL` and, if required, `SHIFT_LLM_KEY` in the server environment. Use HTTPS or the supported local HTTP loopback addresses. No provider is configured by default. Only enable the switch with an approved provider. The provider receives the question, which may itself contain sensitive data. Do not enter secrets. No ledger is included. Responses are limited to five named routes and use deterministic templates.
- **Image input** accepts English INR PNG or JPEG samples under 2 MB and at most six megapixels. The scanner recognises selected labels such as Total INR, Earnings and Payout plus ISO dates. The server processes images in memory. It stores a fingerprint with a confirmed entry. Different crops may evade exact duplicate checks. A reference adds a separate uniqueness check. The app never marks a scan as partner-verified.
- **Briefings** run after 07:00 India time for daily or Sunday schedules. Twice daily adds a 19:00 slot. Missed days are not backfilled. Disabling clears saved snapshots. Briefings use the existing cash and bill assumptions. Reconcile cash manually. Only the newest five snapshots are shown.
- **Session protection** uses opaque seven-day bearer tokens. Recovery codes are single-use bearer secrets. Server-side hashes support lookup and rotation. The local profile key lives in `%LOCALAPPDATA%\ShiftShieldDemo\profiles.key`. Protect and retain it. Only new profile JSON is encrypted. Existing plaintext profiles, sources, ledger amounts, events, and inbox summaries still require protected storage. Recovery cannot restore a lost encryption key.
- **Container configuration** requires a dedicated PostgreSQL `DATABASE_URL` and a stable Fernet `SHIFT_PROFILE_KEY` from your secret manager. Generate a new key once for a new deployment with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Never commit the result. The Dockerfile serves on port 8000. Staging still needs a chosen host, private database, HTTPS and appropriate access controls. Production data and payments remain out of scope.

## Reproduce checks

With the local API running, use the commands in README. The targeted pytest files are `test_routing.py`, `test_ocr.py`, `test_hindi.py`, `test_briefings.py`, `test_timeline.py`, `test_forecast.py`, `test_identity.py` and `test_feed.py`. The upgrade browser test includes the feed, forecast, timeline, Hindi prompt, receipt preview, briefing activation and recovery. The speech suite substitutes browser events for actual microphone and playback. Android export generates a bundle only.
