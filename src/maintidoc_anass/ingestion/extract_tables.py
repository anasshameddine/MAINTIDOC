from pathlib import Path
import sys

import pymupdf


def extract_tables(pdf_path: Path) -> list[dict]:
    """Une entrée par ligne de tableau : page, numéro de tableau, ligne, colonnes nommées."""
    doc = pymupdf.open(pdf_path)
    results = []
    for number, page in enumerate(doc, start=1):
        for t_index, table in enumerate(page.find_tables().tables, start=1):
            rows = table.extract()
            if len(rows) < 2:
                continue
            header = [(c or "").replace("\n", " ").strip() for c in rows[0]]
            for r_index, row in enumerate(rows[1:], start=1):
                cells = [(c or "").replace("\n", " ").strip() for c in row]
                results.append(
                    {
                        "page": number,
                        "table": t_index,
                        "row": r_index,
                        "data": dict(zip(header, cells)),
                    }
                )
    doc.close()
    return results


if __name__ == "__main__":
    items = extract_tables(Path(sys.argv[1]))
    for it in items:
        print(f"p{it['page']} t{it['table']} l{it['row']} : {it['data']}")
    print(f"\nTotal : {len(items)} lignes")
    