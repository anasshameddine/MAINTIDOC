"""Tickets 6.2 et 6.4 : Recall@5, nDCG@5 et MRR@10, jeu officiel (25 questions) et jeu etendu (51).

Les variantes sont comparees sur les memes candidats :
  actuel   recherche utilisee par l'application (sans photo : vecteurs bge-m3)
  rerank   les 20 candidats reclasses par le cross-encoder
  fusion   RRF des deux classements
  v1       premier reranker adapte (questions brutes de Qwen)
  +        reranker adapte (questions triees)
  +10      le meme, sur 10 candidats au lieu de 20 : plus rapide

IC95 : intervalle de confiance de l'ecart avec « actuel » (reechantillonnage des questions).
S'il contient 0, l'ecart n'est pas demontre.

Chaque source attendue ne compte qu'une fois (deux passages d'une meme source = un seul gain).

Lancer (application arretee) : uv run python -m maintidoc_anass.evaluation.retrieval_metrics
"""
import maintidoc_anass.core.hf_compat  # noqa: F401

import json
import math
import random
import time
from pathlib import Path

from maintidoc_anass.evaluation.testset import CASES, EXTRA, matches

OUTPUT = Path("data/eval_retrieval.json")
GROUPS = ["technicien"]
METRICS = ("recall@5", "ndcg@5", "mrr@10")
FIRST_VERSION = Path("data/models/reranker_v1")


def score(hits: list, sources: tuple[str, ...]) -> dict:
    """Mesures d'une question ; `hits` est le classement, du meilleur au moins bon."""
    found: set[str] = set()
    dcg, first = 0.0, 0
    for rank, hit in enumerate(hits[:10], start=1):
        relevant = [c for c in sources if matches(hit, c)]
        if relevant and not first:
            first = rank
        new = [c for c in relevant if c not in found]
        if new and rank <= 5:
            found.add(new[0])
            dcg += 1 / math.log2(rank + 1)
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(len(sources), 5) + 1))
    return {
        "recall@5": len(found) / len(sources),
        "ndcg@5": dcg / ideal,
        "mrr@10": 1 / first if first else 0.0,
        "manquants": [c for c in sources if c not in found],
    }


def mean(rows: list[dict]) -> dict:
    return {m: round(sum(r[m] for r in rows) / len(rows), 3) for m in METRICS}


def interval(rows: list[dict], reference: list[dict], metric: str) -> tuple[float, float]:
    gaps = [r[metric] - b[metric] for r, b in zip(rows, reference)]
    rng = random.Random(1)
    draws = sorted(sum(rng.choices(gaps, k=len(gaps))) / len(gaps) for _ in range(5000))
    return draws[125], draws[4875]


def main() -> None:
    from maintidoc_anass.core.store import get_client
    from maintidoc_anass.retrieval.fusion import rrf_fuse
    from maintidoc_anass.retrieval.hybrid import hybrid_search
    from maintidoc_anass.retrieval.rerank import ADAPTED, BASE, rerank

    official = [c for c in CASES if c.sources]
    cases = official + EXTRA
    client = get_client()
    variants = {"": (BASE, 20)}  # suffixe -> (modele, nombre de candidats reclasses)
    if FIRST_VERSION.exists():
        variants["v1"] = (FIRST_VERSION, 20)
    if ADAPTED.exists():
        variants |= {"+": (ADAPTED, 20), "+10": (ADAPTED, 10)}
    results: dict[str, list[dict]] = {"actuel": []}
    seconds: dict[str, list[float]] = {}
    for suffix in variants:
        results |= {f"rerank{suffix}": [], f"fusion{suffix}": []}
        seconds[suffix] = []
    try:
        for model, _ in variants.values():  # chargement
            rerank("test", hybrid_search(client, "test", groups=GROUPS, k=2), top=2, model=model)
        for case in cases:
            base = hybrid_search(client, case.question, groups=GROUPS, equipment=case.equipment, k=20)
            rankings = {"actuel": base}
            for suffix, (model, size) in variants.items():
                start = time.time()
                reranked = rerank(case.question, base[:size], top=size, model=model)
                seconds[suffix].append(time.time() - start)
                rankings[f"rerank{suffix}"] = reranked
                rankings[f"fusion{suffix}"] = rrf_fuse({"actuel": base, "rerank": reranked}, top=10)
            for name, hits in rankings.items():
                results[name].append({"id": case.id, **score(hits, case.sources)})
    finally:
        client.close()

    summary = {}
    scopes = {"officiel": slice(0, len(official)), "etendu": slice(len(official), None), "tous": slice(None)}
    for scope, part in scopes.items():
        reference = results["actuel"][part]
        print(f"\n{scope} : {len(reference)} questions")
        print(f"{'variante':11}" + "".join(f"{m:>10}" for m in METRICS) + "   ecart recall@5, IC95")
        for name, rows in results.items():
            values = mean(rows[part])
            low, high = interval(rows[part], reference, "recall@5")
            summary[f"{name}/{scope}"] = {**values, "ic95_recall": [round(low, 3), round(high, 3)]}
            gap = "" if name == "actuel" else f"   {values['recall@5'] - mean(reference)['recall@5']:+.3f} [{low:+.3f} ; {high:+.3f}]"
            print(f"{name:11}" + "".join(f"{values[m]:>10.3f}" for m in METRICS) + gap)
    print("\nreclassement, secondes par question :",
          ", ".join(f"rerank{k} {sum(v) / len(v):.2f}" for k, v in seconds.items()))

    OUTPUT.write_text(json.dumps({"resume": summary, "detail": results}, indent=1), encoding="utf-8")
    print(f"detail enregistre dans {OUTPUT}")


if __name__ == "__main__":
    main()
