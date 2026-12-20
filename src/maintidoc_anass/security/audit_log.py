"""Journal de securite minimal : qui a fait quoi, sans donnees sensibles.

Ce qui est ecrit : nom d'utilisateur, type d'evenement, motifs, identifiant de ticket.
Ce qui n'est JAMAIS ecrit : mot de passe, contenu des questions, passages des manuels,
jeton d'approbation.
"""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_PATH = Path(os.environ.get("MAINTIDOC_SECURITY_LOG", "data/logs/security.log"))
_logger = logging.getLogger("maintidoc.security.audit")


def _setup() -> None:
    if _logger.handlers:
        return
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(LOG_PATH, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    _logger.addHandler(handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False


def event(kind: str, **fields) -> None:
    """Ecrit une ligne. Les champs autorises sont filtres : tout le reste est ignore."""
    _setup()
    allowed = {"user", "reason", "motifs", "ticket_id", "ip", "count"}
    safe = {k: v for k, v in fields.items() if k in allowed}
    details = " ".join(f"{k}={str(v)[:120]}" for k, v in safe.items())
    _logger.info("%s %s", kind, details)