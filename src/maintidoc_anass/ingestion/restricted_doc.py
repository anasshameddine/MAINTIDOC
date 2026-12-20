from uuid import NAMESPACE_URL, uuid5

from qdrant_client import models

from maintidoc_anass.core.access import build_filter
from maintidoc_anass.core.embed import embed_texts
from maintidoc_anass.core.schema import Element
from maintidoc_anass.core.store import TEXT_COLLECTION, get_client

DOCUMENT_ID = "SAN-RESP-001"
REVISION = "1.0"
EQUIPMENT = "SAN-LAB-2000"
GROUPS = ["responsable"]

SECTIONS = [
    ("ESC-01", 1,
     "Procedure ESC-01 : escalade d'une alerte critique (document fictif du simulateur). "
     "En cas d'alarme AL-03 ou de perte des deux chemins FC, le responsable informe "
     "l'astreinte constructeur dans les 30 minutes et ouvre un ticket de priorite P1. "
     "Le technicien ne contacte pas le constructeur directement."),
    ("ESC-02", 1,
     "Procedure ESC-02 : decision de failover ou de remplacement de controleur. "
     "Seul le responsable peut valider un failover, un remplacement de controleur ou "
     "une intervention sur un volume de production, apres verification des journaux "
     "et accord ecrit. L'assistant ne declenche jamais ces actions."),
    ("ESC-03", 2,
     "Seuils de decision ESC-03 (valeurs conventionnelles du simulateur) : un disque en "
     "defaut donne un remplacement planifie ; deux disques en defaut dans le meme groupe "
     "RAID donnent une escalade immediate ; une alarme AL-01 persistante plus de 2 heures "
     "est escaladee au responsable."),
]


def build_elements() -> list[Element]:
    counters: dict[int, int] = {}
    elements = []
    for label, page, content in SECTIONS:
        counters[page] = counters.get(page, 0) + 1
        elements.append(
            Element(
                element_id=f"{DOCUMENT_ID}_p{page}_txt{counters[page]}",
                document_id=DOCUMENT_ID,
                revision=REVISION,
                equipment_id=EQUIPMENT,
                page=page,
                element_type="text",
                label=label,
                content=content,
                image_file=None,
                access_groups=GROUPS,
            )
        )
    return elements


if __name__ == "__main__":
    client = get_client()
    elements = build_elements()
    vectors = embed_texts([f"{e.equipment_id} - {e.content}" for e in elements])
    client.upsert(
        TEXT_COLLECTION,
        points=[
            models.PointStruct(
                id=str(uuid5(NAMESPACE_URL, e.element_id)),
                vector=v,
                payload=e.model_dump(),
            )
            for e, v in zip(elements, vectors)
        ],
    )
    print(f"{len(elements)} elements restreints indexes ({DOCUMENT_ID})\n")

    query = "Quand faut-il escalader une alerte critique ?"
    qvec = embed_texts([query])[0]
    for groups in (["technicien"], ["responsable"]):
        visible = client.count(TEXT_COLLECTION, count_filter=build_filter(groups), exact=True).count
        points = client.query_points(
            TEXT_COLLECTION, query=qvec, limit=3, with_payload=True,
            query_filter=build_filter(groups, EQUIPMENT),
        ).points
        print(f"{groups[0]} : {visible} points visibles")
        for p in points:
            print(f"  {p.score:.3f} | {p.payload['document_id']} | {p.payload['label']}")
    try:
        build_filter([])
    except PermissionError as e:
        print("\nsans groupe :", e)
    client.close()