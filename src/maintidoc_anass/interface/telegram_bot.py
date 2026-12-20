import maintidoc_anass.core.hf_compat  # noqa: F401
import maintidoc_anass.security.config  # noqa: F401

import asyncio
import atexit
import logging
import os
import uuid

from langgraph.types import Command
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

from maintidoc_anass.orchestration import graph as graph_module
from maintidoc_anass.security import audit_log, users

# httpx ecrit les URL des requetes, qui contiennent le jeton du bot : on coupe ces logs
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("maintidoc.telegram")

GRAPH = graph_module.build_graph()
LOCK = asyncio.Lock()  # un seul appel a la fois (Qdrant local, un seul LLM)
SESSIONS: dict[int, dict] = {}
OWNER_ID = 0
OWNER_USER = "anass"

EQUIPMENT_ANSWERS = {"SAN-LAB-2000", "UPS-LAB-3000"}
VALIDATION_ANSWERS = {"oui", "non"}
WELCOME = (
    "👋 Bonjour, je suis MaintiDoc.\n\n"
    "Posez une question de maintenance (SAN-LAB-2000 ou UPS-LAB-3000). "
    "Je réponds uniquement à partir des manuels, avec les sources.\n"
    "Aucun ticket n'est créé sans votre validation.\n\n"
    "/new : nouvelle conversation"
)


def decorate(text: str) -> str:
    """Texte brut du graphe -> texte Telegram avec quelques icones (sans markdown)."""
    out = []
    for line in text.split("\n"):
        if line.startswith("Sources :"):
            line = "📎 " + line
        elif line.startswith("Antecedent "):
            line = "🕘 Antécédent " + line.removeprefix("Antecedent ")
        elif line.startswith("Ticket :"):
            line = "🎫 " + line
        elif line.startswith("Un ticket ouvert"):
            line = "⚠️ " + line
        out.append(line)
    return "\n\n".join(out)


def keyboard(pending: str | None):
    if pending == "clarification":
        return InlineKeyboardMarkup([[
            InlineKeyboardButton("🗄️ SAN-LAB-2000", callback_data="clar:SAN-LAB-2000"),
            InlineKeyboardButton("🔋 UPS-LAB-3000", callback_data="clar:UPS-LAB-3000"),
        ]])
    if pending == "validation":
        return InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Valider le ticket", callback_data="val:oui"),
            InlineKeyboardButton("✖ Refuser", callback_data="val:non"),
        ]])
    return None


def session_for(chat_id: int) -> dict:
    return SESSIONS.setdefault(chat_id, {"thread": None, "pending": None})


def authorized_user(telegram_id: int) -> users.User | None:
    """Seul le proprietaire declare dans .env est accepte ; ses droits viennent de la base."""
    if telegram_id != OWNER_ID:
        return None
    return users.get_user(OWNER_USER)


async def deny(update: Update) -> None:
    audit_log.event("telegram_refuse", user=f"tg{update.effective_user.id}")
    if update.effective_message:
        await update.effective_message.reply_text("⛔ Accès refusé.")


async def advance(message, session: dict, payload) -> None:
    await message.chat.send_action(ChatAction.TYPING)
    config = {"configurable": {"thread_id": session["thread"]}}
    async with LOCK:
        result = await asyncio.to_thread(graph_module.safe_invoke, GRAPH, payload, config)
    if "__interrupt__" in result:
        info = result["__interrupt__"][0].value
        session["pending"] = info["type"]
        if info["type"] == "clarification":
            text = "🤔 " + info["question"]
        else:
            t = info["ticket"]
            text = (
                f"🎫 Brouillon de ticket · {t['equipment_id']}\n\n"
                f"Titre : {t['title']}\n\nDescription : {t['description']}\n\n"
                f"Sources : {' ; '.join(t['sources']) or '-'}\n\n"
                "Valider la création de ce ticket ?"
            )
    else:
        session["pending"] = None
        text = decorate(result["final_answer"])
    await message.reply_text(text[:4000], reply_markup=keyboard(session["pending"]))


async def on_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if authorized_user(update.effective_user.id) is None:
        return await deny(update)
    await update.message.reply_text(WELCOME)


async def on_new(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if authorized_user(update.effective_user.id) is None:
        return await deny(update)
    SESSIONS[update.effective_chat.id] = {"thread": None, "pending": None}
    await update.message.reply_text("🧹 Nouvelle conversation.")


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = authorized_user(update.effective_user.id)
    if user is None:
        return await deny(update)
    text = (update.message.text or "").strip()
    if not text:
        return
    session = session_for(update.effective_chat.id)
    audit_log.event("question", user=user.username, count=len(text))
    if session["pending"]:  # reponse tapee a la main a une clarification / validation
        return await advance(update.message, session, Command(resume=text))
    session.update(thread=uuid.uuid4().hex, pending=None)
    payload = {"question": text, "groups": user.groups, "image_path": None, "user": user.username}
    await advance(update.message, session, payload)


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if authorized_user(query.from_user.id) is None:
        return
    session = session_for(query.message.chat.id)
    kind, _, answer = (query.data or "").partition(":")
    expected = {"clar": "clarification", "val": "validation"}.get(kind)
    allowed = EQUIPMENT_ANSWERS if kind == "clar" else VALIDATION_ANSWERS
    await query.edit_message_reply_markup(reply_markup=None)  # anti double-clic
    # les donnees d'un bouton viennent du client : on les valide comme n'importe quelle entree
    if session["pending"] != expected or answer not in allowed:
        return
    await query.message.reply_text(f"➡️ {answer}")
    await advance(query.message, session, Command(resume=answer))


async def on_error(update, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Erreur du bot : %s", context.error)  # jamais de trace envoyee a l'utilisateur


def main() -> None:
    global OWNER_ID, OWNER_USER
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    owner = os.environ.get("TELEGRAM_OWNER_ID")
    if not token or not owner:
        raise SystemExit("TELEGRAM_BOT_TOKEN et TELEGRAM_OWNER_ID sont requis dans .env")
    OWNER_ID = int(owner)
    OWNER_USER = os.environ.get("TELEGRAM_OWNER_USER", "anass")
    if users.get_user(OWNER_USER) is None:
        raise SystemExit(f"Utilisateur '{OWNER_USER}' introuvable : créez-le avec security.users create")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", on_start))
    app.add_handler(CommandHandler("new", on_new))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
    atexit.register(graph_module.close_resources)
    print("Bot démarré. Ctrl+C pour arrêter.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()