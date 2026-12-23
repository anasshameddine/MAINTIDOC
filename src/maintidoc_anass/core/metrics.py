"""Surveillance : une ligne par appel du graphe (duree, resultat, langue, equipement).

Ni la question, ni la reponse, ni le nom de l'utilisateur ne sont enregistres.
Commun au site web, a Telegram, a Discord et a l'appel : tous passent par graph.safe_invoke.
"""
import json
import logging
import os
import threading
import time
from pathlib import Path

log = logging.getLogger("maintidoc.metrics")
_lock = threading.Lock()


def path() -> Path:
    return Path(os.environ.get("MAINTIDOC_METRICS_LOG", "data/logs/metrics.jsonl"))


def classify(result: dict) -> str:
    """Resultat d'un appel du graphe, en un mot."""
    if "__interrupt__" in result:
        return result["__interrupt__"][0].value["type"]  # clarification ou validation
    trace = result.get("trace") or []
    if "erreur : moteur IA injoignable" in trace:
        return "erreur_ollama"
    if "erreur interne" in trace:
        return "erreur_interne"
    if "garde : question refusee" in trace:
        return "bloque"
    if result.get("ticket_id"):
        return "ticket_cree"
    if result.get("ticket_error"):
        return "erreur_ticket"
    if result.get("ticket_draft"):
        return "ticket_refuse"
    if result.get("equipment") is None:
        return "non_identifie"
    if result.get("doc_refused") and not result.get("history"):
        return "refus"
    return "repondu"


def record(result: dict, seconds: float, new_question: bool) -> None:
    """N'echoue jamais : une panne de la surveillance ne doit pas bloquer la reponse."""
    try:
        line = json.dumps({
            "quand": round(time.time()),
            "question": new_question,  # False : reponse a une clarification ou a une validation
            "resultat": classify(result),
            "secondes": round(seconds, 2),
            "langue": result.get("lang"),
            "equipement": result.get("equipment"),
        })
        with _lock:
            path().parent.mkdir(parents=True, exist_ok=True)
            with path().open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
    except Exception:
        log.warning("mesure non enregistree", exc_info=True)


def load() -> list[dict]:
    if not path().exists():
        return []
    rows = []
    for line in path().read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:  # ligne coupee par un arret brutal
            continue
    return rows
