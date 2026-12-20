import argparse
from pathlib import Path

from maintidoc_anass.core.access import build_filter
from maintidoc_anass.core.clip_embed import embed_images, embed_queries
from maintidoc_anass.core.store import IMAGE_COLLECTION, get_client
from maintidoc_anass.retrieval.hit import Hit


def _search(client, vec, groups: list[str], k: int, equipment: str | None) -> list[Hit]:
    points = client.query_points(
        IMAGE_COLLECTION, query=vec, limit=k, query_filter=build_filter(groups, equipment)
    ).points
    return [Hit.from_point(p) for p in points]


def search_image_by_text(
    client, query: str, *, groups: list[str], k: int = 5, equipment: str | None = None
) -> list[Hit]:
    return _search(client, embed_queries([query])[0], groups, k, equipment)


def search_image_by_image(
    client, image_path: Path, *, groups: list[str], k: int = 5, equipment: str | None = None
) -> list[Hit]:
    return _search(client, embed_images([image_path])[0], groups, k, equipment)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["texte", "image"])
    parser.add_argument("value")
    parser.add_argument("--equipment")
    parser.add_argument("--groups", nargs="+", required=True)
    args = parser.parse_args()

    client = get_client()
    if args.mode == "texte":
        hits = search_image_by_text(client, args.value, groups=args.groups, equipment=args.equipment)
    else:
        hits = search_image_by_image(client, Path(args.value), groups=args.groups, equipment=args.equipment)
    for rank, h in enumerate(hits, start=1):
        print(f"{rank:2d} | {h.score:.3f} | {h.equipment_id[:3]} | p{h.page} | {h.label} | {h.image_file}")
    client.close()