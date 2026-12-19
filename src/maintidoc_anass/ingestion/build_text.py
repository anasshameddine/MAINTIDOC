import re
import sys
from pathlib import Path

import pymupdf

from maintidoc_anass.core.schema import DOCUMENTS, Element, make_element_id

HEADER_RE = re.compile(r"^Page \d+$")
LABEL_RE = re.compile(
    r"\b(?:DIAG-[A-Z]+-\d+|PROC-[A-Z]+-\d+|ALARM-TAB-\d+|DISC-\d+|THERM-\d+|BAT-\d+)\b"
)
MAX_GAP = 10.0  # écart vertical (points) en dessous duquel deux blocs sont le même paragraphe


def clean(text: str) -> str:
    return " ".join(text.split())


def page_paragraphs(page, document_id: str) -> list[str]:
    tables = [pymupdf.Rect(t.bbox) for t in page.find_tables().tables]
    paras = []  # chaque entrée : [texte, bas du dernier bloc]
    skip_next = False  # suite d'une légende FIG-xx coupée en deux blocs
    for block in page.get_text("blocks"):
        if block[6] != 0:  # 0 = texte, 1 = image
            continue
        rect = pymupdf.Rect(block[:4])
        if any(rect.intersects(t) for t in tables):
            continue
        text = clean(block[4])
        if not text or HEADER_RE.match(text) or text.startswith(f"{document_id} |"):
            continue
        if skip_next:
            skip_next = False
            continue
        if text.startswith("FIG-") and ":" in text[:8]:
            skip_next = not text.endswith(".")
            continue
        if paras and 0 <= block[1] - paras[-1][1] <= MAX_GAP:
            paras[-1][0] += " " + text
            paras[-1][1] = block[3]
        else:
            paras.append([text, block[3]])
    return [p[0] for p in paras]


def merge_paragraphs(paras: list[str]) -> list[str]:
    chunks, pending = [], []
    for text in paras:
        if text.lower().startswith(("reference", "référence")) and chunks:
            chunks[-1] += " " + text
            continue
        if len(text) < 80 and not text.endswith("."):
            pending.append(text)  # titre seul : collé au paragraphe suivant
            continue
        chunks.append(" ".join(pending + [text]))
        pending = []
    return chunks  # titres orphelins en fin de page : ignorés


def build_text_elements(key: str, pdf_path: Path) -> list[Element]:
    info = DOCUMENTS[key]
    doc = pymupdf.open(pdf_path)
    elements = []
    for number, page in enumerate(doc, start=1):
        if number == 1:
            continue  # couverture
        n = 0
        for content in merge_paragraphs(page_paragraphs(page, info.document_id)):
            if "document_id=" in content:
                continue  # consignes d'indexation : pas du contenu de maintenance
            n += 1
            match = LABEL_RE.search(content)
            elements.append(
                Element(
                    element_id=make_element_id(info.document_id, number, "txt", n),
                    document_id=info.document_id,
                    revision=info.revision,
                    equipment_id=info.equipment_id,
                    page=number,
                    element_type="text",
                    label=match.group(0) if match else None,
                    content=content,
                    access_groups=info.access_groups,
                )
            )
    doc.close()
    return elements


if __name__ == "__main__":
    key = sys.argv[1]
    info = DOCUMENTS[key]
    items = build_text_elements(key, Path("data/raw") / info.source_file)
    for e in items:
        print(f"p{e.page} | {e.label} | {len(e.content)} car. | {e.content[:60]} ... {e.content[-40:]}")
    print(f"\n{key} : {len(items)} morceaux de texte")