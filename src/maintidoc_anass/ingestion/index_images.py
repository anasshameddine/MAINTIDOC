from pathlib import Path

from qdrant_client import models

from maintidoc_anass.ingestion.build_elements import build_figure_elements
from maintidoc_anass.core.clip_embed import embed_images, embed_queries
from maintidoc_anass.ingestion.index_text import point_id
from maintidoc_anass.core.schema import DOCUMENTS
from maintidoc_anass.core.store import equipment_filter, get_client

IMAGE_COLLECTION = "maintidoc_image"
IMAGE_DIM = 512  # taille des vecteurs de CLIP ViT-B/32


def ensure_image_collection(client) -> None:
    if not client.collection_exists(IMAGE_COLLECTION):
        client.create_collection(
            IMAGE_COLLECTION,
            vectors_config=models.VectorParams(
                size=IMAGE_DIM, distance=models.Distance.COSINE
            ),
        )


def show(client, vec, title: str, equipment: str | None) -> None:
    flt = equipment_filter(equipment) if equipment else None
    hits = client.query_points(
        IMAGE_COLLECTION, query=vec, limit=4, query_filter=flt
    ).points
    print(f"\n{title}")
    for h in hits:
        p = h.payload
        print(f"  {h.score:.3f} | {p['document_id']} | {p['label']} | p{p['page']}")


if __name__ == "__main__":
    client = get_client()
    ensure_image_collection(client)

    all_figs = []
    for key in DOCUMENTS:
        figs = build_figure_elements(
            key, Path("data/processed") / key.lower() / "figures.json"
        )
        vectors = embed_images([Path(f.image_file) for f in figs])
        client.upsert(
            IMAGE_COLLECTION,
            points=[
                models.PointStruct(
                    id=point_id(f.element_id), vector=v, payload=f.model_dump()
                )
                for f, v in zip(figs, vectors)
            ],
        )
        print(f"{key} : {len(figs)} figures indexees")
        all_figs += list(zip(figs, vectors))
    print("total en base :", client.count(IMAGE_COLLECTION).count)

    # Test 1 : question en français, limitée au SAN
    qvec = embed_queries(["voyants et codes d'alarme"])[0]
    show(client, qvec, "texte -> image, filtre SAN", "SAN-LAB-2000")

    # Test 2 : image -> image, sans filtre (FIG-04 du SAN contre tout)
    fig04 = next(
        v for f, v in all_figs if f.document_id == "SAN-MAN-001" and f.label == "FIG-04"
    )
    show(client, fig04, "image FIG-04 du SAN -> toutes les images", None)
    client.close()