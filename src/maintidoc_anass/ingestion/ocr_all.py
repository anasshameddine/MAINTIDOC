import json
from pathlib import Path

from rapidocr import RapidOCR

OUT = Path("data/processed/ocr.json")
MIN_SCORE = 0.6

if __name__ == "__main__":
    engine = RapidOCR()
    result = {}
    for png in sorted(Path("data/processed").glob("*/*.png")):
        if "_p1_" in png.name:  # couvertures : pas de figure
            continue
        out = engine(str(png))
        texts = [
            t for t, s in zip(out.txts or [], out.scores or []) if s >= MIN_SCORE
        ]
        result[png.name] = " | ".join(texts)
        print(png.name, len(texts), "textes")
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(result)} figures -> {OUT}")