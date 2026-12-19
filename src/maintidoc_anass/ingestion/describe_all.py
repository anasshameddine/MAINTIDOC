import json
from pathlib import Path

from maintidoc_anass.ingestion.build_elements import build_figure_elements
from maintidoc_anass.ingestion.describe import describe_figure
from maintidoc_anass.core.schema import DOCUMENTS

OUT = Path("data/processed/descriptions.json")

if __name__ == "__main__":
    descriptions = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for key in DOCUMENTS:
        figs = build_figure_elements(
            key, Path("data/processed") / key.lower() / "figures.json"
        )
        for fig in figs:
            if fig.element_id in descriptions:
                continue
            descriptions[fig.element_id] = describe_figure(Path(fig.image_file), fig.content)
            OUT.write_text(
                json.dumps(descriptions, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"{fig.element_id} ({fig.label}) ok")
    print(len(descriptions), "descriptions")
    