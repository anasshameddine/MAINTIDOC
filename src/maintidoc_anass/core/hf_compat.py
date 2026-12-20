"""Contournements Windows : evitent des plantages natifs.

- logging : plantage quand huggingface_hub ecrit un avertissement pendant un telechargement.
- telemetrie : les threads d'analytics (Gradio, huggingface_hub) creent des contextes SSL
  en parallele ; on la desactive.
"""

import logging
import os

logging.logAsyncioTasks = False
logging.logMultiprocessing = False
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
