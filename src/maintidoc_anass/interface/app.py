import maintidoc_anass.core.hf_compat  # noqa: F401

import atexit
import inspect
import re
import uuid

import gradio as gr
from langgraph.types import Command

from maintidoc_anass.orchestration import graph as graph_module

GRAPH = graph_module.build_graph()
atexit.register(graph_module.close_resources)

PROFILES = {"Technicien": ["technicien"], "Responsable": ["responsable"]}
EXAMPLES = [
    "Que signifie le code AL-01 ?",
    "Le disque B03 est en défaut, que faire ?",
    "Quels sont les antécédents de la baie SAN ?",
    "Sur la baie SAN, quand faut-il escalader une alerte critique ?",
    "Quelle est la marque des batteries de l'onduleur ?",
]
PLACEHOLDER = (
    "### Posez une question de maintenance\n"
    "Je réponds **uniquement à partir des manuels**, avec la source de chaque information.\n\n"
    "*Aucun ticket n'est créé sans votre validation.*"
)

HERO = """
<div class="hero">
  <div class="leds"><span class="led g"></span><span class="led o"></span><span class="led r"></span></div>
  <div>
    <h1>MaintiDoc</h1>
    <p>Assistant de maintenance multimodal · sources citées · validation humaine avant tout ticket</p>
  </div>
</div>
"""
EQUIPMENTS = """
<div class="card"><b>SAN-LAB-2000</b><br><span>Baie de stockage · Fibre Channel · contrôleurs A/B</span><br>
<span class="tag">SAN-MAN-001</span><span class="tag">rév. 1.1</span></div>
<div class="card"><b>UPS-LAB-3000</b><br><span>Onduleur · batteries B1-B4 · bypass statique</span><br>
<span class="tag">UPS-MAN-001</span><span class="tag">rév. 1.0</span></div>
"""

CSS = """
.gradio-container {max-width: 1280px !important; margin: auto;}
.hero {display:flex; align-items:center; gap:20px; padding:18px 24px; border-radius:16px;
  background: linear-gradient(120deg,#13293d 0%,#0f1d2b 55%,#2a1d07 130%); border:1px solid #223244;}
.hero h1 {margin:0; font-size:1.8rem; letter-spacing:.5px; color:#f3f6f9;}
.hero p {margin:2px 0 0; color:#8fa3b8; font-size:.92rem;}
.leds {display:flex; gap:8px;}
.led {width:15px; height:15px; border-radius:50%;}
.led.g {background:#22c55e; box-shadow:0 0 10px #22c55e;}
.led.o {background:#f59e0b; box-shadow:0 0 10px #f59e0b; animation:pulse 1.8s infinite;}
.led.r {background:#ef4444; box-shadow:0 0 10px #ef4444; opacity:.35;}
@keyframes pulse {0%,100% {opacity:1;} 50% {opacity:.3;}}
.card {border:1px solid #223244; border-radius:12px; padding:12px 14px; background:#0f1822; margin-bottom:8px;}
.card b {color:#f3f6f9;}
.card span {color:#8fa3b8; font-size:.85rem;}
.card .tag {display:inline-block; font-size:.72rem; padding:1px 9px; border-radius:999px;
  background:#16314a; color:#7cc4ff; margin:6px 4px 0 0;}
.chip {border-radius:999px !important; font-size:.82rem !important;}
"""

PALETTE = {
    "body_background_fill": "#0b1219",
    "background_fill_primary": "#111b26",
    "background_fill_secondary": "#0f1822",
    "block_background_fill": "#111b26",
    "block_border_color": "#223244",
    "block_label_background_fill": "#111b26",
    "block_label_text_color": "#8fa3b8",
    "body_text_color": "#e6edf3",
    "body_text_color_subdued": "#8fa3b8",
    "input_background_fill": "#0f1822",
    "input_border_color": "#2a3d52",
    "border_color_primary": "#223244",
    "panel_background_fill": "#111b26",
    "button_primary_background_fill": "#f59e0b",
    "button_primary_background_fill_hover": "#fbbf24",
    "button_primary_text_color": "#1a1203",
    "button_secondary_background_fill": "#1a2735",
    "button_secondary_background_fill_hover": "#223347",
    "button_secondary_text_color": "#e6edf3",
}
THEME = gr.themes.Base(
    primary_hue="amber",
    neutral_hue="slate",
    font=["Segoe UI", "system-ui", "sans-serif"],
    font_mono=["Cascadia Code", "Consolas", "monospace"],
).set(**PALETTE, **{f"{k}_dark": v for k, v in PALETTE.items()})

CHATBOT_KWARGS = (
    {"type": "messages"} if "type" in inspect.signature(gr.Chatbot.__init__).parameters else {}
)
THEME_IN_LAUNCH = "theme" in inspect.signature(gr.Blocks.launch).parameters


def pretty(text: str) -> str:
    """Met en forme la reponse du graphe (texte brut) en markdown."""
    out = []
    for line in text.split("\n"):
        match = re.match(r"\[([^\]]+)\]\s*(.*)", line)
        if match:
            out.append(f"`{match.group(1)}` {match.group(2)}".rstrip())
        elif line.startswith("Sources :"):
            out.append("📎 **Sources** — " + line.removeprefix("Sources : "))
        elif line.startswith("Antecedent "):
            out.append("🕘 **Antécédent** " + line.removeprefix("Antecedent "))
        elif line.startswith("Ticket :"):
            out.append("🎫 **Ticket** — " + line.removeprefix("Ticket : "))
        elif line.startswith("Un ticket ouvert"):
            out.append("⚠️ " + line)
        else:
            out.append(line)
    return "\n\n".join(out)


def _assistant(text: str) -> dict:
    return {"role": "assistant", "content": text}


def _view(session: dict, history: list, trace: str = ""):
    pending = session["pending"]
    return (
        history, session, trace,
        gr.update(visible=pending == "clarification"),
        gr.update(visible=pending == "validation"),
        "",    # vide la zone de saisie
        None,  # vide la photo
    )


def _advance(session: dict, history: list, payload):
    result = GRAPH.invoke(payload, {"configurable": {"thread_id": session["thread"]}})
    trace = ""
    if "__interrupt__" in result:
        info = result["__interrupt__"][0].value
        session["pending"] = info["type"]
        if info["type"] == "clarification":
            history.append(_assistant("🤔 " + info["question"]))
        else:
            t = info["ticket"]
            history.append(_assistant(
                f"🎫 **Brouillon de ticket** · `{t['equipment_id']}`\n\n"
                f"**Titre** — {t['title']}\n\n**Description** — {t['description']}\n\n"
                f"**Sources** — {' ; '.join(t['sources']) or '-'}\n\n"
                "**Valider la création de ce ticket ?**"
            ))
    else:
        session["pending"] = None
        history.append(_assistant(pretty(result["final_answer"])))
        trace = "\n".join(result["trace"])
    return _view(session, history, trace)


def send(message, image, profile, history, session):
    message = (message or "").strip()
    if not message:
        return _view(session, history)
    history = history + [{"role": "user", "content": message + (" 📷" if image else "")}]
    if session["pending"]:  # reponse a une clarification / validation, tapee a la main
        return _advance(session, history, Command(resume=message))
    session = {"thread": uuid.uuid4().hex, "pending": None}
    payload = {"question": message, "groups": PROFILES[profile],
               "image_path": image, "user": profile.lower()}
    return _advance(session, history, payload)


def choose(answer: str, history, session):
    if not session.get("pending"):  # double-clic ou bouton perime : on ignore
        return _view(session, history)
    history = history + [{"role": "user", "content": answer}]
    return _advance(session, history, Command(resume=answer))

def reset():
    return _view({"thread": None, "pending": None}, [], "")

def open_tickets_md() -> str:
    tools = graph_module._get_tools()
    lines = []
    for equipment in ("SAN-LAB-2000", "UPS-LAB-3000"):
        for t in tools.call("get_open_tickets", {"equipment_id": equipment})["tickets"]:
            lines.append(f"- **{t['ticket_id']}** · `{equipment}` · {t['title']}")
    return "\n".join(lines) or "*Aucun ticket ouvert.*"

blocks_kwargs = {} if THEME_IN_LAUNCH else {"theme": THEME, "css": CSS}
with gr.Blocks(title="MaintiDoc", analytics_enabled=False, **blocks_kwargs) as demo:
    gr.HTML(HERO)
    session = gr.State({"thread": None, "pending": None})
    with gr.Row():
        with gr.Column(scale=3):
            chatbot = gr.Chatbot(height=500, show_label=False, placeholder=PLACEHOLDER, **CHATBOT_KWARGS)
            with gr.Row(visible=False) as row_clar:
                btn_san = gr.Button("🗄️ SAN-LAB-2000 · baie de stockage")
                btn_ups = gr.Button("🔋 UPS-LAB-3000 · onduleur")
            with gr.Row(visible=False) as row_valid:
                btn_yes = gr.Button("✅ Valider le ticket", variant="primary")
                btn_no = gr.Button("✖ Refuser")
            with gr.Row():
                textbox = gr.Textbox(
                    placeholder="Posez votre question de maintenance…",
                    show_label=False, scale=6, container=False,
                )
                send_btn = gr.Button("Envoyer", variant="primary", scale=1)
            with gr.Row():
                chips = [gr.Button(text, size="sm", elem_classes="chip") for text in EXAMPLES]
        with gr.Column(scale=1, min_width=280):
            profile = gr.Radio(
                list(PROFILES), value="Technicien",
                label="Profil (simulé · authentification réelle au ticket 5)",
            )
            gr.HTML(EQUIPMENTS)
            image = gr.Image(
                type="filepath", label="📷 Photo du panneau (optionnel)",
                sources=["upload"], height=160,
            )
            reset_btn = gr.Button("🧹 Nouvelle conversation")
            with gr.Accordion("🎫 Tickets ouverts", open=False):
                tickets_md = gr.Markdown()
                refresh_btn = gr.Button("Actualiser", size="sm")
            with gr.Accordion("🔍 Trace du graphe", open=False):
                trace_box = gr.Textbox(lines=8, interactive=False, show_label=False)

    outs = [chatbot, session, trace_box, row_clar, row_valid, textbox, image]
    refresh_btn.click(open_tickets_md, None, tickets_md)
    demo.load(open_tickets_md, None, tickets_md)   
    textbox.submit(send, [textbox, image, profile, chatbot, session], outs)
    send_btn.click(send, [textbox, image, profile, chatbot, session], outs)
    reset_btn.click(reset, None, outs)
    for chip, text in zip(chips, EXAMPLES):
        chip.click(lambda t=text: t, None, textbox)
    for button, answer in (
        (btn_san, "SAN-LAB-2000"), (btn_ups, "UPS-LAB-3000"), (btn_yes, "oui"), (btn_no, "non"),
    ):
        button.click(lambda h, s, a=answer: choose(a, h, s), [chatbot, session], outs)

if __name__ == "__main__":
    launch_kwargs = {"theme": THEME, "css": CSS} if THEME_IN_LAUNCH else {}
    demo.launch(server_name="127.0.0.1", **launch_kwargs)