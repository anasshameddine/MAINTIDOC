import sys

from maintidoc_anass.core.embed import embed_texts
from maintidoc_anass.core.store import TEXT_COLLECTION, equipment_filter, get_client
from maintidoc_anass.retrieval.hit import Hit


def search_text(client, query: str, k: int = 10, equipment: str | None = None) -> list[Hit]:
    vec = embed_texts([query])[0]
    flt = equipment_filter(equipment) if equipment else None
    points = client.query_points(
        TEXT_COLLECTION, query=vec, limit=k, query_filter=flt
    ).points
    return [Hit.from_point(p) for p in points]


if __name__ == "__main__":
    query = sys.argv[1]
    equipment = sys.argv[2] if len(sys.argv) > 2 else None
    client = get_client()
    for rank, h in enumerate(search_text(client, query, equipment=equipment), start=1):
        print(f"{rank:2d} | {h.score:.3f} | {h.equipment_id[:3]} | p{h.page} | {h.label} | {h.content[:60]}")
    client.close()