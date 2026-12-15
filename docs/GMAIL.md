# Gmail fixture connector

ShiftShield requests a single Google scope, `gmail.readonly`, to read approved fixture message bodies and catch up through Gmail history. Google classifies this scope as restricted. The default is disabled. Phase 04 uses mocked Google endpoints and fictional messages. [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)

## Configure an approved staging deployment

1. Use an isolated Gmail account containing only fictional test mail. Enable the Gmail API in an approved Google Cloud project, register a web OAuth client and add that account to the consent screen's test users. Register the exact HTTPS callback `/api/v1/connections/gmail/callback` on the staging API origin. [Google web server OAuth](https://developers.google.com/identity/protocols/oauth2/web-server)
2. Set `APP_ENV=staging` and `DEMO_ENABLED=false`. Configure the existing Auth0 API audience and a dedicated staging identity. Sign in once so the API creates its worker. Set `GMAIL_WORKER_ID` to that worker's UUID. The backend requires this identity for authorization, sync and review.
3. Set `GMAIL_TEST_ACCOUNT` to the fixture Gmail address, `GMAIL_SENDER` to the fictional mail sender and `GMAIL_LABEL_ID` to the ID of a custom label applied only to approved fixtures. Inject `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REDIRECT_URI` and a dedicated `GMAIL_TOKEN_KEY` generated with `cryptography.fernet.Fernet.generate_key()`. Preserve the encryption key with the deployment's secrets. A changed key requires returning to the original key for provider revocation or revoking from the test Google account and reauthorizing.
4. Back up the staging database and run `alembic upgrade head`. The head is `0006_gmail_oauth`. The encryption key stays outside the database. The callback query includes an OAuth code, so configure the ingress or reverse proxy to omit its query string, as the API does for its own access logs. Disable HTTP request tracing for token exchange.
5. After Google approval, set `GMAIL_PROVIDER_APPROVED=true` and `GMAIL_ENABLED=true`. Build the staging Expo web app with `EXPO_PUBLIC_GMAIL_FIXTURE_WEB=true`, `EXPO_PUBLIC_API_BASE_URL`, and Auth0 SPA settings `EXPO_PUBLIC_AUTH0_DOMAIN`, `EXPO_PUBLIC_AUTH0_CLIENT_ID` and `EXPO_PUBLIC_AUTH0_AUDIENCE`. In Auth0, register the web origin as the callback and allowed web origin. Serve web and API on the same HTTPS site, using the web origin in `CORS_ORIGINS`. The browser sends the OAuth cookie to the API host. [Auth0 SPA SDK](https://auth0.com/docs/libraries/auth0-single-page-app-sdk)
6. In the staging inbox, sign in, choose **Connect Gmail**, finish consent in the new tab and select **Refresh**. **Sync Gmail** queues one page. The page shows the last successful sync, job failures and pending candidates. **Disconnect** stops processing immediately upon commit. If Google is temporarily unavailable, use **Retry Google revocation**. A pending remote revocation holds the encrypted token solely for that retry.

## Fixture format

Apply the configured label to plain-text mail from the configured sender. Use an exact subject and one matching line of text.

| Subject | Body example | Candidate |
|---|---|---|
| ShiftShield fixture fuel receipt | `Fuel INR 245.50 on 2026-12-13` | Work-related expense |
| ShiftShield fixture payout receipt | `Payout received INR 850.00 on 2026-12-13` | Receipt recorded separately from earnings |

Gmail profile verification precedes message access. A metadata request checks the custom label, sender and subject before a body request. The full response must satisfy the same checks. Messages in spam, trash, drafts or sent mail are ignored. A strict single-line parser accepts only the fixture formats above. OTP messages, unrelated prose, multipart bodies and attachments are excluded. The application retains a digest of the mailbox and Gmail event identity with typed financial fields. Message bodies, headers and subjects stay out of persistent records and logs. Sender-header matching filters this isolated fixture mailbox and carries no bank verification claim.

## Sync and recovery

- Authorization uses a 10-minute, one-time state tied to the authenticated worker session and a Secure HttpOnly browser cookie. The backend exchanges the code with S256 PKCE. Refresh tokens are encrypted and bound to the worker and connection. Access tokens are short-lived and used in memory.
- Initial sync records the current mailbox history ID, then reads up to ten five-message pages from the past seven days. A history 404 starts the same bounded recovery. After the final backfill page the cursor resumes from the history ID captured before the scan. A limit failure is shown in the job history. Reduce the volume in the fixture label and reconnect to restart an exhausted backfill. [Gmail synchronization](https://developers.google.com/workspace/gmail/api/guides/sync)
- History pages preserve their starting ID until the final page. The queue commits each cursor with all accepted events. The worker's mailbox and message digest prevent duplicate candidates across retries, overlapping pages and reauthorization.
- Sync uses polling requests to Google, initiated by **Sync Gmail** and processed by the durable queue. The tests replay duplicate history deliveries within and across pages. The implementation has no Pub/Sub subscription or push endpoint.
- Revocation cancels queued and leased jobs under the same lock used for collection. Google revocation is attempted after local revocation commits. A successful response clears the encrypted credential. Revoking the associated consent uses the same sequence.
- SQLite migration and mocked connector tests run with `python -m pytest -q -W error` from backend. Direct downgrade of 0006 is guarded once Gmail connection history exists. Recover using the backup or a forward migration.

[Mocked Google contract tests](../backend/tests/test_gmail_connector.py) · [Queue and ledger contracts](INBOX.md)
