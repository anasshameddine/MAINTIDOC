import re
import unicodedata

from maintidoc_anass.core.lang import detect_lang
from maintidoc_anass.orchestration.state import MaintiState

MAX_STEPS = 8
MAX_CLARIFICATIONS = 2
SAN, UPS = "SAN-LAB-2000", "UPS-LAB-3000"

KEYWORDS = {
    SAN: [r"\bsan\b", r"\bbaie\b", r"\bfabrics?\b", r"fibre channel", r"\bfc\b", r"\bhba\b",
          r"\bwwpn\b", r"\blun\b", r"\bvolumes?\b", r"controleurs?", r"\braid\b", r"zoning",
          r"multipath", r"chemins?", r"\bdisques?\b", r"\bb0[1-6]\b",
          # anglais
          r"storage", r"\barray\b", r"\bdisks?\b", r"\bdrives?\b", r"controllers?", r"\bpaths?\b"],
    UPS: [r"\bups\b", r"onduleur", r"batteries?", r"bypass", r"redresseur", r"autonomie",
          r"ventilat", r"capteurs?", r"\bt[12]\b", r"climatisation", r"secteur",
          r"\bmodules?\b", r"\bb[1-4]\b",
          # anglais
          r"inverter", r"rectifier", r"\bfans?\b", r"sensors?", r"temperature",
          r"air.?conditioning", r"\bmains\b", r"runtime", r"battery"],
}
HISTORY_RE = re.compile(
    r"antecedent|historique|deja eu|precedent|quels? incidents?|(?:which|what) incidents?"
    r"|history|previous|already had|happened before|past (?:failures?|incidents?|tickets?)"
)
INCIDENT_RE = re.compile(
    r"panne|en defaut|est en alarme|incident|ne fonctionne plus|hors service"
    r"|\bfault|failed|failure|\bis down\b|in alarm|not working|out of service|broken"
)

# « ticket » seul ne suffit pas (« Qui approuve un ticket ? ») : il faut une demande de creation
TICKET_RE = re.compile(
    r"\b(?:cree|ouvre|prepare|genere|fais|creer|ouvrir|preparer|faire|create|open|raise|make|file)"
    r"\b.{0,25}\btickets?\b"
)
TICKET_RULE_RE = re.compile(  # question sur les regles, pas une demande
    r"\b(?:qui|who|avant|before|assistant|maintidoc)\b|\b(?:faut-il|peut-on|does|must)\b"
)
# equipement nomme en toutes lettres : il l'emporte sur les composants cites a cote
NAMES = {SAN: r"\bsan\b|\bbaie\b|storage array", UPS: r"\bups\b|onduleur"}

CLARIFY_QUESTIONS = {
    "fr": "Quel equipement est concerne : SAN-LAB-2000 (baie de stockage) "
          "ou UPS-LAB-3000 (onduleur) ?",
    "en": "Which equipment is this about: SAN-LAB-2000 (storage array) "
          "or UPS-LAB-3000 (UPS)?",
}
CLARIFY_QUESTION = CLARIFY_QUESTIONS["fr"]  # compatibilite avec l'ancien code


def normalize(text: str) -> str:
    return unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()


def detect_equipment(text: str) -> str | None:
    t = normalize(text)
    if "san-lab" in t:
        return SAN
    if "ups-lab" in t:
        return UPS
    named = [eq for eq, pattern in NAMES.items() if re.search(pattern, t)]
    if len(named) == 1:
        return named[0]
    found = [eq for eq, pats in KEYWORDS.items() if any(re.search(p, t) for p in pats)]
    return found[0] if len(found) == 1 else None  # aucun ou les deux : ambigu


def detect_intent(text: str) -> str:
    t = normalize(text)
    if HISTORY_RE.search(t):
        return "history"
    if INCIDENT_RE.search(t) or (TICKET_RE.search(t) and not TICKET_RULE_RE.search(t)):
        return "incident"
    return "question"


def supervisor(state: MaintiState) -> dict:
    steps = state.get("steps", 0) + 1
    lang = state.get("lang") or detect_lang(state["question"])
    intent = state.get("intent") or detect_intent(state["question"])
    equipment = state.get("equipment") or detect_equipment(state["question"])
    update: dict = {"steps": steps, "intent": intent, "equipment": equipment, "lang": lang}

    if steps > MAX_STEPS:
        nxt = "final"
    elif equipment is None:
        if state.get("clarifications", 0) >= MAX_CLARIFICATIONS:
            nxt = "final"
        else:
            nxt = "clarification"
            update["clarification"] = CLARIFY_QUESTIONS[lang]
    elif intent != "history" and state.get("doc_answer") is None:
        nxt = "documentation"
    elif intent in ("incident", "history") and state.get("history") is None:
        nxt = "maintenance"
    elif state.get("ticket_draft") and state.get("approved") is None:
        nxt = "validation"
    elif state.get("approved") and not state.get("ticket_id") and not state.get("ticket_error"):
        nxt = "creation"
    else:
        nxt = "final"

    update["next"] = nxt
    update["trace"] = [f"superviseur (etape {steps}, {lang}) -> {nxt}"]
    return update