import argparse

from maintidoc_anass.core.access import build_filter
from maintidoc_anass.core.embed import embed_texts
from maintidoc_anass.core.store import TEXT_COLLECTION, get_client
from maintidoc_anass.retrieval.hit import Hit


def search_text(
    client, query: str, *, groups: list[str], k: int = 10, equipment: str | None = None
) -> list[Hit]:
    vec = embed_texts([query])[0]
    points = client.query_points(
        TEXT_COLLECTION, query=vec, limit=k, query_filter=build_filter(groups, equipment)
    ).points
    return [Hit.from_point(p) for p in points]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--equipment")
    parser.add_argument("--groups", nargs="+", required=True)
    args = parser.parse_args()

    client = get_client()
    hits = search_text(client, args.query, groups=args.groups, equipment=args.equipment)
    for rank, h in enumerate(hits, start=1):
        print(f"{rank:2d} | {h.score:.3f} | {h.equipment_id[:3]} | p{h.page} | {h.label} | {h.content[:60]}")
    client.close()