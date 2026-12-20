from collections import Counter

from maintidoc_anass.core.embed import embed_texts
from maintidoc_anass.core.store import TEXT_COLLECTION, equipment_filter, get_client
from maintidoc_anass.core.access import build_filter

IMAGE_COLLECTION = "maintidoc_image"

# (équipement, question, labels acceptés, rang maximum accepté)
CASES = [
    ("SAN-LAB-2000", "Que signifie le code AL-01 ?", {"ALARM-TAB-01"}, 1),
    ("UPS-LAB-3000", "Que signifie le code AL-01 ?", {"ALARM-TAB-02"}, 1),
    ("SAN-LAB-2000", "Le disque B03 a-t-il un antecedent ?", {"INC-117"}, 3),
    ("SAN-LAB-2000", "Quel est le role des deux fabrics ?", {"FIG-01", "FIG-02"}, 5),
    ("UPS-LAB-3000", "Quelle alerte concerne la temperature ?", {"ALARM-TAB-02", "THERM-01"}, 3),
    ("UPS-LAB-3000", "Le module B2 a-t-il un antecedent ?", {"INC-214", "FIG-03"}, 3),
    ("SAN-LAB-2000", "Quelle procedure correspond a une perte de chemin ?", {"DIAG-FC-01"}, 3),
]

results = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append(ok)
    print(("OK    " if ok else "ECHEC "), name, detail)


if __name__ == "__main__":
    client = get_client()
    points = client.scroll(TEXT_COLLECTION, limit=500, with_payload=True)[0]
    pl = [p.payload for p in points]

    check("118 points texte (115 manuels + 3 restreints)", len(pl) == 118, f"({len(pl)})")
    by_eq = Counter(p["equipment_id"] for p in pl)
    check("60 SAN + 58 UPS", dict(by_eq) == {"SAN-LAB-2000": 60, "UPS-LAB-3000": 58}, str(dict(by_eq)))
    check("element_id uniques", len({p["element_id"] for p in pl}) == len(pl))
    restricted = [p for p in pl if p["access_groups"] == ["responsable"]]
    check("3 elements reserves aux responsables", len(restricted) == 3, f"({len(restricted)})")
    check(
        "champs obligatoires remplis",
        all(p["content"].strip() and p["page"] >= 1 and p["access_groups"] and p["revision"] for p in pl),
    )
    check(
        "aucune question de test indexee",
        not any(p["content"].startswith("ID: Q") or "Comportement attendu" in p["content"] for p in pl),
    )
    check("aucune consigne d'indexation", not any("document_id=" in p["content"] for p in pl))
    check("aucune rubrique LIAISONS du VLM", not any("LIAISONS" in p["content"] for p in pl))
    figs = [p for p in pl if p["element_type"] == "figure"]
    check(
        "10 figures avec description",
        len(figs) == 10 and all("Description automatique" in p["content"] for p in figs),
        f"({len(figs)} figures)",
    )
    n_img = client.count(IMAGE_COLLECTION).count
    check("10 points image", n_img == 10, f"({n_img})")
    n_tech = client.count(TEXT_COLLECTION, count_filter=build_filter(["technicien"]), exact=True).count
    check("technicien : 115 points visibles", n_tech == 115, f"({n_tech})")

    print()
    for equipment, question, expected, max_rank in CASES:
        qvec = embed_texts([question])[0]
        hits = client.query_points(
            TEXT_COLLECTION, query=qvec, limit=max_rank,
            query_filter=build_filter(["technicien"], equipment),
        ).points
        labels = [h.payload["label"] for h in hits]
        found = [i + 1 for i, lab in enumerate(labels) if lab in expected]
        check(f"[{equipment[:3]}] {question}", bool(found), f"-> rang {found[0] if found else 'absent'} sur {labels}")

    print(f"\n{sum(results)}/{len(results)} controles reussis")
    client.close()