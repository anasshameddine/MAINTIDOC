import maintidoc_anass.core.hf_compat  # noqa: F401  (doit rester en premier)

import argparse
import time
from dataclasses import replace
from pathlib import Path

from sentence_transformers import CrossEncoder

from maintidoc_anass.retrieval.hit import Hit

BASE = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
ADAPTED = Path("data/models/reranker")  # produit par training/train_reranker.py
_models: dict[str, CrossEncoder] = {}


def _get(name: str) -> CrossEncoder:
    if name not in _models:
        # le modele adapte garde la longueur de texte vue pendant l'entrainement : plus rapide
        limit = {"max_length": 192} if Path(name) == ADAPTED else {}
        _models[name] = CrossEncoder(name, device="cpu", **limit)
    return _models[name]


def _passage(h: Hit) -> str:
    """Texte vu par le reranker : sans la description VLM (longue et bruitee)."""
    text = h.content.split(" | Description automatique")[0]
    return f"{h.equipment_id} - {text}"


def rerank(query: str, hits: list[Hit], top: int = 5, model: str | Path = BASE) -> list[Hit]:
    if not hits:
        return []
    pairs = [(query, _passage(h)) for h in hits]
    scores = _get(str(model)).predict(pairs)
    ranked = sorted(zip(hits, scores), key=lambda x: x[1], reverse=True)[:top]
    return [
        replace(h, score=float(s), ranks={**h.ranks, "rerank": i})
        for i, (h, s) in enumerate(ranked, start=1)
    ]


if __name__ == "__main__":
    from maintidoc_anass.core.store import get_client
    from maintidoc_anass.retrieval.hybrid import hybrid_search

    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--equipment")
    parser.add_argument("--groups", nargs="+", required=True)
    args = parser.parse_args()

    client = get_client()
    candidates = hybrid_search(
        client, args.query, groups=args.groups, equipment=args.equipment, k=20
    )
    start = time.time()
    top = rerank(args.query, candidates, top=5)
    print(f"{len(candidates)} candidats rerankes en {time.time() - start:.1f} s")
    before = {h.element_id: i for i, h in enumerate(candidates, start=1)}
    for h in top:
        print(
            f"{h.ranks['rerank']} | {h.score:6.2f} | avant : rang {before[h.element_id]:2d} | "
            f"{h.equipment_id[:3]} | p{h.page} | {h.label} | {h.content[:50]}"
        )
    client.close()