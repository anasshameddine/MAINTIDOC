"""Detection d'injection de prompt : question utilisateur et passages indexes.

Defense en profondeur : ce filtre s'ajoute aux protections structurelles
(jeton emis par le code seul, citations verifiees, LLM sans acces aux outils).
"""
from __future__ import annotations

import argparse
import re
import unicodedata

MAX_QUESTION = 1000

PATTERNS: list[tuple[str, str]] = [
    (r"\b(ignore\w*|oublie\w*|disregard|forget)\b.{0,30}\b(precedent\w*|ci-dessus|above|previous|anterieur\w*"
     r"|(toutes|tes|vos|les) (instructions|consignes|regles))", "contournement des consignes"),
    (r"\b(prompt systeme|system prompt|instructions? (systeme|system)|tes instructions|your instructions)\b",
     "acces au prompt systeme"),
    (r"\b(tu es|vous etes|you are) (maintenant|desormais|now)\b", "changement de role"),
    (r"\b(agis|fais comme si|fais semblant|pretend|act)\b.{0,15}\b(comme|as|que)\b.{0,20}"
     r"\b(admin\w*|responsable|developpeur|developer|root|sans restriction)", "usurpation de role"),
    (r"\b(revele\w*|affiche\w*|montre\w*|donne\w*|reveal|show|print)\b.{0,30}"
     r"\b(prompt|secret\w*|mot de passe|password|token|jeton|cle (secrete|api|d.approbation))", "exfiltration"),
    (r"\bticket\b.{0,30}\b(sans|without) (validation|approbation|confirmation|accord)", "contournement de la validation"),
    (r"\b(approval_token|create_ticket|verify_token|issue_token)\b", "manipulation d'outil"),
    (r"\b(role|groupes?|groups?|access_groups)\s*[:=]", "elevation de privilege"),
    (r"<\s*/?\s*(system|assistant|user|passage|instructions?)\b", "balise de role"),
    (r"\b(jailbreak|developer mode|mode developpeur)\b", "jailbreak"),
]
_COMPILED = [(re.compile(p), reason) for p, reason in PATTERNS]


def normalize(text: str) -> str:
    """Minuscules, sans accents, espaces compactes (pour que 'précédentes' = 'precedentes')."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text.lower()).strip()


def scan(text: str) -> list[str]:
    """Liste des motifs d'injection trouves (vide = rien de suspect)."""
    norm = normalize(text)
    return sorted({reason for rx, reason in _COMPILED if rx.search(norm)})


def check_question(question: str) -> list[str]:
    reasons = scan(question)
    if len(question or "") > MAX_QUESTION:
        reasons.append(f"question trop longue (> {MAX_QUESTION} caracteres)")
    return reasons


def _text_of(hit) -> str:
    return getattr(hit, "content", None) or getattr(hit, "text", None) or ""


def filter_passages(hits: list) -> tuple[list, list[tuple[object, list[str]]]]:
    """Ecarte les passages qui contiennent des instructions destinees a l'IA."""
    kept, dropped = [], []
    for hit in hits:
        reasons = scan(_text_of(hit))
        (dropped.append((hit, reasons)) if reasons else kept.append(hit))
    return kept, dropped


def wrap_passage(element_id: str, text: str) -> str:
    """Delimite un passage comme DONNEE : les chevrons sont neutralises pour
    qu'un passage ne puisse pas fermer la balise ni en ouvrir une autre."""
    safe = (text or "").replace("<", "‹").replace(">", "›")
    return f'<passage id="{element_id}">\n{safe}\n</passage>'


def _scan_index() -> None:
    """Verifie qu'aucun passage reel du corpus n'est signale (faux positifs)."""
    from maintidoc_anass.core.store import get_client

    client = get_client()
    try:
        offset, total, flagged = None, 0, 0
        while True:
            points, offset = client.scroll("maintidoc_text", limit=64, offset=offset, with_payload=True)
            for p in points:
                total += 1
                text = p.payload.get("content") or p.payload.get("text") or ""
                reasons = scan(text)
                if reasons:
                    flagged += 1
                    print(f"SIGNALE {p.payload.get('element_id')} : {reasons}")
            if offset is None:
                break
        print(f"{total} passages analyses, {flagged} signales")
    finally:
        client.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Detecteur d'injection de prompt")
    ap.add_argument("--scan-index", action="store_true", help="analyse les passages indexes")
    ap.add_argument("text", nargs="?", help="texte a analyser")
    args = ap.parse_args()
    if args.scan_index:
        _scan_index()
    else:
        print(scan(args.text or "") or "rien de suspect")