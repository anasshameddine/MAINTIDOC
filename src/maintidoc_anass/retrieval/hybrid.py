import argparse
from pathlib import Path

from maintidoc_anass.core.store import get_client
from maintidoc_anass.retrieval.fusion import rrf_fuse
from maintidoc_anass.retrieval.hit import Hit
from maintidoc_anass.retrieval.search_image import search_image_by_image
from maintidoc_anass.retrieval.search_text import search_text

WEIGHTS = {"texte": 1.0, "image(photo)": 1.0}
PHOTO_CANDIDATES = 3  # au-dela, la ressemblance visuelle ne veut plus rien dire


def hybrid_search(
    client,
    query: str,
    *,
    groups: list[str],
    image_path: Path | None = None,
    equipment: str | None = None,
    k: int = 10,
    candidates: int = 20,
) -> list[Hit]:
    lists = {
        "texte": search_text(client, query, groups=groups, k=candidates, equipment=equipment)
    }
    if image_path is not None:
        lists["image(photo)"] = search_image_by_image(
            client, image_path, groups=groups, k=PHOTO_CANDIDATES, equipment=equipment
        )
    return rrf_fuse(lists, weights=WEIGHTS, top=k)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--equipment")
    parser.add_argument("--image", type=Path)
    parser.add_argument("--groups", nargs="+", required=True)
    args = parser.parse_args()

    client = get_client()
    hits = hybrid_search(
        client, args.query, groups=args.groups, image_path=args.image, equipment=args.equipment
    )
    for rank, h in enumerate(hits, start=1):
        print(f"{rank:2d} | {h.score:.4f} | {h.equipment_id[:3]} | p{h.page} | {h.label} | {h.ranks} | {h.content[:40]}")
    client.close()