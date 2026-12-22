"""Textes de l'interface (web et Telegram) en francais et en anglais."""

UI = {
    "fr": {
        "btn_san": "🗄️ SAN-LAB-2000 · baie de stockage",
        "btn_ups": "🔋 UPS-LAB-3000 · onduleur",
        "btn_yes": "✅ Valider le ticket",
        "btn_no": "✖ Refuser",
        "tg_san": "🗄️ SAN-LAB-2000",
        "tg_ups": "🔋 UPS-LAB-3000",
        "draft_title": "Brouillon de ticket",
        "title": "Titre",
        "description": "Description",
        "sources": "Sources",
        "validate_q": "Valider la création de ce ticket ?",
        "history": "Antécédent",
        "ticket": "Ticket",
        "denied": "⛔ Accès refusé. / Access denied.",
        "new_conv": "🧹 Nouvelle conversation. / New conversation.",
        "too_long": "⏱️ Message vocal trop long ({n} s maximum).",
        "no_speech": "🎙️ Je n'ai rien compris, pouvez-vous répéter ?",
    },
    "en": {
        "btn_san": "🗄️ SAN-LAB-2000 · storage array",
        "btn_ups": "🔋 UPS-LAB-3000 · UPS",
        "btn_yes": "✅ Approve ticket",
        "btn_no": "✖ Reject",
        "tg_san": "🗄️ SAN-LAB-2000",
        "tg_ups": "🔋 UPS-LAB-3000",
        "draft_title": "Ticket draft",
        "title": "Title",
        "description": "Description",
        "sources": "Sources",
        "validate_q": "Approve the creation of this ticket?",
        "history": "History",
        "ticket": "Ticket",
        "denied": "⛔ Access denied. / Accès refusé.",
        "new_conv": "🧹 New conversation. / Nouvelle conversation.",
        "too_long": "⏱️ Voice message too long ({n} s maximum).",
        "no_speech": "🎙️ I couldn't understand, could you repeat?",
    },
}

WELCOME = (
    "👋 Bonjour, je suis MaintiDoc.\n"
    "Posez une question de maintenance (SAN-LAB-2000 ou UPS-LAB-3000), par écrit ou en message "
    "vocal 🎙️, en français ou en anglais. Je réponds uniquement à partir des manuels, avec les "
    "sources. Aucun ticket n'est créé sans votre validation.\n\n"
    "👋 Hello, I'm MaintiDoc.\n"
    "Ask a maintenance question (SAN-LAB-2000 or UPS-LAB-3000), typed or as a voice message 🎙️, "
    "in French or English. I only answer from the manuals, with sources. "
    "No ticket is created without your approval.\n\n"
    "/new : nouvelle conversation / new conversation"
)


def classify(line: str) -> tuple[str | None, str]:
    """Reconnait les lignes speciales de la reponse du graphe, dans les deux langues."""
    if line.startswith(("Sources :", "Sources:")):
        return "sources", line.split(":", 1)[1].strip()
    if line.startswith("Antecedent "):
        return "history", line.removeprefix("Antecedent ")
    if line.startswith("History "):
        return "history", line.removeprefix("History ")
    if line.startswith(("Ticket :", "Ticket:")):
        return "ticket", line.split(":", 1)[1].strip()
    if line.startswith(("Un ticket ouvert", "An open ticket")):
        return "duplicate", line
    return None, line