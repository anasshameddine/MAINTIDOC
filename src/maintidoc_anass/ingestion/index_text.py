import uuid
from pathlib import Path

from qdrant_client import models

from maintidoc_anass.ingestion.build_elements import build_figure_elements, build_table_elements
from maintidoc_anass.ingestion.build_text import build_text_elements
from maintidoc_anass.core.embed import embed_texts
from maintidoc_anass.core.schema import DOCUMENTS, Element
from maintidoc_anass.core.store import (
    TEXT_COLLECTION,
    ensure_text_collection,
    equipment_filter,
    get_client,
)

BATCH = 16


def all_elements(key: str) -> list[Element]:
    info = DOCUMENTS[key]
    pdf = Path("data/raw") / info.source_file
    figs = Path("data/processed") / key.lower() / "figures.json"
    return (
        build_text_elements(key, pdf)
        + build_table_elements(key, pdf)
        + build_figure_elements(key, figs)
    )


def point_id(element_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, element_id))


def index_elements(client, elements: list[Element]) -> None:
    for i in range(0, len(elements), BATCH):
        batch = elements[i : i + BATCH]
        vectors = embed_texts([f"{e.equipment_id} - {e.content}" for e in batch])
        client.upsert(
            TEXT_COLLECTION,
            points=[
                models.PointStruct(
                    id=point_id(e.element_id), vector=v, payload=e.model_dump()
                )
                for e, v in zip(batch, vectors)
            ],
        )


if __name__ == "__main__":
    client = get_client()
    ensure_text_collection(client)
    for key in DOCUMENTS:
        elements = all_elements(key)
        index_elements(client, elements)
        print(f"{key} : {len(elements)} elements indexes")
    print("total en base :", client.count(TEXT_COLLECTION).count)

    # Vérification rapide : la même question, filtrée sur chaque équipement
    qvec = embed_texts(["Que signifie le code AL-01 ?"])[0]
    for equipment in ("SAN-LAB-2000", "UPS-LAB-3000"):
        hits = client.query_points(
            TEXT_COLLECTION, query=qvec, limit=3, query_filter=equipment_filter(equipment)
        ).points
        print(f"\n{equipment} :")
        for h in hits:
            p = h.payload
            print(f"  {h.score:.3f} | p{p['page']} | {p['label']} | {p['content'][:70]}")
    client.close()