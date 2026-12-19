import sys
from pathlib import Path

from maintidoc_anass.core.clip_embed import embed_images, embed_queries
from maintidoc_anass.core.store import IMAGE_COLLECTION, equipment_filter, get_client
from maintidoc_anass.retrieval.hit import Hit


def _search(client, vec, k: int, equipment: str | None) -> list[Hit]:
    flt = equipment_filter(equipment) if equipment else None
    points = client.query_points(
        IMAGE_COLLECTION, query=vec, limit=k, query_filter=flt
    ).points
    return [Hit.from_point(p) for p in points]


def search_image_by_text(client, query: str, k: int = 5, equipment: str | None = None) -> list[Hit]:
    return _search(client, embed_queries([query])[0], k, equipment)


def search_image_by_image(client, image_path: Path, k: int = 5, equipment: str | None = None) -> list[Hit]:
    return _search(client, embed_images([image_path])[0], k, equipment)


if __name__ == "__main__":
    mode, value = sys.argv[1], sys.argv[2]  # mode : "texte" ou "image"
    equipment = sys.argv[3] if len(sys.argv) > 3 else None
    client = get_client()
    if mode == "texte":
        hits = search_image_by_text(client, value, equipment=equipment)
    else:
        hits = search_image_by_image(client, Path(value), equipment=equipment)
    for rank, h in enumerate(hits, start=1):
        print(f"{rank:2d} | {h.score:.3f} | {h.equipment_id[:3]} | p{h.page} | {h.label} | {h.image_file}")
    client.close()