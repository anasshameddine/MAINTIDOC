"""Detection simple fr/en (sans dependance) : on compte les mots-outils de chaque langue."""
import re
import unicodedata

FR_WORDS = {
    "le", "la", "les", "un", "une", "des", "du", "de", "et", "est", "sont", "que", "qui",
    "quoi", "comment", "pourquoi", "quel", "quelle", "quels", "quelles", "dans", "sur",
    "pour", "avec", "sans", "mon", "ma", "mes", "ce", "cette", "ces", "il", "elle", "je",
    "tu", "nous", "vous", "ont", "pas", "ne", "se", "au", "aux", "ai", "faire", "dois",
    "alarme", "disque", "panne", "defaut", "baie", "onduleur", "bonjour", "merci", "oui",
    "non", "fait", "peut", "faut", "y", "a", "en", "ou",
}
EN_WORDS = {
    "the", "a", "an", "is", "are", "was", "were", "what", "which", "who", "how", "why",
    "when", "where", "does", "do", "did", "can", "could", "should", "my", "our", "your",
    "this", "that", "these", "those", "it", "i", "you", "we", "they", "have", "has", "had",
    "not", "no", "yes", "of", "to", "in", "on", "for", "with", "without", "and", "or",
    "alarm", "disk", "drive", "fault", "failure", "failed", "hello", "thanks", "please",
    "there", "any", "been", "about", "from", "after", "before", "need", "tell", "show",
}


def _tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z']+", text)


def detect_lang(text: str, default: str = "fr") -> str:
    """Renvoie 'fr' ou 'en'. En cas d'egalite (ex. 'SAN', 'B03'), on garde `default`."""
    words = _tokens(text)
    fr = sum(1 for w in words if w in FR_WORDS)
    en = sum(1 for w in words if w in EN_WORDS)
    if en > fr:
        return "en"
    if fr > en:
        return "fr"
    return default