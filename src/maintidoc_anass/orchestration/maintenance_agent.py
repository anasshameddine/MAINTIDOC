import re

from maintidoc_anass.mcp_server import backend

ASSET_RE = re.compile(r"\bB0?\d{1,2}\b", re.IGNORECASE)


def asset_from_question(question: str) -> str | None:
    match = ASSET_RE.search(question)
    return match.group(0).upper() if match else None


def run(question: str, equipment: str, intent: str, doc_answer: str,
        doc_refused: bool, sources: list[str]) -> dict:
    asset = asset_from_question(question)
    history = backend.get_equipment_history(equipment, asset)
    if intent == "history" and not asset:
        history = backend.get_equipment_history(equipment)  # tout l'equipement
    open_tickets = backend.get_open_tickets(equipment)

    duplicate = bool(asset) and any(
        asset.lower() in (t["title"] + " " + t["description"]).lower() for t in open_tickets
    )
    draft = None
    if intent == "incident" and not duplicate:
        draft = {
            "equipment_id": equipment,
            "title": question[:80],
            "description": (
                "Aucune procedure trouvee dans la documentation." if doc_refused else doc_answer
            ),
            "sources": sources,
        }
    return {"history": history, "open_tickets": open_tickets, "duplicate": duplicate, "draft": draft}
