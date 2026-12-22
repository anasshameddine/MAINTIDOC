import maintidoc_anass.core.hf_compat  # noqa: F401
import maintidoc_anass.security.config  # noqa: F401

import atexit
import html
import inspect
import re
import uuid

import gradio as gr
from langgraph.types import Command

from maintidoc_anass.core.lang import detect_lang
from maintidoc_anass.interface.i18n import UI, classify
from maintidoc_anass.orchestration import graph as graph_module
from maintidoc_anass.security import users
from maintidoc_anass.security import audit_log


GRAPH = graph_module.build_graph()
atexit.register(graph_module.close_resources)

EXAMPLES = [
    "Que signifie le code AL-01 ?",
    "Le disque B03 est en défaut, que faire ?",
    "Quels sont les antécédents de la baie SAN ?",
    "What does alarm AL-01 mean on the UPS?",
    "Sensor T1 failed, what should I do?",
]
PLACEHOLDER = (
    "### ⚙️ Posez une question de maintenance · Ask a maintenance question\n"
    "Je réponds **uniquement à partir des manuels**, avec la source de chaque information. "
    "*I only answer from the manuals, with sources.*\n\n"
    "*Aucun ticket n'est créé sans votre validation · No ticket without your approval.*"
)

HERO = """
<div class="hero">
  <div class="hero-left">
    <div class="leds"><span class="led g"></span><span class="led o"></span><span class="led r"></span></div>
    <div>
      <h1>Mainti<span>Doc</span></h1>
      <p>Assistant de maintenance multimodal · FR / EN · sources citées · validation humaine avant tout ticket</p>
    </div>
  </div>
  <div class="pills">
    <span class="pill">🧠 LLM local</span>
    <span class="pill">🔎 Recherche hybride</span>
    <span class="pill">🔌 MCP tickets</span>
    <span class="pill">🔐 RBAC</span>
  </div>
</div>
"""
EQUIPMENTS = """
<div class="eq eq-san">
  <div class="eq-ico">🗄️</div>
  <div><b>SAN-LAB-2000</b><br><span>Baie de stockage · Fibre Channel · contrôleurs A/B</span><br>
  <span class="tag">SAN-MAN-001</span><span class="tag">rév. 1.1</span></div>
</div>
<div class="eq eq-ups">
  <div class="eq-ico">🔋</div>
  <div><b>UPS-LAB-3000</b><br><span>Onduleur · batteries B1-B4 · bypass statique</span><br>
  <span class="tag">UPS-MAN-001</span><span class="tag">rév. 1.0</span></div>
</div>
"""

ROLE_STYLE = {
    "technicien": {"icon": "🔧", "label": "Technicien", "access": "Documents standards", "level": 50},
    "responsable": {"icon": "🛡️", "label": "Responsable", "access": "Standards + restreints", "level": 100},
}

CSS = """
.gradio-container {max-width: 1320px !important; margin: auto;
  background: radial-gradient(circle at 10% 0%, rgba(6,182,212,.08), transparent 40%),
              radial-gradient(circle at 90% 10%, rgba(245,158,11,.07), transparent 35%) !important;}
footer {display:none !important;}

/* ---------- hero ---------- */
.hero {display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:16px;
  padding:20px 26px; border-radius:18px; border:1px solid #1f3346;
  background: linear-gradient(120deg,#0f2436 0%,#0c1824 55%,#241a08 130%);
  box-shadow: 0 10px 30px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.04);}
.hero-left {display:flex; align-items:center; gap:20px;}
.hero h1 {margin:0; font-size:2rem; font-weight:800; letter-spacing:.5px; color:#f3f6f9;}
.hero h1 span {background:linear-gradient(90deg,#22d3ee,#3b82f6); -webkit-background-clip:text;
  background-clip:text; color:transparent;}
.hero p {margin:2px 0 0; color:#8fa3b8; font-size:.92rem;}
.pills {display:flex; gap:8px; flex-wrap:wrap;}
.pill {font-size:.75rem; padding:5px 11px; border-radius:999px; color:#bfe9ff;
  background:rgba(34,211,238,.08); border:1px solid rgba(34,211,238,.25);}
.leds {display:flex; gap:8px;}
.led {width:14px; height:14px; border-radius:50%;}
.led.g {background:#22c55e; box-shadow:0 0 12px #22c55e;}
.led.o {background:#f59e0b; box-shadow:0 0 12px #f59e0b; animation:pulse 1.8s infinite;}
.led.r {background:#ef4444; box-shadow:0 0 12px #ef4444; opacity:.35;}
@keyframes pulse {0%,100% {opacity:1;} 50% {opacity:.3;}}

/* ---------- carte utilisateur ---------- */
.usercard {position:relative; overflow:hidden; border-radius:18px; padding:16px;
  background: linear-gradient(160deg,#102131,#0c1621); border:1px solid #1f3346;
  box-shadow: 0 8px 24px rgba(0,0,0,.35);}
.usercard::before {content:""; position:absolute; inset:-40% -40% auto auto; width:160px; height:160px;
  border-radius:50%; filter:blur(40px); opacity:.35; background:var(--accent);}
.role-technicien {--accent:#22d3ee; --accent2:#3b82f6;}
.role-responsable {--accent:#fbbf24; --accent2:#f97316;}
.u-top {display:flex; align-items:center; gap:14px; position:relative;}
.avatar {position:relative; width:54px; height:54px; border-radius:50%; padding:3px;
  background:conic-gradient(from 180deg, var(--accent), var(--accent2), var(--accent));
  animation: spin 6s linear infinite;}
.avatar span {display:flex; align-items:center; justify-content:center; width:100%; height:100%;
  border-radius:50%; background:#0c1621; color:#f3f6f9; font-weight:800; font-size:1.35rem;
  animation: spin 6s linear infinite reverse;}
.avatar i {position:absolute; right:1px; bottom:1px; width:13px; height:13px; border-radius:50%;
  background:#22c55e; border:2px solid #0c1621; box-shadow:0 0 8px #22c55e;}
@keyframes spin {to {transform: rotate(360deg);}}
.uname {color:#f3f6f9; font-weight:700; font-size:1.08rem;}
.hello {color:#8fa3b8; font-size:.75rem;}
.badge {display:inline-block; margin-top:5px; font-size:.75rem; font-weight:700; padding:3px 10px;
  border-radius:999px; color:#0b1219; background:linear-gradient(90deg,var(--accent),var(--accent2));}
.access {position:relative; margin-top:14px;}
.access-head {display:flex; justify-content:space-between; color:#8fa3b8; font-size:.74rem;}
.access-head b {color:#e6edf3; font-weight:600;}
.bar {height:7px; margin-top:6px; border-radius:999px; background:#1a2a3a; overflow:hidden;}
.fill {height:100%; border-radius:999px; background:linear-gradient(90deg,var(--accent),var(--accent2));
  box-shadow:0 0 10px var(--accent);}
a.logout {position:relative; display:flex; align-items:center; justify-content:center; gap:8px;
  margin-top:14px; padding:10px; border-radius:12px; text-decoration:none !important;
  font-weight:700; font-size:.88rem; color:#fecaca !important;
  background:rgba(239,68,68,.10); border:1px solid rgba(239,68,68,.35); transition:all .2s ease;}
a.logout:hover {color:#fff !important; background:linear-gradient(90deg,#ef4444,#b91c1c);
  border-color:#ef4444; box-shadow:0 0 18px rgba(239,68,68,.5); transform:translateY(-1px);}

/* ---------- equipements ---------- */
.eq {display:flex; gap:12px; align-items:flex-start; border-radius:14px; padding:12px 14px;
  margin-bottom:8px; background:#0f1822; border:1px solid #1f3346; border-left:3px solid var(--c);}
.eq-san {--c:#3b82f6;} .eq-ups {--c:#f59e0b;}
.eq-ico {font-size:1.5rem;}
.eq b {color:#f3f6f9;}
.eq span {color:#8fa3b8; font-size:.83rem;}
.eq .tag {display:inline-block; font-size:.7rem; padding:1px 9px; border-radius:999px;
  background:#16314a; color:#7cc4ff; margin:6px 4px 0 0;}

/* ---------- boutons ---------- */
button.btn-send {background:linear-gradient(135deg,#06b6d4,#3b82f6) !important; color:#fff !important;
  border:none !important; font-weight:700 !important; box-shadow:0 4px 14px rgba(59,130,246,.35) !important;}
button.btn-send:hover {filter:brightness(1.12); box-shadow:0 0 20px rgba(34,211,238,.55) !important;}
button.btn-ok {background:linear-gradient(135deg,#22c55e,#15803d) !important; color:#fff !important;
  border:none !important; font-weight:700 !important; box-shadow:0 0 16px rgba(34,197,94,.35) !important;}
button.btn-ok:hover {filter:brightness(1.12); box-shadow:0 0 24px rgba(34,197,94,.6) !important;}
button.btn-ko {background:rgba(239,68,68,.10) !important; color:#fecaca !important;
  border:1px solid rgba(239,68,68,.45) !important; font-weight:700 !important;}
button.btn-ko:hover {background:linear-gradient(135deg,#ef4444,#b91c1c) !important; color:#fff !important;}
button.btn-san {background:rgba(59,130,246,.12) !important; color:#bfdbfe !important;
  border:1px solid rgba(59,130,246,.5) !important; font-weight:600 !important;}
button.btn-san:hover {background:#2563eb !important; color:#fff !important; box-shadow:0 0 18px rgba(59,130,246,.5) !important;}
button.btn-ups {background:rgba(245,158,11,.12) !important; color:#fde68a !important;
  border:1px solid rgba(245,158,11,.5) !important; font-weight:600 !important;}
button.btn-ups:hover {background:#d97706 !important; color:#fff !important; box-shadow:0 0 18px rgba(245,158,11,.5) !important;}
button.btn-ghost {background:#132131 !important; color:#cfe3f5 !important; border:1px solid #24394f !important;}
button.btn-ghost:hover {border-color:#22d3ee !important; color:#fff !important; box-shadow:0 0 12px rgba(34,211,238,.3) !important;}
button.chip {border-radius:999px !important; font-size:.8rem !important; background:rgba(255,255,255,.03) !important;
  color:#a9bccf !important; border:1px solid #24394f !important; transition:all .2s ease;}
button.chip:hover {color:#fff !important; border-color:#22d3ee !important; background:rgba(34,211,238,.10) !important;
  box-shadow:0 0 12px rgba(34,211,238,.3) !important;}

/* ---------- bulles du chat : lisibles ---------- */
.message.user, [data-testid="user"] {
  background: linear-gradient(135deg,#0e4f63,#12364f) !important;
  color: #f0fbff !important;
  border: 1px solid #1f6f85 !important;
}
.message.user *, [data-testid="user"] * {color: #f0fbff !important;}
.message.bot, [data-testid="bot"] {
  background: #13202d !important;
  color: #e6edf3 !important;
  border: 1px solid #24394f !important;
}
.message.bot *, [data-testid="bot"] * {color: #e6edf3 !important;}
.message.bot code, .message.user code, .prose code {
  background: #0b1822 !important;
  color: #7fe7ff !important;
  border: 1px solid #22d3ee !important;
  padding: 1px 6px !important;
  border-radius: 6px !important;
}
"""

PALETTE = {
    "body_background_fill": "#0a1018",
    "background_fill_primary": "#101a25",
    "background_fill_secondary": "#0d1620",
    "block_background_fill": "#101a25",
    "block_border_color": "#1f3346",
    "block_label_background_fill": "#101a25",
    "block_label_text_color": "#8fa3b8",
    "body_text_color": "#e6edf3",
    "body_text_color_subdued": "#8fa3b8",
    "input_background_fill": "#0d1620",
    "input_border_color": "#24394f",
    "input_border_color_focus": "#22d3ee",
    "border_color_primary": "#1f3346",
    "panel_background_fill": "#101a25",
    "button_primary_background_fill": "linear-gradient(135deg,#06b6d4,#3b82f6)",
    "button_primary_background_fill_hover": "linear-gradient(135deg,#22d3ee,#60a5fa)",
    "button_primary_text_color": "#ffffff",
    "button_secondary_background_fill": "#132131",
    "button_secondary_background_fill_hover": "#1a2c40",
    "button_secondary_text_color": "#e6edf3",
}
THEME = gr.themes.Base(
    primary_hue="cyan",
    neutral_hue="slate",
    radius_size="lg",
    font=["Segoe UI", "system-ui", "sans-serif"],
    font_mono=["Cascadia Code", "Consolas", "monospace"],
).set(**PALETTE, **{f"{k}_dark": v for k, v in PALETTE.items()})

CHATBOT_KWARGS = (
    {"type": "messages"} if "type" in inspect.signature(gr.Chatbot.__init__).parameters else {}
)
THEME_IN_LAUNCH = "theme" in inspect.signature(gr.Blocks.launch).parameters

AUTH_MESSAGE = """
<style>
  .lg-wrap {text-align:center; padding:6px 0 4px;}
  .lg-leds {display:flex; justify-content:center; gap:9px; margin-bottom:14px;}
  .lg-led {width:13px; height:13px; border-radius:50%;}
  .lg-led.g {background:#22c55e; box-shadow:0 0 12px #22c55e;}
  .lg-led.o {background:#f59e0b; box-shadow:0 0 12px #f59e0b; animation:lgpulse 1.8s infinite;}
  .lg-led.r {background:#ef4444; box-shadow:0 0 12px #ef4444; opacity:.35;}
  @keyframes lgpulse {0%,100% {opacity:1;} 50% {opacity:.3;}}
  .lg-title {margin:0; font-size:2.6rem; font-weight:800; letter-spacing:.5px; color:#f3f6f9;}
  .lg-title span {background:linear-gradient(90deg,#22d3ee,#3b82f6); -webkit-background-clip:text;
    background-clip:text; color:transparent;}
  .lg-sub {margin:6px 0 0; color:#8fa3b8; font-size:.95rem;}
  .lg-pills {display:flex; justify-content:center; flex-wrap:wrap; gap:8px; margin:16px 0 6px;}
  .lg-pill {font-size:.74rem; padding:5px 12px; border-radius:999px; color:#bfe9ff;
    background:rgba(34,211,238,.08); border:1px solid rgba(34,211,238,.28);}
  .lg-lock {margin-top:14px; font-size:.8rem; color:#fde68a; padding:8px 12px; border-radius:10px;
    background:rgba(245,158,11,.08); border:1px solid rgba(245,158,11,.3);}
  .gradio-container {
    background: radial-gradient(circle at 15% 0%, rgba(6,182,212,.16), transparent 45%),
                radial-gradient(circle at 85% 100%, rgba(245,158,11,.12), transparent 40%),
                #0a1018 !important;
  }
</style>
<div class="lg-wrap">
  <div class="lg-leds"><span class="lg-led g"></span><span class="lg-led o"></span><span class="lg-led r"></span></div>
  <h1 class="lg-title">Mainti<span>Doc</span></h1>
  <p class="lg-sub">Assistant de maintenance intelligent · FR / EN<br>Intelligent maintenance assistant</p>
  <div class="lg-pills">
    <span class="lg-pill">📎 Sources citées</span>
    <span class="lg-pill">🧠 IA locale</span>
    <span class="lg-pill">🛡️ Accès par rôle</span>
    <span class="lg-pill">✅ Validation humaine</span>
  </div>
  <div class="lg-lock">🔐 Accès réservé aux techniciens et responsables · Restricted access</div>
</div>
"""

# ---------- authentification ----------
def check_login(username: str, password: str) -> bool:
    """Appelee par Gradio sur l'ecran de connexion."""
    return users.authenticate(username, password) is not None


def current_user(request: gr.Request) -> users.User:
    """Utilisateur connecte, relu en base : le role ne vient jamais du navigateur."""
    name = getattr(request, "username", None)
    user = users.get_user(name) if name else None
    if user is None:
        raise gr.Error("Session invalide : reconnectez-vous.")
    return user


def user_card(request: gr.Request) -> str:
    user = current_user(request)
    style = ROLE_STYLE[user.role]
    name = html.escape(user.username)
    return f"""
<div class="usercard role-{user.role}">
  <div class="u-top">
    <div class="avatar"><span>{name[:1].upper()}</span><i></i></div>
    <div>
      <div class="hello">Session active</div>
      <div class="uname">{name}</div>
      <div class="badge">{style['icon']} {style['label']}</div>
    </div>
  </div>
  <div class="access">
    <div class="access-head"><span>Niveau d'accès</span><b>{style['access']}</b></div>
    <div class="bar"><div class="fill" style="width:{style['level']}%"></div></div>
  </div>
  <a class="logout" href="/logout">⏻ Se déconnecter</a>
</div>
"""


# ---------- mise en forme ----------
def pretty(text: str) -> str:
    """Met en forme la reponse du graphe (texte brut) en markdown, en francais ou en anglais."""
    out = []
    for line in text.split("\n"):
        kind, rest = classify(line)
        match = re.match(r"\[([^\]]+)\]\s*(.*)", line)
        if match:
            out.append(f"`{match.group(1)}` {match.group(2)}".rstrip())
        elif kind == "sources":
            out.append("📎 **Sources** — " + rest)
        elif kind == "history":
            label = "Antécédent" if line.startswith("Antecedent") else "History"
            out.append(f"🕘 **{label}** " + rest)
        elif kind == "ticket":
            out.append("🎫 **Ticket** — " + rest)
        elif kind == "duplicate":
            out.append("⚠️ " + rest)
        else:
            out.append(line)
    return "\n\n".join(out)


def _assistant(text: str) -> dict:
    return {"role": "assistant", "content": text}


def _view(session: dict, history: list, trace: str = ""):
    pending = session["pending"]
    t = UI[session.get("lang", "fr")]
    return (
        history, session, trace,
        gr.update(visible=pending == "clarification"),
        gr.update(visible=pending == "validation"),
        "",    # vide la zone de saisie
        None,  # vide la photo
        gr.update(value=t["btn_san"]), gr.update(value=t["btn_ups"]),
        gr.update(value=t["btn_yes"]), gr.update(value=t["btn_no"]),
    )


def _advance(session: dict, history: list, payload):
    result = graph_module.safe_invoke(GRAPH, payload, {"configurable": {"thread_id": session["thread"]}})
    t = UI[session.get("lang", "fr")]
    trace = ""
    if "__interrupt__" in result:
        info = result["__interrupt__"][0].value
        session["pending"] = info["type"]
        if info["type"] == "clarification":
            history.append(_assistant("🤔 " + info["question"]))
        else:
            d = info["ticket"]
            history.append(_assistant(
                f"🎫 **{t['draft_title']}** · `{d['equipment_id']}`\n\n"
                f"**{t['title']}** — {d['title']}\n\n**{t['description']}** — {d['description']}\n\n"
                f"**{t['sources']}** — {' ; '.join(d['sources']) or '-'}\n\n"
                f"**{t['validate_q']}**"
            ))
    else:
        session["pending"] = None
        history.append(_assistant(pretty(result["final_answer"])))
        trace = "\n".join(result["trace"])
    return _view(session, history, trace)


# ---------- actions ----------
def send(message, image, history, session, request: gr.Request):
    user = current_user(request)
    message = (message or "").strip()
    if not message:
        return _view(session, history)
    audit_log.event("question", user=user.username, count=len(message))
    history = history + [{"role": "user", "content": message + (" 📷" if image else "")}]
    if session["pending"]:  # reponse a une clarification / validation, tapee a la main
        return _advance(session, history, Command(resume=message))
    session = {"thread": uuid.uuid4().hex, "pending": None, "lang": detect_lang(message)}
    payload = {"question": message, "groups": user.groups,
               "image_path": image, "user": user.username}
    return _advance(session, history, payload)


def choose(answer: str, history, session, request: gr.Request):
    current_user(request)
    if not session.get("pending"):  # double-clic ou bouton perime : on ignore
        return _view(session, history)
    history = history + [{"role": "user", "content": answer}]
    return _advance(session, history, Command(resume=answer))


def make_choose(answer: str):
    def _fn(history, session, request: gr.Request):
        return choose(answer, history, session, request)
    return _fn


def reset():
    return _view({"thread": None, "pending": None, "lang": "fr"}, [], "")


def open_tickets_md() -> str:
    tools = graph_module._get_tools()
    lines = []
    for equipment in ("SAN-LAB-2000", "UPS-LAB-3000"):
        for t in tools.call("get_open_tickets", {"equipment_id": equipment})["tickets"]:
            lines.append(f"- **{t['ticket_id']}** · `{equipment}` · {t['title']}")
    return "\n".join(lines) or "*Aucun ticket ouvert · No open tickets.*"


# ---------- interface ----------
blocks_kwargs = {} if THEME_IN_LAUNCH else {"theme": THEME, "css": CSS}
with gr.Blocks(title="MaintiDoc", analytics_enabled=False, **blocks_kwargs) as demo:
    gr.HTML(HERO)
    session = gr.State({"thread": None, "pending": None, "lang": "fr"})
    with gr.Row():
        with gr.Column(scale=3):
            chatbot = gr.Chatbot(height=520, show_label=False, placeholder=PLACEHOLDER, **CHATBOT_KWARGS)
            with gr.Row(visible=False) as row_clar:
                btn_san = gr.Button(UI["fr"]["btn_san"], elem_classes="btn-san")
                btn_ups = gr.Button(UI["fr"]["btn_ups"], elem_classes="btn-ups")
            with gr.Row(visible=False) as row_valid:
                btn_yes = gr.Button(UI["fr"]["btn_yes"], elem_classes="btn-ok")
                btn_no = gr.Button(UI["fr"]["btn_no"], elem_classes="btn-ko")
            with gr.Row():
                textbox = gr.Textbox(
                    placeholder="Posez votre question de maintenance… · Ask your maintenance question…",
                    show_label=False, scale=6, container=False,
                )
                send_btn = gr.Button("Envoyer · Send ➤", scale=1, elem_classes="btn-send")
            with gr.Row():
                chips = [gr.Button(text, size="sm", elem_classes="chip") for text in EXAMPLES]
        with gr.Column(scale=1, min_width=290):
            who_html = gr.HTML()
            gr.HTML(EQUIPMENTS)
            image = gr.Image(
                type="filepath", label="📷 Photo du panneau (optionnel)",
                sources=["upload"], height=160,
            )
            reset_btn = gr.Button("🧹 Nouvelle conversation", elem_classes="btn-ghost")
            with gr.Accordion("🎫 Tickets ouverts", open=False):
                tickets_md = gr.Markdown()
                refresh_btn = gr.Button("↻ Actualiser", size="sm", elem_classes="btn-ghost")
            with gr.Accordion("🔍 Trace du graphe", open=False):
                trace_box = gr.Textbox(lines=8, interactive=False, show_label=False)

    outs = [chatbot, session, trace_box, row_clar, row_valid, textbox, image,
            btn_san, btn_ups, btn_yes, btn_no]
    demo.load(user_card, None, who_html)
    demo.load(open_tickets_md, None, tickets_md)
    refresh_btn.click(open_tickets_md, None, tickets_md)
    textbox.submit(send, [textbox, image, chatbot, session], outs)
    send_btn.click(send, [textbox, image, chatbot, session], outs)
    reset_btn.click(reset, None, outs)
    for chip, text in zip(chips, EXAMPLES):
        chip.click(lambda t=text: t, None, textbox)
    for button, answer in (
        (btn_san, "SAN-LAB-2000"), (btn_ups, "UPS-LAB-3000"), (btn_yes, "oui"), (btn_no, "non"),
    ):
        button.click(make_choose(answer), [chatbot, session], outs)

# Le message de connexion est impose ici, pour que `app.py` seul comme `run_all.py`
# affichent la meme page, sans modifier run_all.py.
_original_launch = demo.launch


def _launch_with_login_page(*args, **kwargs):
    kwargs["auth_message"] = AUTH_MESSAGE
    return _original_launch(*args, **kwargs)


demo.launch = _launch_with_login_page

if __name__ == "__main__":
    launch_kwargs = {"theme": THEME, "css": CSS} if THEME_IN_LAUNCH else {}
    demo.launch(
        server_name="127.0.0.1",
        auth=check_login,
        auth_message="MaintiDoc · connexion requise",
        **launch_kwargs,
    )