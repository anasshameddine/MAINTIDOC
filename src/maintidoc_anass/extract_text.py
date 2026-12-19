from pathlib import Path
import sys

import pymupdf


def extract_pages(pdf_path: Path) -> list[dict]:
    """Renvoie une liste de dictionnaires, un par page : numéro et texte brut."""
    doc = pymupdf.open(pdf_path)
    pages = []
    for number, page in enumerate(doc, start=1):
        pages.append({"page": number, "text": page.get_text("text")})
    doc.close()
    return pages


if __name__ == "__main__":
    pdf = Path(sys.argv[1])
    for item in extract_pages(pdf):
        print(f"--- page {item['page']} ({len(item['text'])} caractères) ---")
        print(item["text"][:200])