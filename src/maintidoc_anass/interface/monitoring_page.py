"""Page de surveillance (/md-monitoring), reservee au role responsable."""
import html
import os
import statistics
import time
import urllib.request

from maintidoc_anass.core import metrics

LABELS = {
    "repondu": "Réponse donnée",
    "refus": "Refus (non trouvé dans la documentation)",
    "clarification": "Demande de précision",
    "validation": "Brouillon de ticket proposé",
    "ticket_cree": "Ticket créé",
    "ticket_refuse": "Ticket refusé par l'utilisateur",
    "non_identifie": "Équipement non identifié",
    "bloque": "Question bloquée (injection)",
    "erreur_ollama": "Erreur : Ollama injoignable",
    "erreur_ticket": "Erreur : création du ticket",
    "erreur_interne": "Erreur interne",
}
ANSWERED = {"repondu", "refus", "validation"}  # appels ou le modele a travaille
PERIODS = (("24 dernières heures", 24 * 3600), ("7 derniers jours", 7 * 24 * 3600), ("Depuis le début", None))


def summarize(rows: list[dict]) -> dict:
    answered = [r for r in rows if r["resultat"] in ANSWERED]
    times = sorted(r["secondes"] for r in answered)
    return {
        "questions": sum(1 for r in rows if r["question"]),
        "mediane": statistics.median(times) if times else None,
        "p95": times[max(0, -(-95 * len(times) // 100) - 1)] if times else None,
        "refus": sum(r["resultat"] == "refus" for r in answered) / len(answered) if answered else None,
        "erreurs": sum(r["resultat"].startswith("erreur") for r in rows),
    }


def _reachable(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200
    except Exception:
        return False


def services() -> list[tuple[str, bool]]:
    ollama = os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434"
    ollama = (ollama if "://" in ollama else f"http://{ollama}").replace("0.0.0.0", "127.0.0.1")
    states = [("Ollama (modèles)", _reachable(f"{ollama.rstrip('/')}/api/version"))]
    qdrant = os.environ.get("QDRANT_URL")
    if qdrant:
        states.append(("Qdrant (base vectorielle)", _reachable(f"{qdrant.rstrip('/')}/healthz")))
    return states


def _seconds(value) -> str:
    return "–" if value is None else f"{value:.1f} s".replace(".", ",")


def _table(head: list[str], rows: list[list[str]]) -> str:
    cells = lambda tag, row: "".join(f"<{tag}>{html.escape(str(c))}</{tag}>" for c in row)
    body = "".join(f"<tr>{cells('td', row)}</tr>" for row in rows)
    return f"<table><thead><tr>{cells('th', head)}</tr></thead><tbody>{body}</tbody></table>"


def render(now: float | None = None) -> str:
    now = now or time.time()
    rows = metrics.load()
    periods = [(name, [r for r in rows if span is None or r["quand"] >= now - span]) for name, span in PERIODS]

    status = "".join(
        f'<li class="{"ok" if up else "ko"}">{html.escape(name)} : {"joignable" if up else "injoignable"}</li>'
        for name, up in services()
    )
    overview = []
    for name, part in periods:
        s = summarize(part)
        rate = "–" if s["refus"] is None else f"{round(100 * s['refus'])} %"
        overview.append([name, s["questions"], _seconds(s["mediane"]), _seconds(s["p95"]), rate, s["erreurs"]])

    results = [
        [label, *(sum(r["resultat"] == key for r in part) for _, part in periods)]
        for key, label in LABELS.items()
        if any(r["resultat"] == key for r in rows)
    ]
    recent = [
        [time.strftime("%d/%m %H:%M", time.gmtime(r["quand"] + 3600 * int(os.environ.get("MAINTIDOC_UTC_OFFSET", "0")))),
         LABELS.get(r["resultat"], r["resultat"]), _seconds(r["secondes"]),
         r.get("equipement") or "–", r.get("langue") or "–"]
        for r in reversed(rows[-15:])
    ]
    if rows:
        content = (
            "<h2>Vue d'ensemble</h2>"
            + _table(["Période", "Questions", "Temps médian", "Temps p95", "Taux de refus", "Erreurs"], overview)
            + "<h2>Résultats</h2>" + _table(["Résultat", *(name for name, _ in PERIODS)], results)
            + "<h2>Derniers appels</h2>"
            + _table(["Heure", "Résultat", "Durée", "Équipement", "Langue"], recent)
        )
    else:
        content = "<p>Aucune mesure pour le moment : posez une question, puis actualisez.</p>"
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="30">
<title>Surveillance · MaintiDoc</title>
<link rel="stylesheet" href="/md-assets/tokens.css">
<style>
body {{margin:0; padding:24px 16px 48px; background:var(--md-paper); color:var(--md-ink); font:var(--md-t-md)/1.5 var(--md-sans);}}
main {{max-width:860px; margin:0 auto; overflow-x:auto;}}
h1 {{font-size:var(--md-t-xl); margin:0 0 4px;}} h2 {{font-size:var(--md-t-lg); margin:32px 0 8px;}}
a {{color:var(--md-green-700);}} p, li {{color:var(--md-ink-2);}}
ul {{list-style:none; padding:0; display:flex; gap:8px; flex-wrap:wrap;}}
li {{border:1px solid var(--md-line); border-radius:var(--md-r); padding:4px 12px;}}
li.ko {{color:var(--md-err); background:var(--md-err-bg); border-color:var(--md-err);}}
table {{width:100%; border-collapse:collapse;}}
th, td {{text-align:left; padding:8px 12px 8px 0; border-bottom:1px solid var(--md-line); font-variant-numeric:tabular-nums;}}
th {{font-weight:600; font-size:var(--md-t-sm); color:var(--md-ink-3);}}
</style></head><body><main>
<h1>Surveillance</h1>
<p><a href="/">Retour à l'assistant</a> · actualisation automatique toutes les 30 s</p>
<ul>{status}</ul>
{content}
</main></body></html>"""
