# ADR 0001 · Reproduce the current stack

**Accepted for Phase 00 · 2026-12-13**

The original [CI workflow](../../.github/workflows/ci.yml) selects Python 3.12 and Node 22 on Ubuntu. The local machine defaults to Python 3.11 and Node 24. Python requirements use lower bounds, so two clean installations can resolve different versions.

## Decision

Use a fresh Python 3.12 virtual environment and Node 22 with npm ci. The [Windows snapshot](../baseline/requirements-win-py312.txt) records 63 direct and transitive packages from the successful pip install. Use it as a constraints file with the original requirements for Windows x64 replay. Keep [package-lock.json](../../mobile/package-lock.json) authoritative for mobile. Browser tooling belongs in a separate temporary directory.

Keep FastAPI, Pydantic, SQLAlchemy, Alembic, the Decimal engine, LangGraph and Expo React Native in their existing modules. For local verification use a fresh migrated SQLite file, mock payouts and the built-in no-key providers. Run the bundled web build as well as Metro. A self-contained synthetic run can exercise API and screen integration without provider accounts.

## Consequences

The snapshot retains platform-specific wheels such as psycopg-binary and captures versions only. It supplies neither artifact hashes nor a Linux lock. Existing CI continues resolving Python lower bounds. Validate a separate Linux resolution before adopting a shared lock and refresh snapshots only after rerunning the gates. SQLite exercises the local path. PostgreSQL behavior, native device APIs and live providers require separate evidence. See the [audit](../BASELINE_AUDIT.md) for exact versions and observed failures.
