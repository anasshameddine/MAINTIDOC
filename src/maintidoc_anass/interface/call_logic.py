"""Petites regles de comprehension pour l'appel vocal (pas de LLM, donc instantane)."""
import difflib
import re
import unicodedata

from maintidoc_anass.orchestration.supervisor import SAN, UPS, detect_equipment, detect_intent

SUBJECT_RE = re.compile(
    r"\b(AL-?\d{1,2}|B0?\d{1,2}|T[12]|DIAG-[A-Z]{2}-\d{2}|ESC-\d{2})\b", re.IGNORECASE
)

CLARIFY_SPOKEN = {
    "fr": "C'est pour le SAN, le système de stockage, ou pour l'UPS, l'onduleur ?",
    "en": "Is it for the SAN, the storage system, or for the UPS, the power backup?",
}
ASK_QUESTION = {
    "fr": "Je n'ai pas bien saisi votre demande. Quelle est votre question de maintenance ?",
    "en": "I didn't quite catch that. What is your maintenance question?",
}
NOTHING_TO_REPEAT = {
    "fr": "Je n'ai encore rien dit à répéter.",
    "en": "I haven't said anything to repeat yet.",
}
EQ_NAME = {
    "fr": {SAN: "le SAN", UPS: "l'UPS"},
    "en": {SAN: "the SAN", UPS: "the UPS"},
}
STAY = {
    "fr": "Je reste sur {n}.",
    "en": "I'm staying on {n}.",
}

# Mots qui ne forment pas une question a eux seuls
FILLERS = {
    "d'accord", "daccord", "accord", "ok", "okay", "oui", "non", "yes", "no", "et", "euh", "heu",
    "hum", "hmm", "uh", "um", "alors", "bon", "ben", "merci", "thanks", "thank", "you", "so", "and",
    "well", "right", "yeah", "bien", "voila", "voilà", "super", "parfait", "great", "good", "fine",
    "sure", "ah", "oh", "hello", "bonjour", "salut", "hi", "please", "s'il", "vous", "plait", "plaît",
}


def _plain(text: str) -> str:
    return unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", _plain(text).replace("’", "'"))


def fix_equipment_words(text: str) -> str:
    """Corrige les erreurs de transcription frequentes : 'SAM', 'SAND' -> SAN."""
    return re.sub(r"\b(sam|sand|sann)\b", "SAN", text, flags=re.IGNORECASE)


def looks_like_question(text: str) -> bool:
    """Faux pour 'D'accord. Et euh...', 'Merci', 'Okay okay' : pas de recherche dans ce cas."""
    if detect_equipment(text) is not None or SUBJECT_RE.search(text) or detect_intent(text) != "question":
        return True
    tokens = [t.strip("'-") for t in re.findall(r"[\w'’-]+", text.lower().replace("’", "'"))]
    useful = [t for t in tokens if t and t not in FILLERS]
    return len(useful) >= 3


def equipment_from_speech(text: str) -> str | None:
    """Reponse a 'SAN ou onduleur ?', tolerante aux erreurs de transcription (SAN -> 'son', 'a sign')."""
    found = detect_equipment(fix_equipment_words(text))
    if found:
        return found
    t = _plain(text)
    if re.search(r"\b(san|son|sound|sun|sans|sin|sign|assign|sane|sine|stockage|storage)\b", t):
        return SAN
    if re.search(r"\b(ups|up s|onduleur|inverter|apps|ops|oops)\b", t):
        return UPS
    return None


def is_repeat(text: str) -> bool:
    return re.search(r"\b(repet\w*|repeat|again|pardon|say that)\b", _plain(text)) is not None


def is_echo(text: str, recent_phrases: list[str]) -> bool:
    """Vrai si la transcription est la voix de MaintiDoc captee par le micro."""
    mine = _words(text)
    if not mine:
        return True
    mine_text = " ".join(mine)
    for phrase in recent_phrases:
        theirs = _words(phrase)
        if not theirs:
            continue
        theirs_text = " ".join(theirs)
        if difflib.SequenceMatcher(None, mine_text, theirs_text).ratio() >= 0.8:
            return True
        if len(mine) >= 3 and mine_text in theirs_text:  # morceau d'une de ses phrases
            return True
        if len(theirs) <= 3 and set(mine) <= set(theirs):  # "Okay okay okay" pour "Okay."
            return True
    return False