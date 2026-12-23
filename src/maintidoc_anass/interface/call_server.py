"""Serveur d'appel vocal MaintiDoc (V.3).

Navigateur (Mini App Telegram) <-> WebSocket <-> transcription -> graphe -> synthese vocale.
Securite : la page envoie l'initData signee par Telegram ; on verifie la signature HMAC avec
le jeton du bot et on n'accepte que le proprietaire (TELEGRAM_OWNER_ID).
Pendant le calcul, l'assistant continue de parler (phrases d'attente adaptees a la question).
Si l'utilisateur parle pendant une reponse (barge-in), l'assistant s'arrete aussitot.
Tourne dans le meme processus que run_all (Qdrant local = un seul processus).

Reglages (.env) :
  MAINTIDOC_CALL_PORT=8765
  MAINTIDOC_CALL_DEV=1   test local sans Telegram (navigateur du PC seulement, jamais via le tunnel)
"""
import maintidoc_anass.core.hf_compat  # noqa: F401
import maintidoc_anass.security.config  # noqa: F401

import asyncio
import functools
import hashlib
import hmac
import itertools
import json
import logging
import os
import re
import secrets
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from langgraph.types import Command

from maintidoc_anass.core.lang import detect_lang
from maintidoc_anass.interface import listen
from maintidoc_anass.interface import voice as tts
from maintidoc_anass.interface import call_logic
from maintidoc_anass.orchestration import graph as graph_module
from maintidoc_anass.orchestration.doc_agent import MODEL as LLM_MODEL
from maintidoc_anass.orchestration.supervisor import SAN, UPS, detect_equipment, detect_intent
from maintidoc_anass.retrieval.hybrid import hybrid_search
from maintidoc_anass.security import audit_log, users

log = logging.getLogger("maintidoc.call")

HOST = "127.0.0.1"  # jamais expose directement : le tunnel (V.5) s'en chargera
PORT = int(os.environ.get("MAINTIDOC_CALL_PORT", "8765"))
DEV = os.environ.get("MAINTIDOC_CALL_DEV") == "1"
OLLAMA_URL = os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434"
INIT_DATA_MAX_AGE = 3600       # s : une initData plus vieille est refusee
TOKEN_TTL = 120                # s : jeton de session a usage unique pour ouvrir l'appel
MAX_UTTERANCE_BYTES = 2_000_000
CHARS_PER_SECOND = 14          # vitesse de parole approximative, pour espacer les phrases d'attente
TMP = Path("data/tmp")
PAGE = Path(__file__).with_name("call_page.html")

GRAPH = graph_module.build_graph()
WORK_LOCK = threading.Lock()   # un calcul lourd a la fois (CPU partage avec le web et le bot)
TOKENS: dict[str, tuple[str, float]] = {}
YES_WORDS = {"oui", "ouais", "yes", "yeah", "yep", "ok", "okay", "valide", "valider",
             "validé", "approve", "approved", "confirm", "confirmed"}
SUBJECT_RE = re.compile(r"\b(AL-?\d{1,2}|B0?\d{1,2}|T[12])\b", re.IGNORECASE)

SPOKEN = {
    "fr": {
        "greeting": "Bonjour, ici MaintiDoc, l'assistant IA d'Anass. Je vous écoute.",
        "ack": "D'accord.",
        "not_understood": "Je n'ai pas compris, pouvez-vous répéter ?",
        "too_long": "Votre message est trop long, faites des phrases plus courtes.",
        "validate": "Je propose de créer un ticket. Dites oui pour valider, ou non pour refuser.",
        "creating": "Très bien, je crée le ticket.",
        "created": "C'est fait : ticket numéro {n} créé.",
        "refused": "D'accord, aucun ticket n'a été créé.",
        "ticket_error": "La création du ticket a échoué.",
        "equipment": {SAN: " de la baie SAN", UPS: " de l'onduleur"},
        "search": "Je cherche {topic} dans le manuel{eq}.",
        "topic_code": "le code {c}", "topic_asset": "le composant {c}", "topic_sensor": "le capteur {c}",
        "topic_none": "votre question",
        "history": "Je consulte l'historique des pannes{eq}.",
        "incident": "Je vérifie aussi l'historique des pannes et les tickets déjà ouverts.",
        "question": "Je compare les passages les plus pertinents et leurs sources.",
        "writing": "Je rédige la réponse, donnez-moi juste quelques secondes.",
        "sorry": "Désolé pour l'attente : l'intelligence artificielle tourne en local sur ce PC. "
                 "C'est presque prêt.",
        "still": "Encore un petit instant.",
    },
    "en": {
        "greeting": "You can also speak to me in English.",
        "ack": "Okay.",
        "not_understood": "I didn't understand, could you repeat?",
        "too_long": "Your message is too long, please use shorter sentences.",
        "validate": "I suggest creating a ticket. Say yes to approve, or no to reject.",
        "creating": "Alright, I'm creating the ticket.",
        "created": "Done: ticket number {n} created.",
        "refused": "Okay, no ticket was created.",
        "ticket_error": "Ticket creation failed.",
        "equipment": {SAN: " for the SAN array", UPS: " for the UPS"},
        "search": "I'm looking up {topic} in the manual{eq}.",
        "topic_code": "code {c}", "topic_asset": "component {c}", "topic_sensor": "sensor {c}",
        "topic_none": "your question",
        "history": "I'm checking the failure history{eq}.",
        "incident": "I'm also checking the failure history and the open tickets.",
        "question": "I'm comparing the most relevant passages and their sources.",
        "writing": "I'm writing the answer, just give me a few seconds.",
        "sorry": "Sorry for the wait: the AI runs locally on this PC. It's almost ready.",
        "still": "Just a moment more.",
    },
}


# ---------- verification de l'initData Telegram ----------
def _check_string(fields: dict) -> str:
    return "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))


def _secret(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def verify_init_data(init_data: str, bot_token: str, max_age: int = INIT_DATA_MAX_AGE) -> int | None:
    """Renvoie l'id Telegram si la signature est valide et recente, sinon None."""
    if not init_data or not bot_token:
        return None
    fields = dict(parse_qsl(init_data, keep_blank_values=True))
    received = fields.pop("hash", "")
    expected = hmac.new(_secret(bot_token), _check_string(fields).encode(), hashlib.sha256).hexdigest()
    if not received or not hmac.compare_digest(expected, received):
        return None
    try:
        if time.time() - int(fields.get("auth_date", "0")) > max_age:
            return None
        return int(json.loads(fields["user"])["id"])
    except (ValueError, KeyError, TypeError):
        return None


# ---------- voix ----------
@functools.lru_cache(maxsize=64)
def _synth_cached(text: str, lang: str | None) -> bytes:
    """Phrases fixes ou d'attente : synthetisees une seule fois."""
    return tts.synthesize(text, lang)


async def say(ws: WebSocket, text: str, lang: str | None = None, show: bool = True) -> None:
    """Phrase courte (mise en cache)."""
    if show:
        await ws.send_json({"type": "speak", "text": text})
    try:
        await ws.send_bytes(await asyncio.to_thread(_synth_cached, text, lang))
    except (WebSocketDisconnect, RuntimeError):
        raise
    except Exception:
        log.exception("Synthese vocale impossible")


async def say_long(ws: WebSocket, text: str, lang: str, stop: asyncio.Event | None = None) -> float:
    """Texte long lu phrase par phrase : la 1re phrase part pendant que la suivante se prepare.
    S'arrete des que `stop` est leve (l'utilisateur a pris la parole). Renvoie le temps avant le 1er son."""
    await ws.send_json({"type": "interruptible", "value": True})
    body = re.split(r"Sources ?:", text)[0]
    sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n+", body) if tts.speakable(s, lang)]
    start, first = time.time(), None
    for sentence in sentences:
        if stop is not None and stop.is_set():
            break
        try:
            audio = await asyncio.to_thread(tts.synthesize, sentence, lang)
        except Exception:
            log.exception("Synthese vocale impossible")
            continue
        if stop is not None and stop.is_set():
            break
        await ws.send_bytes(audio)
        first = first if first is not None else time.time() - start
    return first or 0.0


def progress_phrases(question: str, lang: str, equipment: str | None = None) -> list[str]:
    """Phrases d'attente qui decrivent ce que fait l'assistant, adaptees a la question.
    `equipment` : equipement repris de la conversation quand la question n'en nomme pas."""
    t = SPOKEN[lang]
    found = detect_equipment(question)
    equipment_id = found or equipment
    if equipment_id is None:  # le graphe va juste poser une question
        return []
    eq = t["equipment"].get(equipment_id, "")
    match = SUBJECT_RE.search(question)
    if match:
        code = match.group(1).upper()
        kind = "topic_code" if code.startswith("AL") else "topic_sensor" if code.startswith("T") else "topic_asset"
        topic = t[kind].format(c=code)
    else:
        topic = t["topic_none"]
    intent = detect_intent(question)
    first = t["history"].format(eq=eq) if intent == "history" else t["search"].format(topic=topic, eq=eq)
    second = t["incident"] if intent == "incident" else t["question"]
    phrases = [first, second, t["writing"], t["sorry"]]
    if found is None:  # equipement repris de la conversation : on le dit
        phrases.insert(0, call_logic.STAY[lang].format(n=call_logic.EQ_NAME[lang][equipment_id]))
    return phrases

async def keep_talking(ws: WebSocket, phrases: list[str], lang: str, done: asyncio.Event) -> None:
    """Parle tant que le calcul n'est pas fini ; s'arrete entre deux phrases, jamais au milieu."""
    still = SPOKEN[lang]["still"]
    for i, phrase in enumerate(itertools.chain(phrases, itertools.repeat(still))):
        if done.is_set():
            return
        await say(ws, phrase, lang)
        pause = len(phrase) / CHARS_PER_SECOND + (1.5 if i < len(phrases) else 5.0)
        try:
            await asyncio.wait_for(done.wait(), timeout=pause)
            return
        except asyncio.TimeoutError:
            pass


# ---------- calcul ----------
def _transcribe_bytes(data: bytes) -> tuple[str, str]:
    TMP.mkdir(parents=True, exist_ok=True)
    path = TMP / f"call_{uuid.uuid4().hex}.webm"
    path.write_bytes(data)
    try:
        with WORK_LOCK:
            return listen.transcribe_full(path, beam_size=1)
    finally:
        path.unlink(missing_ok=True)  # l'audio n'est jamais conserve


def _invoke(payload, config) -> dict:
    with WORK_LOCK:
        return graph_module.safe_invoke(GRAPH, payload, config)


def warm_up(groups: list[str]) -> None:
    """Charge les modeles pendant le message d'accueil (sinon le 1er tour est tres lent)."""
    with WORK_LOCK:
        start = time.time()
        try:
            listen.warm_up()
        except Exception:
            log.exception("Prechauffage Whisper impossible")
        try:
            import httpx

            httpx.post(f"{OLLAMA_URL}/api/generate",
                       json={"model": LLM_MODEL, "prompt": "", "keep_alive": "30m"}, timeout=120)
        except Exception:
            log.warning("Prechauffage du LLM impossible (Ollama lance ?)")
        try:
            hybrid_search(graph_module._get_client(), "AL-01", groups=groups,
                          image_path=None, equipment=None, k=1)
        except Exception:
            log.exception("Prechauffage de la recherche impossible")
        log.info("prechauffage : %.1f s", time.time() - start)


async def send_state(ws: WebSocket, value: str) -> None:
    await ws.send_json({"type": "state", "value": value})

def _flatten(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if key != "equipment":  # "le SAN" seul est une vraie reponse possible
                yield from _flatten(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _flatten(item)


def _recent_phrases(session: dict) -> list[str]:
    """Tout ce que MaintiDoc peut dire : un echo de ces phrases n'est pas l'utilisateur."""
    phrases = list(_flatten(SPOKEN))
    for table in (call_logic.CLARIFY_SPOKEN, call_logic.ASK_QUESTION,
                  call_logic.NOTHING_TO_REPEAT, call_logic.STAY):
        phrases += list(table.values())
    phrases = [re.sub(r"\{[^}]*\}", "", p) for p in phrases]
    phrases += re.split(r"(?<=[.!?;])\s+", session.get("last") or "")
    return [p for p in phrases if p.strip()]

async def handle_utterance(ws: WebSocket, session: dict, user: users.User, data: bytes) -> None:
    barge: asyncio.Event = session["barge"]
    barge.clear()  # nouvelle phrase : on repart d'un etat propre
    pending = session["pending"]
    await send_state(ws, "thinking")

    t0 = time.time()
    try:
        text, stt_lang = await asyncio.to_thread(_transcribe_bytes, data)
    except Exception:
        log.exception("Transcription impossible")
        text, stt_lang = "", session["lang"]
    t_stt = time.time() - t0
    if not text:  # bruit ou echo : on se tait et on continue d'ecouter
        await ws.send_json({"type": "timing", "text": f"rien entendu ({t_stt:.1f} s)"})
        return
    if call_logic.is_echo(text, _recent_phrases(session)):  # il s'entend lui-meme
        await ws.send_json({"type": "timing", "text": f"écho ignoré : « {text} »"})
        return
    await ws.send_json({"type": "transcript", "text": text})

    kept_equipment = None  # equipement repris de la conversation
    if pending is None:
        guess = detect_lang(text, default=stt_lang)
        # "Repete" : on rejoue la derniere reponse, sans rien relancer
        if call_logic.is_repeat(text):
            last = session.get("last")
            if last:
                await say_long(ws, last, session["lang"], barge)
            else:
                await say(ws, call_logic.NOTHING_TO_REPEAT[guess], guess)
            return
        # "D'accord", "Merci"... : pas une question, pas de recherche
        if not call_logic.looks_like_question(text):  # "D'accord", "Okay" : on se tait
            await ws.send_json({"type": "timing", "text": "ignoré (ce n'est pas une question)"})
            return
        text = call_logic.fix_equipment_words(text)  # "SAM" -> "SAN"
        if detect_equipment(text) is None:
            kept_equipment = session.get("equipment")  # None si rien de dit avant : on demandera
        session.update(thread=uuid.uuid4().hex, lang=guess, question=text)

    lang = session["lang"]
    t = SPOKEN[lang]
    await ws.send_json({"type": "timing", "text": f"langue audio={stt_lang} · langue de la réponse={lang}"})
    await say(ws, t["ack"], lang, show=False)  # "D'accord." ou "Okay."
    audit_log.event("question_appel", user=user.username, count=len(text))

    if pending == "validation":  # "Oui, vas-y" -> oui ; tout le reste -> non
        words = re.findall(r"[a-zà-ÿ]+", text.lower())
        approved = bool(words) and words[0] in YES_WORDS
        payload = Command(resume="oui" if approved else "non")
        phrases = [t["creating"]] if approved else []
    elif pending == "clarification":
        equipment = call_logic.equipment_from_speech(text)  # tolere "son" pour "SAN"
        payload = Command(resume=equipment or text)
        phrases = progress_phrases(session["question"] + " " + (equipment or text), lang)
    else:
        payload = {"question": text, "groups": user.groups, "image_path": None,
                   "user": user.username, "equipment": kept_equipment}
        phrases = progress_phrases(text, lang, kept_equipment)

    done = asyncio.Event()
    talker = asyncio.create_task(keep_talking(ws, phrases, lang, done)) if phrases else None
    t1 = time.time()
    try:
        result = await asyncio.to_thread(_invoke, payload, {"configurable": {"thread_id": session["thread"]}})
    finally:
        done.set()
        if talker:
            await talker  # termine la phrase d'attente en cours, puis rend la parole
    t_graph = time.time() - t1
    if result.get("equipment"):
        session["equipment"] = result["equipment"]  # retenu pour les questions suivantes

    if "__interrupt__" in result:
        info = result["__interrupt__"][0].value
        session["pending"] = info["type"]
        if info["type"] == "clarification":
            spoken = call_logic.CLARIFY_SPOKEN[lang]  # version courte a l'oral
            await ws.send_json({"type": "answer", "text": info["question"]})
            session["last"] = spoken
            t_voice = await say_long(ws, spoken, lang, barge)
        else:
            description = info["ticket"]["description"]
            await ws.send_json({"type": "answer", "text": description})
            session["last"] = description
            t_voice = await say_long(ws, description, lang, barge)
            if not barge.is_set():
                await say(ws, t["validate"], lang)
    else:
        session["pending"] = None
        await ws.send_json({"type": "answer", "text": result["final_answer"]})
        if pending == "validation":
            if result.get("ticket_id"):
                number = re.sub(r"\D", "", result["ticket_id"]).lstrip("0") or "0"
                spoken = t["created"].format(n=number)
            elif result.get("ticket_error"):
                spoken = t["ticket_error"]
            else:
                spoken = t["refused"]
        else:
            spoken = result["final_answer"]
        session["last"] = spoken
        t_voice = await say_long(ws, spoken, lang, barge)
    await ws.send_json({"type": "timing",
                        "text": f"transcription {t_stt:.1f} s · réflexion {t_graph:.1f} s · voix {t_voice:.1f} s"})
# ---------- application web ----------
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/")
async def root():
    return RedirectResponse("/call")


@app.get("/call")
async def call_page():
    return HTMLResponse(PAGE.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


@app.post("/api/auth")
async def auth(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    init_data = str(body.get("init_data", ""))[:4096]
    ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")
    tg_id = verify_init_data(init_data, os.environ.get("TELEGRAM_BOT_TOKEN", ""))
    owner = int(os.environ.get("TELEGRAM_OWNER_ID", "0"))
    # mode test : sans Telegram, seulement depuis le PC et jamais a travers le tunnel Cloudflare
    local_dev = (DEV and not init_data and request.client is not None
                 and request.client.host == "127.0.0.1" and "cf-connecting-ip" not in request.headers)
    if not local_dev and (tg_id is None or tg_id != owner):
        audit_log.event("appel_refuse", user=f"tg{tg_id}" if tg_id else "?", reason="init_data", ip=ip)
        return JSONResponse({"error": "forbidden"}, status_code=403)
    username = os.environ.get("TELEGRAM_OWNER_USER", "anass")
    if users.get_user(username) is None:
        return JSONResponse({"error": "forbidden"}, status_code=403)
    now = time.time()
    for key in [k for k, (_, exp) in TOKENS.items() if exp < now]:
        TOKENS.pop(key, None)
    token = secrets.token_urlsafe(32)
    TOKENS[token] = (username, now + TOKEN_TTL)
    return {"token": token}


@app.websocket("/ws")
async def call(ws: WebSocket):
    entry = TOKENS.pop(ws.query_params.get("token", ""), None)  # usage unique
    user = users.get_user(entry[0]) if entry and entry[1] >= time.time() else None
    if user is None:
        await ws.close(code=4403)
        return
    await ws.accept()
    audit_log.event("appel_debut", user=user.username)
    barge = asyncio.Event()  # leve quand l'utilisateur coupe la parole a l'assistant
    session = {"thread": None, "pending": None, "lang": "fr", "question": "", "barge": barge}
    inbox: asyncio.Queue = asyncio.Queue()

    async def reader() -> None:
        """Lit le navigateur en continu, meme pendant que l'assistant parle."""
        try:
            while True:
                message = await ws.receive()
                if message["type"] == "websocket.disconnect":
                    break
                if message.get("bytes"):
                    inbox.put_nowait(message["bytes"])
                elif message.get("text"):
                    try:
                        if json.loads(message["text"]).get("type") == "barge":
                            barge.set()
                    except ValueError:
                        pass
        except Exception:
            pass
        finally:
            inbox.put_nowait(None)

    reader_task = asyncio.create_task(reader())
    asyncio.create_task(asyncio.to_thread(warm_up, user.groups))  # pendant l'accueil
    try:
        await ws.send_json({"type": "interruptible", "value": True})
        await say(ws, SPOKEN["fr"]["greeting"], "fr")
        if not barge.is_set():
            await say(ws, SPOKEN["en"]["greeting"], "en")
        await send_state(ws, "listening")
        while True:
            data = await inbox.get()
            if data is None:
                break
            if len(data) > MAX_UTTERANCE_BYTES:
                await say(ws, SPOKEN[session["lang"]]["too_long"], session["lang"])
            else:
                await handle_utterance(ws, session, user, data)
            await send_state(ws, "listening")
    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("Appel interrompu")
    finally:
        reader_task.cancel()
        audit_log.event("appel_fin", user=user.username)


def start_in_thread() -> None:
    """Lance le serveur d'appel en arriere-plan (appele par run_all)."""
    import uvicorn

    class _Server(uvicorn.Server):
        def install_signal_handlers(self) -> None:  # interdit hors du thread principal
            pass

    config = uvicorn.Config(app, host=HOST, port=PORT, log_level="warning", access_log=False)
    threading.Thread(target=_Server(config).run, daemon=True, name="call-server").start()
    print(f"Serveur d'appel : http://{HOST}:{PORT}/call" + ("  (mode test local actif)" if DEV else ""))


# ---------- auto-test de la verification Telegram ----------
def _sign(fields: dict, bot_token: str) -> str:
    digest = hmac.new(_secret(bot_token), _check_string(fields).encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": digest})


def selftest() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    owner = int(os.environ.get("TELEGRAM_OWNER_ID", "0"))
    now = int(time.time())
    user = json.dumps({"id": owner, "first_name": "Anass"})
    good = _sign({"auth_date": str(now), "query_id": "AA", "user": user}, token)
    checks = [
        ("signature valide -> proprietaire", verify_init_data(good, token) == owner),
        ("compte modifie apres signature", verify_init_data(good.replace(str(owner), str(owner + 1)), token) is None),
        ("initData trop vieille", verify_init_data(
            _sign({"auth_date": str(now - 2 * INIT_DATA_MAX_AGE), "user": user}, token), token) is None),
        ("signee par un autre bot", verify_init_data(
            _sign({"auth_date": str(now), "user": user}, "123:faux"), token) is None),
        ("initData vide", verify_init_data("", token) is None),
    ]
    for name, ok in checks:
        print(("PASS" if ok else "FAIL"), "|", name)
    print(f"\n{sum(ok for _, ok in checks)}/{len(checks)} verifications reussies")


if __name__ == "__main__":
    import sys

    if "--selftest" in sys.argv:
        selftest()
    else:
        import uvicorn

        print(f"Serveur d'appel seul : http://{HOST}:{PORT}/call")
        uvicorn.run(app, host=HOST, port=PORT, log_level="warning", access_log=False)