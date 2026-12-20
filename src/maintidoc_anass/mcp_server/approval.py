import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

KEY_FILE = Path("data/approval.key")
TTL_SECONDS = 15 * 60
DRAFT_FIELDS = ("equipment_id", "title", "description", "sources")


class ApprovalError(Exception):
    """Jeton absent, falsifie, expire ou ne correspondant pas au ticket valide."""


def _secret() -> bytes:
    env = os.environ.get("MAINTIDOC_APPROVAL_SECRET")
    if env:
        return env.encode()
    if not KEY_FILE.exists():
        KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
        KEY_FILE.write_text(secrets.token_hex(32), encoding="utf-8")
    return KEY_FILE.read_text(encoding="utf-8").strip().encode()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(body: str) -> str:
    return _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())


def draft_hash(draft: dict) -> str:
    canonical = {k: draft[k] for k in DRAFT_FIELDS}
    canonical["sources"] = list(canonical["sources"])
    data = json.dumps(canonical, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(data.encode()).hexdigest()


def issue_token(draft: dict, approved_by: str, ttl: int = TTL_SECONDS) -> str:
    """Appele UNIQUEMENT par l'application, apres le clic humain sur Valider."""
    payload = {
        "h": draft_hash(draft),
        "by": approved_by,
        "exp": int(time.time()) + ttl,
        "n": secrets.token_hex(8),  # identifiant unique : cle d'idempotence
    }
    body = _b64(json.dumps(payload, sort_keys=True).encode())
    return f"{body}.{_sign(body)}"


def verify_token(token: str, draft: dict) -> dict:
    try:
        body, signature = token.split(".")
    except (AttributeError, ValueError):
        raise ApprovalError("jeton mal forme") from None
    if not hmac.compare_digest(signature, _sign(body)):
        raise ApprovalError("signature invalide")
    payload = json.loads(_unb64(body))
    if payload["exp"] < time.time():
        raise ApprovalError("jeton expire")
    if payload["h"] != draft_hash(draft):
        raise ApprovalError("le ticket ne correspond pas a celui qui a ete valide")
    return payload