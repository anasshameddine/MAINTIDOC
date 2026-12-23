"""Interface web MaintiDoc : disposition et actions.

shell.py  : page de connexion et fichiers statiques
render.py : rendu des messages
static/   : systeme de design (tokens.css), styles et script de l'application
"""
import maintidoc_anass.core.hf_compat  # noqa: F401
import maintidoc_anass.security.config  # noqa: F401

import atexit
import html
import inspect
import uuid
from pathlib import Path

import gradio as gr
from langgraph.types import Command
from PIL import Image, ImageOps

from maintidoc_anass.core.lang import detect_lang
from maintidoc_anass.interface import render, shell
from maintidoc_anass.orchestration import graph as graph_module
from maintidoc_anass.security import audit_log, users

GRAPH = graph_module.build_graph()
atexit.register(graph_module.close_resources)

EXAMPLES = [
    "Que signifie le code AL-01 ?",
    "Le disque B03 est en défaut, que faire ?",
    "Quels sont les antécédents de la baie SAN ?",
    "What does alarm AL-01 mean on the UPS?",
    "Sensor T1 failed, what should I do?",
]
EMPTY = """
<div class="md-intro">
  <h1>Quel est le problème&nbsp;?</h1>
  <p>Donnez le code d'alarme, le composant ou le symptôme, en français ou en anglais.
     Vous pouvez joindre une photo du panneau.</p>
</div>
"""
TOPBAR = """
<div class="md-topbar">
  <img src="/md-assets/logo_full.png" alt="MaintiDoc">
  <button type="button" class="md-menu" aria-expanded="false" aria-controls="md-side">Menu</button>
</div>
"""
BRAND = '<div class="md-brand"><img src="/md-assets/logo_full.png" alt="MaintiDoc"></div>'
MANUALS = """
<h2 class="md-h">Manuels</h2>
<ul class="md-manuals">
  <li><b>SAN-LAB-2000</b><span>Baie de stockage</span><small>SAN-MAN-001, rév. 1.1</small></li>
  <li><b>UPS-LAB-3000</b><span>Onduleur</span><small>UPS-MAN-001, rév. 1.0</small></li>
</ul>
"""
ROLES = {
    "technicien": ("Technicien", "Accès aux documents standards"),
    "responsable": ("Responsable", "Accès aux documents standards et restreints"),
}

# Les styles sont dans static/ ; le theme Gradio ne fait que poser la police et les couleurs de base.
CSS = ""
_BASE = {
    "body_background_fill": "#ffffff", "body_text_color": "#0a1524", "body_text_color_subdued": "#5f6b78",
    "background_fill_primary": "#ffffff", "background_fill_secondary": "#f4f6f7",
    "block_background_fill": "#ffffff", "block_border_color": "#dbe0e5", "border_color_primary": "#dbe0e5",
    "input_background_fill": "#ffffff", "input_border_color": "#8d98a4", "input_border_color_focus": "#04704c",
    "button_primary_background_fill": "#0a1524", "button_primary_background_fill_hover": "#1b2a3d",
    "button_primary_text_color": "#ffffff",
    "button_secondary_background_fill": "#ffffff", "button_secondary_background_fill_hover": "#f4f6f7",
    "button_secondary_text_color": "#0a1524",
}
THEME = gr.themes.Base(
    primary_hue="emerald", neutral_hue="slate", radius_size="sm",
    font=["Plex Sans", "Segoe UI", "system-ui", "sans-serif"],
    font_mono=["Plex Mono", "Consolas", "monospace"],
).set(**_BASE, **{f"{k}_dark": v for k, v in _BASE.items()})  # un seul theme, clair
THEME_IN_LAUNCH = "theme" in inspect.signature(gr.Blocks.launch).parameters


# ---------- authentification ----------
def check_login(username: str, password: str) -> bool:
    """Appelee par Gradio quand le formulaire de connexion est envoye."""
    return users.authenticate(username, password) is not None


def current_user(request: gr.Request) -> users.User:
    """Utilisateur connecte, relu en base : le role ne vient jamais du navigateur."""
    name = getattr(request, "username", None)
    user = users.get_user(name) if name else None
    if user is None:
        raise gr.Error("Session expirée. Rechargez la page pour vous reconnecter.")
    return user


def user_card(request: gr.Request) -> str:
    user = current_user(request)
    label, access = ROLES[user.role]
    monitoring = ('<a href="/md-monitoring" target="_blank">Surveillance</a>'
                  if user.role == "responsable" else "")
    return (
        f'<div class="md-user"><b>{html.escape(user.username)}</b><span>{label}</span>'
        f'<small>{access}</small>{monitoring}<a href="/logout">Se déconnecter</a></div>'
    )


# ---------- etat et affichage ----------
def _new_session() -> dict:
    return {"thread": None, "pending": None, "lang": "fr"}


def _bot(content: str) -> dict:
    return {"role": "assistant", "content": content}


def _user(content) -> dict:
    return {"role": "user", "content": content}


def _view(session: dict, history: list, waiting: str | None = None, composer=None):
    """Valeurs de toutes les sorties. `waiting` : texte affiche pendant le calcul."""
    pending = None if waiting else session["pending"]
    t = render.T[session.get("lang", "fr")]
    shown = history + [_bot(render.waiting(waiting))] if waiting else history
    return (
        gr.update(value=shown, visible=bool(shown)), session,
        gr.update(visible=not shown),
        composer if composer is not None else gr.update(value=None),
        gr.update(visible=pending == "clarification"),
        gr.update(visible=pending == "validation"),
        gr.update(value=f'<p>{t["choose"]}</p>'), gr.update(value=f'<p>{t["decide"]}</p>'),
        gr.update(value=t["yes"]), gr.update(value=t["no"]),
    )


def _advance(session: dict, history: list, payload):
    result = graph_module.safe_invoke(GRAPH, payload, {"configurable": {"thread_id": session["thread"]}})
    lang = session.get("lang", "fr")
    if "__interrupt__" in result:
        info = result["__interrupt__"][0].value
        session["pending"] = info["type"]
        if info["type"] == "clarification":
            message = render.notice(render.T[lang]["clarify"], "ask")
        else:
            message = render.draft(info["ticket"], result.get("hits") or [], lang)
    else:
        session["pending"] = None
        message = render.answer(result, lang)
    # la saisie n'est pas touchee : l'utilisateur a pu commencer sa question suivante
    return _view(session, history + [_bot(message)], composer=gr.update())


def _readable_photo(path: str) -> str | None:
    """Redresse la photo (orientation du telephone) ; None si ce n'est pas une image lisible."""
    try:
        with Image.open(path) as source:
            photo = ImageOps.exif_transpose(source).convert("RGB")
        target = Path(path).with_name(f"photo_{uuid.uuid4().hex}.png")
        photo.save(target)
        return str(target)
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


# ---------- actions ----------
def send(entry, history, session, request: gr.Request):
    user = current_user(request)
    history = history or []
    message = ((entry or {}).get("text") or "").strip()
    files = (entry or {}).get("files") or []
    t = render.T[session.get("lang", "fr")]
    if not message:
        if files:
            gr.Info(t["need_text"])
        yield _view(session, history, composer=gr.update())
        return
    audit_log.event("question", user=user.username, count=len(message))

    if session["pending"]:  # reponse a une clarification / validation, tapee a la main
        history = history + [_user(render.reply(message))]
        yield _view(session, history, t["resuming"])
        yield _advance(session, history, Command(resume=message))
        return

    image = _readable_photo(files[0]) if files else None
    if files and image is None:
        gr.Warning(t["bad_photo"])
        yield _view(session, history, composer=gr.update(value={"text": message, "files": []}))
        return
    session = {"thread": uuid.uuid4().hex, "pending": None, "lang": detect_lang(message)}
    history = history + [_user(render.question(message))]
    if image:
        history.append(_user({"path": image, "alt_text": render.T[session["lang"]]["photo"]}))
    yield _view(session, history, render.T[session["lang"]]["searching"])
    payload = {"question": message, "groups": user.groups,
               "image_path": image, "user": user.username}
    yield _advance(session, history, payload)


def make_choose(answer: str):
    """Bouton de clarification (equipement) ou de validation (oui / non)."""
    expected = "validation" if answer in ("oui", "non") else "clarification"

    def _fn(history, session, request: gr.Request):
        current_user(request)
        if session.get("pending") != expected:  # double-clic ou bouton perime : on ignore
            yield _view(session, history)
            return
        t = render.T[session.get("lang", "fr")]
        label = {"oui": t["yes"], "non": t["no"]}.get(answer, answer)
        waiting = t["creating"] if answer == "oui" else t["resuming"] if answer == "non" else t["searching"]
        history = history + [_user(render.reply(label))]
        yield _view(session, history, waiting)
        yield _advance(session, history, Command(resume=answer))
    return _fn


def reset():
    return _view(_new_session(), [])


def open_tickets() -> str:
    tools = graph_module._get_tools()
    return render.tickets([
        (equipment, ticket)
        for equipment in render.EQUIPMENT
        for ticket in tools.call("get_open_tickets", {"equipment_id": equipment})["tickets"]
    ])


# ---------- interface ----------
blocks_kwargs = {} if THEME_IN_LAUNCH else {"theme": THEME, "css": CSS}
with gr.Blocks(title="MaintiDoc", analytics_enabled=False, fill_width=True, **blocks_kwargs) as demo:
    session = gr.State(_new_session())
    gr.HTML(TOPBAR, elem_id="md-top")
    with gr.Row(elem_id="md-app"):
        with gr.Column(elem_id="md-side", scale=0, min_width=0):
            gr.HTML(BRAND)
            reset_btn = gr.Button("Nouvelle conversation", elem_id="md-new")
            gr.HTML(MANUALS)
            with gr.Row(elem_id="md-tickets-head"):
                gr.HTML('<h2 class="md-h">Tickets ouverts</h2>')
                refresh_btn = gr.Button("Actualiser", elem_id="md-refresh")
            tickets_html = gr.HTML(elem_id="md-tickets")
            who_html = gr.HTML(elem_id="md-who")
        with gr.Column(elem_id="md-main", scale=1, min_width=0):
            with gr.Column(elem_id="md-empty") as empty:
                gr.HTML(EMPTY)
                with gr.Column(elem_id="md-examples"):
                    examples = [gr.Button(text, elem_classes="md-example") for text in EXAMPLES]
            chatbot = gr.Chatbot(
                visible=False, show_label=False, container=False, elem_id="md-chat", height="100%",
                layout="panel", buttons=[], latex_delimiters=[], feedback_options=None,
                group_consecutive_messages=False,
            )
            with gr.Column(elem_id="md-dock"):
                with gr.Row(visible=False, elem_classes="md-choice") as row_clar:
                    ask_clar = gr.HTML()
                    btn_san = gr.Button("SAN-LAB-2000")
                    btn_ups = gr.Button("UPS-LAB-3000")
                with gr.Row(visible=False, elem_classes="md-choice") as row_valid:
                    ask_valid = gr.HTML()
                    btn_no = gr.Button(render.T["fr"]["no"])
                    btn_yes = gr.Button(render.T["fr"]["yes"], variant="primary")
                composer = gr.MultimodalTextbox(
                    placeholder="Code, composant ou symptôme", show_label=False, label="Question",
                    file_types=["image"], file_count="single", sources=["upload"], max_lines=6,
                    max_plain_text_length=10000, container=False, elem_id="md-composer", autofocus=True,
                )
                gr.HTML('<p class="md-foot">Vérifiez la source avant d\'intervenir. '
                        "Aucun ticket n'est créé sans votre validation.</p>")

    outs = [chatbot, session, empty, composer, row_clar, row_valid, ask_clar, ask_valid, btn_yes, btn_no]
    demo.load(user_card, None, who_html, show_progress="hidden")
    demo.load(open_tickets, None, tickets_html, show_progress="hidden")
    refresh_btn.click(open_tickets, None, tickets_html, show_progress="hidden")
    running = [composer.submit(send, [composer, chatbot, session], outs, show_progress="hidden")]
    for button, choice in (
        (btn_san, "SAN-LAB-2000"), (btn_ups, "UPS-LAB-3000"), (btn_yes, "oui"), (btn_no, "non"),
    ):
        event = button.click(make_choose(choice), [chatbot, session], outs, show_progress="hidden")
        if choice == "oui":  # la liste laterale suit la creation du ticket
            event.then(open_tickets, None, tickets_html, show_progress="hidden")
        running.append(event)
    reset_btn.click(reset, None, outs, cancels=running, show_progress="hidden")
    for button, text in zip(examples, EXAMPLES):
        button.click(lambda t=text: {"text": t, "files": []}, None, composer, show_progress="hidden")

# L'habillage est impose ici, pour que `app.py` seul comme `run_all.py`
# affichent la meme interface, sans modifier run_all.py.
_original_launch = demo.launch


def _launch_with_shell(*args, **kwargs):
    return _original_launch(*args, **shell.launch_options(kwargs))


demo.launch = _launch_with_shell

if __name__ == "__main__":
    launch_kwargs = {"theme": THEME, "css": CSS} if THEME_IN_LAUNCH else {}
    demo.launch(server_name="127.0.0.1", auth=check_login, **launch_kwargs)
