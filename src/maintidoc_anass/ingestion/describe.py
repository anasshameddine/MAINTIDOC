import sys
import time
from pathlib import Path

import ollama

from maintidoc_anass.ingestion.build_elements import build_figure_elements

VLM = "qwen2.5vl:3b"
PROMPT = (
    "Tu transcris un schema technique extrait d'un manuel de maintenance.\n"
    "Legende : {legend}\n"
    "Reponds avec exactement ces trois rubriques :\n"
    "ELEMENTS : une ligne par boite, voyant ou case, au format 'titre / sous-texte'.\n"
    "LIAISONS : une ligne par fleche, au format 'source -> destination' "
    "(ecris 'aucune' s'il n'y en a pas).\n"
    "TEXTE LIBRE : tout texte situe hors des boites.\n"
    "Recopie chaque texte exactement tel qu'il est ecrit, sans corriger ni traduire. "
    "Ne mentionne rien qui ne soit pas visible sur l'image."
)


def describe_figure(image_path: Path, legend: str) -> str:
    response = ollama.chat(
        model=VLM,
        messages=[
            {
                "role": "user",
                "content": PROMPT.format(legend=legend),
                "images": [str(image_path)],
            }
        ],
        options={"temperature": 0, "num_ctx": 4096},
    )
    return response["message"]["content"]


if __name__ == "__main__":
    label = sys.argv[1] if len(sys.argv) > 1 else "FIG-02"
    figs = build_figure_elements("SAN", Path("data/processed/san/figures.json"))
    fig = next(f for f in figs if f.label == label)
    print(f"{label} | {fig.content}\n")
    start = time.time()
    text = describe_figure(Path(fig.image_file), fig.content)
    print(f"({time.time() - start:.0f} s)\n{text}")