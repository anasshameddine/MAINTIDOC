"""Contournement Windows / Python 3.13 : évite un plantage natif de logging
quand huggingface_hub écrit un avertissement pendant un téléchargement."""

import logging

logging.logAsyncioTasks = False
logging.logMultiprocessing = False
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)