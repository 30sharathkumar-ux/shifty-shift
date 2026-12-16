"""Authentication, scope checking, and worker context binding for Finance MCP."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import InvalidCredentials, authenticate
from app.models.tables import Worker


class MCPAuthorizationError(PermissionError):
    """Raised when an MCP request lacks valid authentication, scope, or tenant access."""


@dataclass(frozen=True)
class MCPWorkerContext:
    worker: Worker
    scopes: frozenset[str]
    token_mode: str
    token_id: str | None


def authenticate_mcp_token(
    db: Session,
    *,
    bearer_token: str,
    required_scope: str = "mcp:read",
    allowed_scopes: frozenset[str] | None = None,
    settings: Settings | None = None,
) -> MCPWorkerContext:
    """Validate bearer token using ShiftShield's session verifier and enforce MCP scopes."""
    token = (bearer_token or "").strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not token:
        raise MCPAuthorizationError("Missing bearer token for MCP invocation")

    cfg = settings or get_settings()
    try:
        session = authenticate(db, token, cfg)
    except InvalidCredentials as exc:
        raise MCPAuthorizationError("Invalid, expired, or revoked MCP token") from exc

    worker = db.get(Worker, session.worker_id)
    if worker is None or worker.is_synthetic != cfg.local:
        raise MCPAuthorizationError("Worker not found or mode mismatch for MCP token")

    granted = frozenset({"mcp:read"})
    if allowed_scopes is not None:
        granted = granted & allowed_scopes

    if required_scope not in granted:
        raise MCPAuthorizationError(f"Missing required MCP scope: {required_scope}")

    return MCPWorkerContext(
        worker=worker,
        scopes=granted,
        token_mode="synthetic_demo" if worker.is_synthetic else "production",
        token_id=str(session.id),
    )
