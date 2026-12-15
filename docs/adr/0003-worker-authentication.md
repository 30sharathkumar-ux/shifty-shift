# ADR 0003 · Worker authentication and session boundaries

**Accepted for the backend · 14 December 2026**

The original development endpoint accepted a caller-selected external ID, and the demo switcher issued credentials for every synthetic record. Existing external IDs alone cannot establish account ownership.

## Decision

Use Auth0 as the configured identity provider for staging and production. Validate an RS256 API access token through PyJWT and the tenant's HTTPS JWKS. Require a matching issuer, API audience, subject, issue and expiry times, and the worker:access scope. Reject machine credentials. A successful exchange establishes a worker session. This establishes authentication only. It makes no claim about age, KYC or eligibility for financial services. [Auth0 token validation](https://auth0.com/docs/secure/tokens/access-tokens/validate-access-tokens) · [PyJWT usage](https://pyjwt.readthedocs.io/en/stable/usage.html)

Map the verified issuer and subject to a single worker in worker_identities. A new binding creates an empty profile. Existing workers require a separately verified linking process. No automatic match on display name, email or external_auth_id is allowed. The application keeps shared local login limited to the three seeded synthetic IDs. Custom local profiles are synthetic and excluded from the switcher.

## Configuration and contract

Use [the environment example](../../.env.example) for local configuration. Without a local signing key the process generates one at startup. The development web origins default to localhost and 127.0.0.1 on port 8081. DEMO_ENABLED=false removes local onboarding and the switcher. Staging and production reject enabled demo mode.

For a configured deployment set APP_ENV to staging or production, configure the database and run Alembic to head before startup. Inject a dedicated high-entropy AUTH_SECRET_KEY of at least 32 characters. Set AUTH0_ISSUER to the exact HTTPS tenant root with a trailing slash and AUTH0_AUDIENCE to the API identifier. Set CORS_ORIGINS to a JSON list of exact HTTPS origins. Omission disables cross-origin browser access outside development and tests.

| Relative to /api/v1 | Contract |
|---|---|
| POST /auth/session | Staging and production only. Send the Auth0 API access token as Bearer. Returns the existing worker, access_token and token_type envelope. |
| GET /auth/sessions | Send the ShiftShield bearer token. Lists the worker’s active session IDs, issue and expiry times in Unix seconds and the current flag. |
| DELETE /auth/sessions/{session_id} | Revoke an owned session. Returns 204 or 404 for an unknown or foreign ID. |
| POST /auth/logout | Revoke the calling session. Returns 204. Subsequent use returns 401. |
| GET /demo/profiles and POST /demo/profiles/seed | Development/test only. Shared synthetic logins. |
| POST /workers | Development/test only. Creates a custom synthetic profile and session. |

PyJWT signs application sessions with HS256. Verification checks the environment, provider configuration, audience, worker, session ID, lifetime and persisted revocation. Sessions expire at the earlier of provider expiry or AUTH_TOKEN_TTL_SECONDS, capped at 86400. A repeated exchange returns the existing active session. The stored fingerprint blocks reuse after revocation or local expiry until provider expiry. A fresh provider credential is then required. Expired rows are pruned on session creation. Local logout covers the ShiftShield session. Upstream logout and provider-side early revocation are separate concerns.

## Operations and limits

The HTTP layer generates X-Request-ID, returns safe detail and request_id fields on application errors, and suppresses raw request targets in Uvicorn access logs. It limits traffic per client IP per process over 60 seconds. Default limits are 240 total and 20 login requests. A 429 includes Retry-After in seconds. Multiple replicas need a shared gateway limit and correctly configured trusted proxy handling.

Migration [0003_worker_sessions](../../backend/alembic/versions/0003_worker_sessions.py) adds two tables. Legacy bearer credentials expire at cutover. For rollback, retain a backup of both tables and revert the service and schema together. Downgrading drops the identity links and session history. Restore the links before resuming provider login to avoid duplicate accounts. Run migration rehearsals only on disposable data.

The existing Expo client uses local demo initialization. A deployed sign-in UI, real Auth0 tenant verification and PostgreSQL rehearsal remain unverified. Phase 01 tests use ephemeral RSA keys and a simulated JWKS response.
