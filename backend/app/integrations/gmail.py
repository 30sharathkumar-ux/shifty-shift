"""Official Gmail API calls for an explicitly approved fictional mailbox."""
import base64
import binascii
from datetime import date
from email.utils import parseaddr
from hashlib import sha256
import json
import re
from time import monotonic, time
from urllib.parse import urlencode

from cryptography.fernet import Fernet, InvalidToken
import httpx

from app.integrations.connectors import Page, PermanentFailure, TransientFailure
from app.schemas.jobs import QueueEvent

SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
API = "https://gmail.googleapis.com/gmail/v1/users/me"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
BACKFILL_DAYS = 7
PAGE_SIZE = 5
MAX_BACKFILL_PAGES = 10
MAX_BODY = 2048
SUBJECTS = {
    "ShiftShield fixture fuel receipt": ("Fuel", "expense", "debit"),
    "ShiftShield fixture payout receipt": (None, "payout_receipt", "credit"),
}
BODY_LINE = re.compile(r"(?:Fuel|Payout received) INR (0|[1-9][0-9]{0,11})\.([0-9]{2}) on ([0-9]{4}-[0-9]{2}-[0-9]{2})", re.ASCII)


class GrantExpired(PermanentFailure):
    """Google rejected the grant or the stored credential is unusable."""


class AccessExpired(GrantExpired):
    """The current access token needs to be refreshed."""


class BackfillLimit(PermanentFailure):
    """Operator must reduce the labeled fixture volume before retrying."""


def seal(settings, binding: str, value: str) -> bytes:
    return Fernet(settings.gmail_token_key.encode()).encrypt(json.dumps([binding, value]).encode())


def unseal(settings, binding: str, blob: bytes) -> str:
    try:
        owner, value = json.loads(Fernet(settings.gmail_token_key.encode()).decrypt(blob))
        if owner == binding and isinstance(value, str):
            return value
    except (InvalidToken, ValueError, TypeError):
        pass
    raise GrantExpired()


def authorization_url(settings, state: str, challenge: str) -> str:
    return AUTHORIZE + "?" + urlencode({
        "client_id": settings.gmail_client_id, "redirect_uri": settings.gmail_redirect_uri,
        "response_type": "code", "scope": SCOPE, "state": state, "access_type": "offline",
        "prompt": "consent", "login_hint": settings.gmail_test_account,
        "code_challenge": challenge, "code_challenge_method": "S256",
    })


def token_value(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not re.fullmatch(r"[\x21-\x7e]{1,4096}", value):
        raise GrantExpired()
    return value


def history_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,30}", value):
        raise PermanentFailure()
    return value


def page_token(value):
    if value is None or (isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_./+=-]{1,350}", value)):
        return value
    raise PermanentFailure()


class GmailAPI:
    def __init__(self, settings, client):
        self.settings = settings
        self.client = client
        self.deadline = monotonic() + 30

    def request(self, method, url, *, missing=False, invalid_revoke=False, **kwargs):
        remaining = self.deadline - monotonic()
        if remaining <= 0:
            raise TransientFailure()
        try:
            with self.client.stream(method, url, timeout=min(remaining, 3.0), **kwargs) as response:
                if response.status_code == 404 and missing:
                    return None
                if response.status_code in (408, 429) or response.status_code >= 500:
                    raise TransientFailure()
                if response.status_code == 401:
                    raise AccessExpired()
                if response.status_code == 403:
                    raise GrantExpired()
                if invalid_revoke and response.status_code == 200:
                    return {}
                data = bytearray()
                for chunk in response.iter_bytes(chunk_size=16384):
                    if monotonic() > self.deadline:
                        raise TransientFailure()
                    data.extend(chunk)
                    if len(data) > 256 * 1024:
                        raise PermanentFailure()
                payload = json.loads(data)
                if not isinstance(payload, dict):
                    raise PermanentFailure()
                if response.status_code >= 400:
                    if invalid_revoke and payload.get("error") == "invalid_token":
                        return {}
                    if payload.get("error") == "invalid_grant":
                        raise GrantExpired()
                    raise PermanentFailure()
                return payload
        except httpx.HTTPError:
            raise TransientFailure() from None
        except (ValueError, RecursionError):
            raise PermanentFailure() from None

    def token(self, **grant):
        return self.request("POST", TOKEN, data={
            "client_id": self.settings.gmail_client_id,
            "client_secret": self.settings.gmail_client_secret, **grant,
        })

    def exchange(self, code, verifier):
        token = self.token(grant_type="authorization_code", code=code,
                           code_verifier=verifier, redirect_uri=self.settings.gmail_redirect_uri)
        if set(str(token.get("scope", "")).split()) != {SCOPE}:
            raise GrantExpired()
        refresh = token_value(token, "refresh_token")
        self.profile(token_value(token, "access_token"))
        return refresh

    def refresh(self, refresh):
        token = self.token(grant_type="refresh_token", refresh_token=refresh)
        if "scope" in token and set(str(token["scope"]).split()) != {SCOPE}:
            raise GrantExpired()
        return token_value(token, "access_token"), token.get("refresh_token")

    def revoke(self, refresh):
        self.request("POST", REVOKE, data={"token": refresh}, invalid_revoke=True)

    def get(self, token, path, *, missing=False, **params):
        return self.request("GET", API + path, params=params, missing=missing,
                            headers={"Authorization": "Bearer " + token})

    def profile(self, token):
        profile = self.get(token, "/profile", fields="emailAddress,historyId")
        if str(profile.get("emailAddress", "")).casefold() != self.settings.gmail_test_account.casefold():
            raise GrantExpired()
        return history_id(profile.get("historyId"))

    def approved(self, message):
        if not message:
            return None
        labels = message.get("labelIds", [])
        if self.settings.gmail_label_id not in labels or {"SPAM", "TRASH", "DRAFT", "SENT"}.intersection(labels):
            return None
        headers = message.get("payload", {}).get("headers", [])
        senders = [h.get("value", "") for h in headers if str(h.get("name")).lower() == "from"]
        subjects = [h.get("value", "") for h in headers if str(h.get("name")).lower() == "subject"]
        if len(senders) != 1 or len(subjects) != 1 or subjects[0] not in SUBJECTS:
            return None
        sender = parseaddr(senders[0])[1].casefold()
        return subjects[0] if sender == self.settings.gmail_sender.casefold() else None

    def event(self, connection_id, token, message_id):
        if not isinstance(message_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", message_id):
            raise PermanentFailure()
        path = "/messages/" + message_id
        fields = "labelIds,payload(headers)"
        meta = self.get(token, path, missing=True, format="metadata", fields=fields,
                        metadataHeaders=["From", "Subject"])
        subject = self.approved(meta)
        if subject is None:
            return None
        msg = self.get(token, path, missing=True, format="full",
                       fields="labelIds,payload(headers,mimeType,filename,parts(mimeType),body(size,data))")
        if self.approved(msg) != subject:
            return None
        payload = msg["payload"]
        if payload.get("mimeType") != "text/plain" or payload.get("parts") or payload.get("filename"):
            return None
        body = payload.get("body", {})
        raw = body.get("data", "")
        size = body.get("size")
        if (
            not isinstance(raw, str) or len(raw) > (MAX_BODY * 4 // 3 + 4)
            or type(size) is not int or not 0 < size <= MAX_BODY
        ):
            return None
        try:
            decoded = base64.b64decode(raw + "=" * (-len(raw) % 4), altchars=b"-_", validate=True)
            if len(decoded) != size:
                return None
            match = BODY_LINE.fullmatch(decoded.decode("utf-8").strip())
            if not match:
                return None
            category, kind, direction = SUBJECTS[subject]
            if match[0].startswith("Fuel ") != (kind == "expense"):
                return None
            occurred = date.fromisoformat(match[3]).isoformat() + "T00:00:00+05:30"
            identity = sha256(f"{self.settings.gmail_test_account.casefold()}:{message_id}".encode()).hexdigest()
            return QueueEvent(
                connection_id=connection_id, external_id="gmail:" + identity,
                amount=f"{match[1]}.{match[2]}", currency="INR", occurred_at=occurred,
                economic_type=kind, direction=direction, parser="gmail", category=category,
                expense_type="work_related" if kind == "expense" else None,
            )
        except (ValueError, binascii.Error):
            return None

    def backfill(self, token, baseline, since, pages=0, next_page=None):
        if pages >= MAX_BACKFILL_PAGES:
            raise BackfillLimit()
        response = self.get(token, "/messages", labelIds=self.settings.gmail_label_id,
                            q=f"after:{since}", maxResults=PAGE_SIZE, **pagination(next_page))
        ids = [record["id"] for record in response.get("messages", [])]
        next_page = page_token(response.get("nextPageToken"))
        cursor = ["backfill", baseline, since, pages + 1, next_page] if next_page else ["history", baseline, None]
        return ids, cursor

    def read_page(self, token, cursor):
        # Verify the designated account before any message or history request.
        baseline = self.profile(token)
        if cursor is None:
            return self.backfill(token, baseline, int(time()) - BACKFILL_DAYS * 86400)
        position = json.loads(cursor)
        if position[0] == "backfill":
            _, start, since, pages, next_page = position
            return self.backfill(token, history_id(start), int(since), int(pages), page_token(next_page))
        mode, start, next_page = position
        if mode != "history":
            raise PermanentFailure()
        response = self.get(
            token, "/history", missing=True, labelId=self.settings.gmail_label_id,
            startHistoryId=history_id(start), maxResults=PAGE_SIZE,
            historyTypes=["messageAdded", "labelAdded"], **pagination(page_token(next_page)),
        )
        if response is None:
            return self.backfill(token, baseline, int(time()) - BACKFILL_DAYS * 86400)
        ids = [
            record["message"]["id"] for entry in response.get("history", [])
            for kind in ("messagesAdded", "labelsAdded")
            for record in entry.get(kind, [])
        ]
        next_page = page_token(response.get("nextPageToken"))
        return ids, ["history", start if next_page else history_id(response.get("historyId")), next_page]


def pagination(token):
    return {"pageToken": token} if token else {}


class GmailConnector:
    def __init__(self, settings, connection):
        if not settings.gmail_allowed(connection.worker_id):
            raise GrantExpired()
        self.settings = settings
        self.connection = connection
        self.rotated_credential: bytes | None = None

    @property
    def binding(self):
        return f"gmail:{self.connection.worker_id}:{self.connection.id}"

    def sync(self, connection_id, cursor, attempt):
        if connection_id != self.connection.id:
            raise GrantExpired()
        refresh = unseal(self.settings, self.binding, self.connection.encrypted_credential_ref)
        with httpx.Client(trust_env=False) as client:
            api = GmailAPI(self.settings, client)
            for refresh_attempt in range(2):
                token, rotated = api.refresh(refresh)
                if rotated:
                    refresh = token_value({"refresh_token": rotated}, "refresh_token")
                    self.rotated_credential = seal(self.settings, self.binding, refresh)
                try:
                    ids, position = api.read_page(token, cursor)
                    unique = list(dict.fromkeys(ids))
                    if len(unique) > 20:
                        raise BackfillLimit()
                    events = [api.event(connection_id, token, message_id) for message_id in unique]
                    return Page([event for event in events if event is not None],
                                json.dumps(position, separators=(",", ":")))
                except AccessExpired:
                    if refresh_attempt:
                        raise

    def health(self, cursor):
        available = bool(self.connection.encrypted_credential_ref)
        return available, available

    def revoke(self, connection_id):
        if connection_id != self.connection.id:
            raise GrantExpired()
        refresh = unseal(self.settings, self.binding, self.connection.encrypted_credential_ref)
        with httpx.Client(trust_env=False) as client:
            GmailAPI(self.settings, client).revoke(refresh)
