import json
import re
import sys
from pathlib import Path

import pymupdf

FIG_RE = re.compile(r"^(FIG-\d+)\s*:")


def extract_figures(pdf_path: Path, out_dir: Path) -> list[dict]:
    """Sauvegarde chaque image du PDF et la relie à sa légende FIG-xx."""
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(pdf_path)
    figures = []
    for number, page in enumerate(doc, start=1):
        # Légendes de la page : lignes "FIG-xx :" (+ ligne suivante si la phrase continue)
        legends = {}
        lines = [" ".join(l.split()) for l in page.get_text("text").splitlines()]
        for i, line in enumerate(lines):
            match = FIG_RE.match(line)
            if match:
                text = line
                if not text.endswith(".") and i + 1 < len(lines):
                    text += " " + lines[i + 1]
                legends[match.group(1)] = text

        for img_index, img in enumerate(page.get_images(full=True), start=1):
            xref = img[0]
            info = doc.extract_image(xref)
            filename = f"{pdf_path.stem}_p{number}_img{img_index}.{info['ext']}"
            (out_dir / filename).write_bytes(info["image"])

            # Appariement sûr seulement s'il y a une image et une légende sur la page
            figure_id, legend = None, None
            if len(legends) == 1 and len(page.get_images()) == 1:
                figure_id, legend = next(iter(legends.items()))

            figures.append(
                {
                    "page": number,
                    "figure_id": figure_id,
                    "legend": legend,
                    "file": filename,
                    "width": info["width"],
                    "height": info["height"],
                }
            )
    doc.close()
    (out_dir / "figures.json").write_text(
        json.dumps(figures, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return figures


if __name__ == "__main__":
    items = extract_figures(Path(sys.argv[1]), Path(sys.argv[2]))
    for f in items:
        print(f"p{f['page']} | {f['figure_id']} | {f['width']}x{f['height']} | {f['file']}")
        print(f"     {f['legend']}")
    print(f"\nTotal : {len(items)} images")        