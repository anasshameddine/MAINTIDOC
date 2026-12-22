"""Reconnaissance vocale locale (faster-whisper, CPU) : audio -> texte, francais ou anglais.

La langue est choisie entre fr et en seulement, par un petit modele (base), puis le modele
principal (small) transcrit dans cette langue : pas de bascule hasardeuse vers une autre langue.

Reglages (.env, facultatifs) :
  MAINTIDOC_STT_LANG=auto|fr|en       (defaut : auto)
  MAINTIDOC_STT_MODEL=small|base      modele de transcription
  MAINTIDOC_STT_DETECT_MODEL=base     modele de detection de la langue
  MAINTIDOC_STT_THREADS=4             coeurs du processeur utilises
"""
import maintidoc_anass.core.hf_compat  # noqa: F401

import os
from pathlib import Path

import av
import numpy as np

MODEL_SIZE = os.environ.get("MAINTIDOC_STT_MODEL", "small")
DETECT_MODEL = os.environ.get("MAINTIDOC_STT_DETECT_MODEL", "base")
STT_LANG = os.environ.get("MAINTIDOC_STT_LANG", "auto")
THREADS = int(os.environ.get("MAINTIDOC_STT_THREADS", max(4, (os.cpu_count() or 8) // 2)))
# vocabulaire du domaine : aide le modele a bien ecrire les codes
DOMAIN_PROMPTS = {
    "fr": (
        "Maintenance. SAN-LAB-2000, UPS-LAB-3000, baie de stockage, onduleur, bypass, "
        "disque B03, batterie B2, code AL-01, AL-03, WWPN, LUN, multipath, Fibre Channel."
    ),
    "en": (
        "Maintenance. SAN-LAB-2000, UPS-LAB-3000, storage array, UPS, bypass, "
        "disk B03, battery B2, alarm AL-01, AL-03, WWPN, LUN, multipath, Fibre Channel."
    ),
}
_models: dict[str, object] = {}


def _load(size: str):
    if size not in _models:
        from faster_whisper import WhisperModel

        _models[size] = WhisperModel(size, device="cpu", compute_type="int8", cpu_threads=THREADS)
    return _models[size]


def warm_up() -> None:
    """Charge les deux modeles (utilise par le serveur d'appel pendant l'accueil)."""
    _load(MODEL_SIZE)
    if STT_LANG not in ("fr", "en"):
        _load(DETECT_MODEL)


def decode(path: str | Path) -> np.ndarray:
    """Decode n'importe quel audio (wav, ogg, webm, mp3...) en float32 mono 16 kHz."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks: list[np.ndarray] = []

    def collect(result) -> None:
        frames = result if isinstance(result, list) else [result]
        for frame in frames:
            if frame is not None:
                chunks.append(frame.to_ndarray().reshape(-1))

    with av.open(str(path)) as container:
        stream = container.streams.audio[0]
        for frame in container.decode(stream):
            collect(resampler.resample(frame))
        collect(resampler.resample(None))  # vide le tampon
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def pick_language(audio: np.ndarray) -> str:
    """Choisit 'fr' ou 'en' (jamais une autre langue) avec le petit modele de detection."""
    if STT_LANG in ("fr", "en"):
        return STT_LANG
    try:
        result = _load(DETECT_MODEL).detect_language(audio)
        probs = dict(result[2]) if len(result) > 2 and result[2] else {result[0]: result[1]}
        return "en" if probs.get("en", 0.0) > probs.get("fr", 0.0) else "fr"
    except Exception:
        return "fr"


HOTWORDS = {
    "fr": "SAN, UPS, onduleur, baie de stockage, AL-01, AL-02, B03, DIAG-FC-01, escalade",
    "en": "SAN, UPS, storage array, alarm, AL-01, AL-02, B03, DIAG-FC-01, escalation",
}


def transcribe_full(audio_path: str | Path, beam_size: int = 2) -> tuple[str, str]:
    """Renvoie (texte, langue) ; la langue est 'fr' ou 'en'."""
    import inspect

    audio = decode(audio_path)
    if audio.size < 1600:  # moins de 0,1 s : rien a transcrire
        return "", "fr"
    lang = pick_language(audio)
    model = _load(MODEL_SIZE)
    extra = {}
    if "hotwords" in inspect.signature(model.transcribe).parameters:  # versions recentes
        extra["hotwords"] = HOTWORDS[lang]
    segments, _ = model.transcribe(
        audio, language=lang, beam_size=beam_size, vad_filter=True,
        initial_prompt=DOMAIN_PROMPTS[lang], **extra,
    )
    return " ".join(segment.text.strip() for segment in segments).strip(), lang

def transcribe(audio_path: str | Path) -> str:
    """Transcrit un fichier audio en texte (francais ou anglais, detecte automatiquement)."""
    return transcribe_full(audio_path)[0]


if __name__ == "__main__":
    import sys
    import time

    path = sys.argv[1] if len(sys.argv) > 1 else "data/test_voix.wav"
    start = time.time()
    text, lang = transcribe_full(path)
    print(f"{time.time() - start:.1f} s [{lang}] -> {text}")