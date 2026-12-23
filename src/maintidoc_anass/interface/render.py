"""Rendu HTML des messages de l'interface web. Tout texte variable est echappe ici."""
import re
from html import escape

from maintidoc_anass.orchestration.doc_agent import source_label
from maintidoc_anass.retrieval.hit import Hit

EQUIPMENT = {
    "SAN-LAB-2000": {"fr": "Baie de stockage", "en": "Storage array"},
    "UPS-LAB-3000": {"fr": "Onduleur", "en": "Power backup (UPS)"},
}
T = {
    "fr": {
        "searching": "Recherche dans les manuels", "resuming": "Traitement de votre réponse",
        "creating": "Création du ticket",
        "clarify": "Ce code ou ce composant peut concerner deux équipements. Lequel est en cause ?",
        "choose": "Équipement concerné", "decide": "Créer ce ticket ?",
        "yes": "Créer le ticket", "no": "Ne pas créer",
        "not_found": "Absent de la documentation", "sources": "Sources", "page": "page",
        "excerpt": "Passage du manuel", "original": "", "no_excerpt": "Extrait non disponible.",
        "text": "Paragraphe", "history": "Antécédents", "no_history": "Aucun antécédent enregistré.",
        "h_date": "Date", "h_asset": "Composant", "h_note": "Intervention", "h_ref": "Référence",
        "duplicate": "Un ticket est déjà ouvert sur ce composant. Aucun nouveau ticket n'a été créé.",
        "created": "Ticket {id} créé", "by": "validé par {user}", "refused": "Ticket non créé, à votre demande.",
        "failed": "Le ticket n'a pas pu être créé : {error}", "draft": "Brouillon de ticket",
        "equipment": "Équipement", "title": "Titre", "description": "Description",
        "unknown": "Équipement non identifié. Précisez s'il s'agit du SAN ou de l'onduleur, puis reposez la question.",
        "copy": "Copier la réponse", "trace": "Détail du traitement", "photo": "Photo jointe",
        "bad_photo": "Cette photo est illisible. Joignez une image JPG ou PNG.",
        "need_text": "Ajoutez une question à votre photo.",
    },
    "en": {
        "searching": "Searching the manuals", "resuming": "Processing your answer",
        "creating": "Creating the ticket",
        "clarify": "This code or component may refer to two pieces of equipment. Which one is affected?",
        "choose": "Affected equipment", "decide": "Create this ticket?",
        "yes": "Create ticket", "no": "Don't create",
        "not_found": "Not in the documentation", "sources": "Sources", "page": "page",
        "excerpt": "Manual passage", "original": "Original manual text, in French", "no_excerpt": "Excerpt not available.",
        "text": "Paragraph", "history": "Maintenance history", "no_history": "No history recorded.",
        "h_date": "Date", "h_asset": "Component", "h_note": "Work done", "h_ref": "Reference",
        "duplicate": "A ticket is already open on this component. No new ticket was created.",
        "created": "Ticket {id} created", "by": "approved by {user}", "refused": "Ticket not created, as you asked.",
        "failed": "The ticket could not be created: {error}", "draft": "Ticket draft",
        "equipment": "Equipment", "title": "Title", "description": "Description",
        "unknown": "Equipment not identified. Say whether it is the SAN or the UPS, then ask again.",
        "copy": "Copy answer", "trace": "Processing details", "photo": "Attached photo",
        "bad_photo": "This photo can't be read. Attach a JPG or PNG image.",
        "need_text": "Add a question to your photo.",
    },
}

CODE_RE = re.compile(
    r"\b((?:AL|INC|FIG|DISC|THERM|BAT|ESC|TCK)-\d+|(?:DIAG|PROC)-[A-Z]+-\d+|B\d{1,2}|T[12])\b"
)
STEP_RE = re.compile(r"(?:^|\s)(\d{1,2})[.)]\s+(?=[A-ZÀ-Ý])")
# texte lu dans l'image et description du VLM : utiles a la recherche, pas a l'affichage
FIGURE_EXTRA_RE = re.compile(r"\s*\|?\s*(?:Texte lu \(OCR\)|Description automatique \(VLM).*", re.S)
SOURCE_RE = re.compile(r"^(?P<doc>.+?) p\.(?P<page>\d+) \((?P<label>.*)\)$")


def _line(text: str) -> str:
    """Echappe le texte et met en evidence les codes techniques."""
    return CODE_RE.sub(r"<code>\1</code>", escape(text.replace("`", "")))


def _body(text: str) -> str:
    """Paragraphes ; une enumeration « 1. … 2. … » devient une vraie liste numerotee."""
    out = []
    for part in filter(None, (p.strip() for p in text.split("\n"))):
        steps = list(STEP_RE.finditer(part))
        if len(steps) >= 2 and [int(m.group(1)) for m in steps] == list(range(1, len(steps) + 1)):
            intro = part[:steps[0].start()].strip()
            if intro:
                out.append(f"<p>{_line(intro)}</p>")
            ends = [m.start() for m in steps[1:]] + [len(part)]
            items = "".join(f"<li>{_line(part[m.end():e].strip())}</li>" for m, e in zip(steps, ends))
            out.append(f"<ol>{items}</ol>")
        else:
            out.append(f"<p>{_line(part)}</p>")
    return "".join(out)


def _wrap(css: str, inner: str) -> str:
    # une seule ligne : le chat interprete le markdown apres une ligne vide
    return f'<div class="md-msg {css}">{inner}</div>'.replace("\n", " ")


def question(text: str) -> str:
    return _wrap("md-q", escape(text).replace("\n", "<br>"))


def reply(label: str) -> str:
    return _wrap("md-reply", escape(label))


def waiting(text: str) -> str:
    return _wrap("md-wait", f'<span role="status">{escape(text)}</span>')


def notice(text: str, kind: str = "info") -> str:
    return _wrap("md-a", f'<p class="md-notice md-{kind}">{_line(text)}</p>')


def _excerpts(hits: list[dict]) -> dict[str, str]:
    """Etiquette de source -> passages reels (deja filtres selon les droits par la recherche)."""
    found: dict[str, list[str]] = {}
    for data in hits or []:
        hit = Hit(**data)
        content = FIGURE_EXTRA_RE.sub("", hit.content).strip()
        if content and content not in found.setdefault(source_label(hit), []):
            found[source_label(hit)].append(content)
    return {label: "\n\n".join(parts) for label, parts in found.items()}


def _excerpt(text: str) -> str:
    """Passage du manuel ; une ligne de tableau « Colonne: valeur | … » retrouve ses colonnes."""
    out = []
    for line in filter(None, (part.strip() for part in text.split("\n"))):
        cells = [re.split(r"\s*:\s*", cell, maxsplit=1) for cell in line.split(" | ")]
        if len(cells) > 1 and all(len(cell) == 2 for cell in cells):
            pairs = "".join(f"<dt>{escape(k)}</dt><dd>{_line(v)}</dd>" for k, v in cells)
            out.append(f'<dl class="md-row">{pairs}</dl>')
        else:
            out.append(f"<p>{_line(line)}</p>")
    return "".join(out)


def _sources(sources: list[str], hits: list[dict], t: dict) -> str:
    excerpts = _excerpts(hits)
    rows = []
    for source in dict.fromkeys(sources):  # sans doublon, dans l'ordre
        m = SOURCE_RE.match(source)
        doc, page, label = (m["doc"], m["page"], m["label"]) if m else (source, "", "")
        label = t["text"] if label == "texte" else label
        text = excerpts.get(source)
        excerpt = _excerpt(text) if text else t["no_excerpt"]
        if text and t["original"]:
            excerpt = f'<p class="md-muted">{t["original"]}</p>{excerpt}'
        place = f'{t["page"]} {escape(page)}' if page else ""
        rows.append(
            f'<details class="md-src"><summary><span class="md-doc">{escape(doc)}</span>'
            f'<span class="md-page">{place}</span><span class="md-label">{escape(label)}</span></summary>'
            f'<blockquote aria-label="{t["excerpt"]}">{excerpt}</blockquote></details>'
        )
    return f'<section class="md-sec md-sources"><h4>{t["sources"]}</h4>{"".join(rows)}</section>' if rows else ""


def _history(rows: list[dict], t: dict) -> str:
    if not rows:
        return f'<section class="md-sec"><h4>{t["history"]}</h4><p class="md-muted">{t["no_history"]}</p></section>'
    body = "".join(
        f'<tr><td class="md-nowrap">{escape(str(r["date"]))}</td><td><code>{escape(str(r["asset"]))}</code></td>'
        f'<td>{escape(str(r["note"]))}</td><td class="md-nowrap"><code>{escape(str(r["ticket_id"]))}</code></td></tr>'
        for r in rows
    )
    head = "".join(f'<th scope="col">{t[k]}</th>' for k in ("h_date", "h_asset", "h_note", "h_ref"))
    return (f'<section class="md-sec"><h4>{t["history"]}</h4><div class="md-table"><table><thead><tr>{head}</tr>'
            f"</thead><tbody>{body}</tbody></table></div></section>")


def _equipment(equipment: str, lang: str) -> str:
    name = EQUIPMENT.get(equipment, {}).get(lang, "")
    return f'<span class="md-ref">{escape(equipment)}</span> {escape(name)}'


def draft(ticket: dict, hits: list[dict], lang: str) -> str:
    t = T[lang]
    return _wrap("md-a", (
        f'<section class="md-draft"><h4>{t["draft"]}</h4><dl>'
        f'<dt>{t["equipment"]}</dt><dd class="md-eqline">{_equipment(ticket["equipment_id"], lang)}</dd>'
        f'<dt>{t["title"]}</dt><dd>{_line(ticket["title"])}</dd>'
        f'<dt>{t["description"]}</dt><dd>{_body(ticket["description"])}</dd></dl></section>'
        + _sources(ticket["sources"], hits, t)
    ))


def answer(result: dict, lang: str) -> str:
    """Reponse finale du graphe, construite a partir de son etat (et non de son texte)."""
    t = T[lang]
    trace = result.get("trace") or []
    if result.get("equipment") is None:
        if trace and trace[-1] == "final":
            return notice(t["unknown"], "warn")
        # question refusee, moteur arrete, erreur interne : message du graphe, sans son icone
        return notice(result["final_answer"].replace("\u26a0\ufe0f", "").strip(), "warn")

    refused = result.get("doc_refused")
    status = f'<span class="md-status">{t["not_found"]}</span>' if refused else ""
    parts = [f'<header>{_equipment(result["equipment"], lang)}{status}</header>']
    if result.get("ticket_id"):
        by = t["by"].format(user=escape(result.get("user", "")))
        parts.append(f'<p class="md-notice md-ok"><b>{t["created"].format(id=escape(result["ticket_id"]))}</b>, {by}</p>')
    elif result.get("ticket_error"):
        parts.append(f'<p class="md-notice md-err">{escape(t["failed"].format(error=result["ticket_error"]))}</p>')
    elif result.get("ticket_draft"):
        parts.append(f'<p class="md-notice md-info">{t["refused"]}</p>')
    if result.get("duplicate"):
        parts.append(f'<p class="md-notice md-warn">{t["duplicate"]}</p>')
    # apres une decision sur un ticket, la reponse et ses sources sont deja dans le brouillon au-dessus
    decided = result.get("ticket_draft") is not None
    body = "" if decided else _body(result.get("doc_answer") or "")
    if body:
        parts.append(f'<div class="md-body">{body}</div>')
    if not decided:
        parts.append(_sources(result.get("sources") or [], result.get("hits") or [], t))
    if result.get("history") or result.get("intent") == "history":
        parts.append(_history(result.get("history") or [], t))
    steps = "".join(f"<li>{escape(line)}</li>" for line in trace)
    copy = f'<button type="button" class="md-copy">{t["copy"]}</button>' if body else ""
    parts.append(
        f'<footer><details class="md-trace"><summary>{t["trace"]}</summary><ol>{steps}</ol></details>'
        f'{copy}</footer>'
    )
    return _wrap("md-a", "".join(parts))


def tickets(rows: list[tuple[str, dict]]) -> str:
    if not rows:
        return '<p class="md-muted">Aucun ticket ouvert.</p>'
    items = "".join(
        f'<li><span class="md-ref">{escape(t["ticket_id"])}</span> <span class="md-eq">{escape(eq.split("-")[0])}</span>'
        f'<span class="md-ticket">{escape(t["title"])}</span></li>' for eq, t in rows
    )
    return f'<ul class="md-tickets">{items}</ul>'
