import maintidoc_anass.core.hf_compat  # noqa: F401
import maintidoc_anass.security.config  # noqa: F401

import asyncio
import atexit
import logging
import os
import uuid
from pathlib import Path

from langgraph.types import Command
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

from maintidoc_anass.core.lang import detect_lang
from maintidoc_anass.interface import listen
from maintidoc_anass.interface import voice as tts
from maintidoc_anass.interface.i18n import UI, WELCOME, classify
from maintidoc_anass.orchestration import graph as graph_module
from maintidoc_anass.security import audit_log, users

# httpx ecrit les URL des requetes, qui contiennent le jeton du bot : on coupe ces logs
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("maintidoc.telegram")

GRAPH = graph_module.build_graph()
LOCK = asyncio.Lock()  # un seul calcul a la fois (Qdrant local, un seul LLM, CPU partage)
SESSIONS: dict[int, dict] = {}
TMP = Path("data/tmp")
MAX_VOICE_SECONDS = 60
OWNER_ID = 0
OWNER_USER = "anass"

EQUIPMENT_ANSWERS = {"SAN-LAB-2000", "UPS-LAB-3000"}
VALIDATION_ANSWERS = {"oui", "non"}


def decorate(text: str) -> str:
    """Texte brut du graphe -> texte Telegram avec quelques icones (sans markdown)."""
    out = []
    for line in text.split("\n"):
        kind, rest = classify(line)
        if kind == "sources":
            line = "📎 " + line
        elif kind == "history":
            label = "Antécédent" if line.startswith("Antecedent") else "History"
            line = f"🕘 {label} " + rest
        elif kind == "ticket":
            line = "🎫 " + line
        elif kind == "duplicate":
            line = "⚠️ " + line
        out.append(line)
    return "\n\n".join(out)


def keyboard(pending: str | None, lang: str = "fr"):
    t = UI[lang]
    if pending == "clarification":
        return InlineKeyboardMarkup([[
            InlineKeyboardButton(t["tg_san"], callback_data="clar:SAN-LAB-2000"),
            InlineKeyboardButton(t["tg_ups"], callback_data="clar:UPS-LAB-3000"),
        ]])
    if pending == "validation":
        return InlineKeyboardMarkup([[
            InlineKeyboardButton(t["btn_yes"], callback_data="val:oui"),
            InlineKeyboardButton(t["btn_no"], callback_data="val:non"),
        ]])
    return None


def session_for(chat_id: int) -> dict:
    return SESSIONS.setdefault(chat_id, {"thread": None, "pending": None, "lang": "fr"})


def authorized_user(telegram_id: int) -> users.User | None:
    """Seul le proprietaire declare dans .env est accepte ; ses droits viennent de la base."""
    if telegram_id != OWNER_ID:
        return None
    return users.get_user(OWNER_USER)


async def deny(update: Update) -> None:
    audit_log.event("telegram_refuse", user=f"tg{update.effective_user.id}")
    if update.effective_message:
        await update.effective_message.reply_text(UI["fr"]["denied"])


async def send_voice(message, text: str) -> None:
    """Reponse parlee. Un echec de la voix ne doit jamais empecher la reponse ecrite."""
    try:
        await message.chat.send_action(ChatAction.RECORD_VOICE)
        audio = await asyncio.to_thread(tts.synthesize, text)
        ogg = await asyncio.to_thread(tts.to_ogg_opus, audio)
        await message.reply_voice(voice=ogg)
    except Exception:
        log.exception("Synthese vocale impossible")


async def advance(message, session: dict, payload, voice: bool = False) -> None:
    await message.chat.send_action(ChatAction.TYPING)
    config = {"configurable": {"thread_id": session["thread"]}}
    async with LOCK:
        result = await asyncio.to_thread(graph_module.safe_invoke, GRAPH, payload, config)
    lang = session.get("lang", "fr")
    t = UI[lang]
    spoken = None
    if "__interrupt__" in result:
        info = result["__interrupt__"][0].value
        session["pending"] = info["type"]
        if info["type"] == "clarification":
            text = "🤔 " + info["question"]
            spoken = info["question"]
        else:
            d = info["ticket"]
            text = (
                f"🎫 {t['draft_title']} · {d['equipment_id']}\n\n"
                f"{t['title']} : {d['title']}\n\n{t['description']} : {d['description']}\n\n"
                f"{t['sources']} : {' ; '.join(d['sources']) or '-'}\n\n"
                f"{t['validate_q']}"
            )
    else:
        session["pending"] = None
        text = decorate(result["final_answer"])
        spoken = result["final_answer"]
    await message.reply_text(text[:4000], reply_markup=keyboard(session["pending"], lang))
    if voice and spoken:
        await send_voice(message, spoken)


async def handle_question(message, user: users.User, text: str, voice: bool) -> None:
    session = session_for(message.chat.id)
    audit_log.event("question_vocale" if voice else "question", user=user.username, count=len(text))
    if session["pending"]:  # reponse a une clarification / validation : la langue ne change pas
        answer = text.strip(" .!?…").lower() if voice else text
        return await advance(message, session, Command(resume=answer), voice)
    session.update(thread=uuid.uuid4().hex, pending=None, lang=detect_lang(text))
    payload = {"question": text, "groups": user.groups, "image_path": None, "user": user.username}
    await advance(message, session, payload, voice)


async def on_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if authorized_user(update.effective_user.id) is None:
        return await deny(update)
    await update.message.reply_text(WELCOME)


async def on_new(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if authorized_user(update.effective_user.id) is None:
        return await deny(update)
    SESSIONS[update.effective_chat.id] = {"thread": None, "pending": None, "lang": "fr"}
    await update.message.reply_text(UI["fr"]["new_conv"])


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = authorized_user(update.effective_user.id)
    if user is None:
        return await deny(update)
    text = (update.message.text or "").strip()
    if text:
        await handle_question(update.message, user, text, voice=False)


async def on_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = authorized_user(update.effective_user.id)
    if user is None:
        return await deny(update)
    lang = session_for(update.message.chat.id).get("lang", "fr")
    audio = update.message.voice or update.message.audio
    if audio.duration and audio.duration > MAX_VOICE_SECONDS:
        return await update.message.reply_text(UI[lang]["too_long"].format(n=MAX_VOICE_SECONDS))
    TMP.mkdir(parents=True, exist_ok=True)
    path = TMP / f"{uuid.uuid4().hex}.ogg"
    try:
        tg_file = await audio.get_file()
        await tg_file.download_to_drive(path)
        await update.message.chat.send_action(ChatAction.TYPING)
        async with LOCK:
            text = await asyncio.to_thread(listen.transcribe, path)
    finally:
        path.unlink(missing_ok=True)  # l'audio n'est jamais conserve
    if not text:
        return await update.message.reply_text(UI[lang]["no_speech"])
    await update.message.reply_text(f"🎙️ « {text} »")
    await handle_question(update.message, user, text, voice=True)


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
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, on_voice))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
    atexit.register(graph_module.close_resources)
    print("Bot démarré. Ctrl+C pour arrêter.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()