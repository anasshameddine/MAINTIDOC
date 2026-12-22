"""Synthese vocale : edge-tts (voix neuronales, internet) avec repli sur Piper (local).

Une voix par langue (edge-tts ne permet pas de choisir la langue dans une voix multilingue).
Reglages (.env, facultatifs) :
  MAINTIDOC_TTS=edge|piper             moteur (defaut : edge)
  MAINTIDOC_TTS_VOICE=fr-FR-...        voix francaise
  MAINTIDOC_TTS_VOICE_EN=en-US-...     voix anglaise
  MAINTIDOC_TTS_RATE=+8%               vitesse
"""
import asyncio
import io
import logging
import os
import re
import wave
from pathlib import Path

import av

from maintidoc_anass.core.lang import detect_lang

log = logging.getLogger("maintidoc.voice")

ENGINE = os.environ.get("MAINTIDOC_TTS", "edge")
EDGE_VOICES = {
    "fr": os.environ.get("MAINTIDOC_TTS_VOICE", "fr-FR-RemyMultilingualNeural"),
    "en": os.environ.get("MAINTIDOC_TTS_VOICE_EN", "en-US-BrianMultilingualNeural"),
}
EDGE_RATE = os.environ.get("MAINTIDOC_TTS_RATE", "+8%")
PIPER_PATH = Path("data/voices/fr_FR-siwis-medium.onnx")
SAMPLE_VOICES = {
    "fr": [
        "fr-FR-VivienneMultilingualNeural",
        "fr-FR-RemyMultilingualNeural",
        "fr-FR-DeniseNeural",
        "fr-FR-HenriNeural",
        "fr-FR-EloiseNeural",
    ],
    "en": [
        "en-US-AndrewMultilingualNeural",
        "en-US-BrianMultilingualNeural",
        "en-US-GuyNeural",
        "en-GB-RyanNeural",
        "en-US-AvaMultilingualNeural",
    ],
}
SAMPLE_TEXTS = {
    "fr": ("Bonjour, ici MaintiDoc. Le disque B03 est en pré-alerte, code AL-01. "
           "Vérifiez son identifiant physique, puis contactez le responsable SAN. "
           "Je prépare le ticket pour vous."),
    "en": ("Hello, this is MaintiDoc. Disk B03 is in pre-alert, code AL-01. "
           "Check its physical identifier, then contact the SAN manager. "
           "I am preparing the ticket for you."),
}
DIGITS = {"0": "zéro", "1": "un", "2": "deux", "3": "trois", "4": "quatre",
          "5": "cinq", "6": "six", "7": "sept", "8": "huit", "9": "neuf"}
DIGITS_EN = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
             "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}
CODE_RE = re.compile(r"\b([A-Z]{1,4})-?(0\d)\b")  # AL-01, B03 -> "A L zéro un", "B zéro trois"
_piper = None


def _say_code(match: re.Match, lang: str = "fr") -> str:
    letters = " ".join(match.group(1))
    digits = DIGITS_EN if lang == "en" else DIGITS
    return f"{letters} {digits['0']} {digits[match.group(2)[1]]}"


def speakable(text: str, lang: str | None = None) -> str:
    """Nettoie le texte pour l'oral : pas d'ids, d'emojis ni de liste de sources."""
    text = text.replace("|", ". ")   # separateurs de tableau : une pause, pas un caractere lu
    text = re.sub(r"\[[^\]]*\]", "", text)                 # [SAN-LAB-2000]
    lang = lang or detect_lang(text)
    text = CODE_RE.sub(lambda m: _say_code(m, lang), text)
    text = re.sub(r"[^\w\s.,;:!?'’-]", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def _edge(text: str, voice: str) -> bytes:
    import edge_tts

    async def run() -> bytes:
        chunks = []
        async for chunk in edge_tts.Communicate(text, voice, rate=EDGE_RATE).stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        return b"".join(chunks)

    data = asyncio.run(run())  # appele dans un thread sans boucle d'evenements
    if not data:
        raise RuntimeError("edge-tts : audio vide")
    return data  # MP3


def _piper_voice():
    global _piper
    if _piper is None:
        try:
            from piper_tts import PiperVoice
        except ImportError:  # anciennes versions
            from piper import PiperVoice
        _piper = PiperVoice.load(str(PIPER_PATH))
    return _piper


def _piper_wav(text: str) -> bytes:
    voice = _piper_voice()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        if hasattr(voice, "synthesize_wav"):
            voice.synthesize_wav(text, wav)
        else:  # anciennes versions de piper-tts
            voice.synthesize(text, wav)
    return buffer.getvalue()


def synthesize(text: str, lang: str | None = None) -> bytes:
    """Renvoie de l'audio (MP3 avec edge, WAV avec Piper). to_ogg_opus accepte les deux.

    La voix suit la langue (imposee, sinon detectee). Le repli Piper est francais seulement.
    """
    lang = lang or detect_lang(text)
    clean = speakable(text, lang)
    if ENGINE == "edge":
        try:
            return _edge(clean, EDGE_VOICES[lang])
        except Exception as error:
            log.warning("edge-tts indisponible (%s) : repli sur Piper", error)
    return _piper_wav(clean)


def to_ogg_opus(audio_bytes: bytes) -> bytes:
    """Convertit un audio (MP3/WAV) en OGG/Opus mono 48 kHz, format vocal de Telegram."""
    source = av.open(io.BytesIO(audio_bytes))
    output = io.BytesIO()
    target = av.open(output, mode="w", format="ogg")
    stream = target.add_stream("libopus", rate=48000)
    try:
        stream.cctx.layout = "mono"
    except AttributeError:  # anciennes versions de PyAV
        stream.codec_context.layout = "mono"
    for frame in source.decode(audio=0):
        for packet in stream.encode(frame):
            target.mux(packet)
    for packet in stream.encode(None):  # vide l'encodeur
        target.mux(packet)
    target.close()
    source.close()
    return output.getvalue()


if __name__ == "__main__":
    import sys
    import time

    if "--samples" in sys.argv or "--samples-en" in sys.argv:  # un fichier par voix pour comparer
        lang = "en" if "--samples-en" in sys.argv else "fr"
        sample = SAMPLE_TEXTS[lang]
        for voice in SAMPLE_VOICES[lang]:
            start = time.time()
            path = Path(f"data/voix_{voice}.mp3")
            path.write_bytes(_edge(speakable(sample), voice))
            print(f"{voice} : {time.time() - start:.1f} s -> {path}")
    else:
        for lang in ("fr", "en"):
            start = time.time()
            audio = synthesize(SAMPLE_TEXTS[lang])
            ogg = to_ogg_opus(audio)
            Path(f"data/test_voix_{lang}.ogg").write_bytes(ogg)
            print(f"[{lang}] {len(audio) / 1024:.0f} Ko en {time.time() - start:.1f} s ; "
                  f"OGG {len(ogg) / 1024:.0f} Ko -> data/test_voix_{lang}.ogg")