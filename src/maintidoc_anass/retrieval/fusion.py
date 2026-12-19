from dataclasses import replace

from maintidoc_anass.retrieval.hit import Hit


def rrf_fuse(
    named_lists: dict[str, list[Hit]],
    weights: dict[str, float] | None = None,
    k: int = 60,
    top: int = 10,
) -> list[Hit]:
    """Fusion RRF : score(élément) = somme sur les listes de poids / (k + rang)."""
    weights = weights or {}
    scores: dict[str, float] = {}
    first: dict[str, Hit] = {}
    ranks: dict[str, dict[str, int]] = {}
    for name, hits in named_lists.items():
        weight = weights.get(name, 1.0)
        for rank, hit in enumerate(hits, start=1):
            scores[hit.element_id] = scores.get(hit.element_id, 0.0) + weight / (k + rank)
            first.setdefault(hit.element_id, hit)
            ranks.setdefault(hit.element_id, {})[name] = rank
    ordered = sorted(scores, key=scores.get, reverse=True)[:top]
    return [replace(first[e], score=scores[e], ranks=ranks[e]) for e in ordered]