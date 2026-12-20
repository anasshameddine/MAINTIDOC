import json
import re
import sys
from pathlib import Path

import pymupdf

from maintidoc_anass.core.schema import DOCUMENTS, Element, make_element_id

EVAL_HEADERS = ("Source attendue", "Comportement attendu")
ALARM_TAB_RE = re.compile(r"ALARM-TAB-\d+")

DESCRIPTIONS = Path("data/processed/descriptions.json")
OCR = Path("data/processed/ocr.json")


def clean_description(text: str) -> str:
    """Retire le markdown et la rubrique LIAISONS (peu fiable avec un VLM 3B)."""
    text = text.replace("**", "")
    text = re.sub(r"(?s)LIAISONS\s*:?.*?(?=TEXTE LIBRE)", "", text)
    return " ".join(text.split())


def build_table_elements(key: str, pdf_path: Path) -> list[Element]:
    info = DOCUMENTS[key]
    doc = pymupdf.open(pdf_path)
    elements = []
    for number, page in enumerate(doc, start=1):
        page_text = page.get_text("text")
        counter = 0
        for table in page.find_tables().tables:
            rows = table.extract()
            if len(rows) < 2:
                continue
            header = [(c or "").replace("\n", " ").strip() for c in rows[0]]
            if any(h in EVAL_HEADERS for h in header):
                continue  # questions de test : pas dans l'index
            for row in rows[1:]:
                cells = [(c or "").replace("\n", " ").strip() for c in row]
                data = dict(zip(header, cells))
                label = None
                if header[0] == "Code":
                    match = ALARM_TAB_RE.search(page_text)
                    label = match.group(0) if match else None
                elif header[0] == "Ticket":
                    label = data["Ticket"]
                counter += 1
                elements.append(
                    Element(
                        element_id=make_element_id(info.document_id, number, "row", counter),
                        document_id=info.document_id,
                        revision=info.revision,
                        equipment_id=info.equipment_id,
                        page=number,
                        element_type="table_row",
                        label=label,
                        content=" | ".join(f"{k}: {v}" for k, v in data.items()),
                        access_groups=info.access_groups,
                    )
                )
    doc.close()
    return elements


def build_figure_elements(key: str, figures_json: Path) -> list[Element]:
    info = DOCUMENTS[key]
    figures = json.loads(figures_json.read_text(encoding="utf-8"))
    descriptions = (
        json.loads(DESCRIPTIONS.read_text(encoding="utf-8")) if DESCRIPTIONS.exists() else {}
    )
    ocr = json.loads(OCR.read_text(encoding="utf-8")) if OCR.exists() else {}
    elements = []
    for fig in figures:
        if fig["figure_id"] is None:
            continue  # image de couverture : on ignore
        element_id = make_element_id(info.document_id, fig["page"], "fig", 1)
        content = fig["legend"]
        ocr_text = ocr.get(Path(fig["file"]).name)
        if ocr_text:
            content += " | Texte lu (OCR) : " + ocr_text
        if element_id in descriptions:
            content += " | Description automatique (VLM, non verifiee) : " + clean_description(
                descriptions[element_id]
            )
        elements.append(
            Element(
                element_id=element_id,
                document_id=info.document_id,
                revision=info.revision,
                equipment_id=info.equipment_id,
                page=fig["page"],
                element_type="figure",
                label=fig["figure_id"],
                content=content,
                image_file=(figures_json.parent / fig["file"]).as_posix(),
                access_groups=info.access_groups,
            )
        )
    return elements


if __name__ == "__main__":
    key = sys.argv[1]
    info = DOCUMENTS[key]
    rows = build_table_elements(key, Path("data/raw") / info.source_file)
    figs = build_figure_elements(key, Path("data/processed") / key.lower() / "figures.json")
    print(f"{key} : {len(rows)} lignes de tableau, {len(figs)} figures")
    print("labels :", sorted({e.label for e in rows + figs if e.label}))
    print("exemple alarme :", next(e.content for e in rows if e.content.startswith("Code: AL-01")))
    print("exemple figure :", figs[0].element_id, "|", figs[0].image_file)