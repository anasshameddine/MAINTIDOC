import os
from pathlib import Path

from qdrant_client import QdrantClient, models

STORAGE = Path("qdrant_storage")
TEXT_COLLECTION = "maintidoc_text"
TEXT_DIM = 1024  # taille des vecteurs de bge-m3
IMAGE_COLLECTION = "maintidoc_image"
IMAGE_DIM = 512  # taille des vecteurs de CLIP ViT-B/32


def get_client() -> QdrantClient:
    """Serveur Qdrant si QDRANT_URL est defini (Docker Compose), sinon base locale dans un dossier."""
    url = os.environ.get("QDRANT_URL")
    if url:
        return QdrantClient(url=url, timeout=30)
    return QdrantClient(path=str(STORAGE))


def ensure_text_collection(client: QdrantClient) -> None:
    if not client.collection_exists(TEXT_COLLECTION):
        client.create_collection(
            collection_name=TEXT_COLLECTION,
            vectors_config=models.VectorParams(
                size=TEXT_DIM, distance=models.Distance.COSINE
            ),
        )


def equipment_filter(equipment_id: str) -> models.Filter:
    return models.Filter(
        must=[
            models.FieldCondition(
                key="equipment_id", match=models.MatchValue(value=equipment_id)
            )
        ]
    )


if __name__ == "__main__":
    client = get_client()
    ensure_text_collection(client)

    vec = [1.0] + [0.0] * (TEXT_DIM - 1)
    client.upsert(
        TEXT_COLLECTION,
        points=[
            models.PointStruct(
                id=1, vector=vec, payload={"equipment_id": "SAN-LAB-2000", "label": "test"}
            )
        ],
    )

    for eq in ("UPS-LAB-3000", "SAN-LAB-2000"):
        hits = client.query_points(
            TEXT_COLLECTION, query=vec, limit=3, query_filter=equipment_filter(eq)
        ).points
        print(f"filtre {eq} -> {len(hits)} resultat(s)")

    client.delete(TEXT_COLLECTION, points_selector=models.PointIdsList(points=[1]))
    client.close()