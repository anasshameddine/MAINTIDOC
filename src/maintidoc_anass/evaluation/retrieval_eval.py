import maintidoc_anass.core.hf_compat  # noqa: F401

import time

from maintidoc_anass.core.store import get_client
from maintidoc_anass.retrieval.fusion import rrf_fuse
from maintidoc_anass.retrieval.hybrid import hybrid_search
from maintidoc_anass.retrieval.rerank import rerank

GROUPS = ["technicien"]
SAN, UPS = "SAN-LAB-2000", "UPS-LAB-3000"

# (equipement, question, [(label attendu, extrait obligatoire ou None), ...])
CASES = [
    (SAN, "Que signifie le code AL-01 ?", [("ALARM-TAB-01", "AL-01")]),
    (UPS, "Que signifie le code AL-01 ?", [("ALARM-TAB-02", "AL-01")]),
    (SAN, "Le disque B03 a-t-il un antecedent ?", [("INC-117", None)]),
    (SAN, "Quel est le role des deux fabrics ?", [("FIG-01", None), ("FIG-02", None)]),
    (UPS, "Quelle alerte concerne la temperature ?", [("THERM-01", None), ("ALARM-TAB-02", "AL-02")]),
    (UPS, "Le module B2 a-t-il un antecedent ?", [("INC-214", None)]),
    (SAN, "Quelle procedure correspond a une perte de chemin ?", [("DIAG-FC-01", None)]),
    (SAN, "Que faire si un disque est en defaut ?", [("DISC-02", None)]),
    (UPS, "Que signifie l'alarme AL-03 ?", [("ALARM-TAB-02", "AL-03")]),
    (UPS, "Que montre l'ecran de l'onduleur ?", [("FIG-04", None)]),
    (SAN, "Que signifie un voyant rouge ?", [("FIG-04", None), ("ALARM-TAB-01", "Rouge")]),
    (UPS, "Comment remplacer un module batterie ?", [("BAT-02", None)]),
]


def matches(hit, expected) -> bool:
    label, snippet = expected
    return hit.label == label and (snippet is None or snippet in hit.content)


def evaluate(hits, expected_list):
    ranks = [
        next((i for i, h in enumerate(hits[:10], start=1) if matches(h, e)), None)
        for e in expected_list
    ]
    found = [r for r in ranks if r]
    recall5 = sum(1 for r in found if r <= 5) / len(expected_list)
    mrr = 1 / min(found) if found else 0.0
    return recall5, mrr, ranks


if __name__ == "__main__":
    client = get_client()
    names = ("hybride", "rerank", "rrf")
    totals = {n: [0.0, 0.0] for n in names}
    latencies = []

    for equipment, question, expected in CASES:
        base = hybrid_search(client, question, groups=GROUPS, equipment=equipment, k=20)
        start = time.time()
        reranked = rerank(question, base, top=20)
        latencies.append(time.time() - start)
        fused = rrf_fuse({"hybride": base, "rerank": reranked}, top=10)
        line = f"{equipment[:3]} | {question[:40]:40}"
        for name, hits in zip(names, (base[:10], reranked[:10], fused)):
            r5, mrr, ranks = evaluate(hits, expected)
            totals[name][0] += r5
            totals[name][1] += mrr
            line += f" | {name} {ranks}"
        print(line)

    n = len(CASES)
    print()
    for name in names:
        print(f"{name:8} Recall@5 = {totals[name][0] / n:.3f} | MRR@10 = {totals[name][1] / n:.3f}")
    print(f"rerank : {sum(latencies[1:]) / (n - 1):.1f} s par question (hors chargement)")
    client.close()