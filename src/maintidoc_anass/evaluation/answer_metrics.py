"""Ticket 6.3 : exactitude des reponses et qualite des citations, sur toute la chaine (graphe complet).

Mesures automatiques
  comportement     repondre / demander l'equipement / s'abstenir, comme attendu
  precision cit.   part des passages cites qui sont des sources attendues
  rappel cit.      part des sources attendues citees (ou affichees dans les antecedents)
Mesure manuelle
  exactitude       note 1 / 0.5 / 0 par question dans data/eval_grades.csv (id;note;commentaire),
                   d'apres les faits `attendu` du jeu de test

Lancer (application arretee) : uv run python -m maintidoc_anass.evaluation.answer_metrics
Bilan avec les notes         : uv run python -m maintidoc_anass.evaluation.answer_metrics --bilan
Jeu etendu (51 questions)    : ajouter --etendu (sans note d'exactitude, repere les refus a tort)
Aucun ticket n'est cree : toute proposition est refusee, sur une copie de la base.
"""
import maintidoc_anass.core.hf_compat  # noqa: F401

import csv
import json
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

from maintidoc_anass.evaluation.testset import CASES, EXTRA, matches

OUTPUT = Path("data/eval_answers.json")
OUTPUT_EXTRA = Path("data/eval_answers_etendu.json")
GRADES = Path("data/eval_grades.csv")


def play(graph, command, case) -> dict:
    """Une question, de bout en bout. `command` : langgraph.types.Command."""
    config = {"configurable": {"thread_id": uuid.uuid4().hex}}
    result = graph.invoke({"question": case.question, "groups": ["technicien"], "user": "eval"}, config)
    interrupts = []
    while "__interrupt__" in result and len(interrupts) < 4:
        kind = result["__interrupt__"][0].value["type"]
        interrupts.append(kind)
        if kind == "clarification" and not case.equipment:
            break  # question piege : demander l'equipement est la bonne reponse
        result = graph.invoke(command(resume=case.equipment if kind == "clarification" else "non"), config)
    return {**result, "interrupts": interrupts}


def evaluate(case, result: dict, citations: list[str]) -> dict:
    hits = [SimpleNamespace(**h) for h in result.get("hits") or []]
    cited = [h for h in hits if h.element_id in citations]
    history = [
        SimpleNamespace(label=r["ticket_id"], page=-1, content=r["note"]) for r in result.get("history") or []
    ]
    refused = bool(result.get("doc_refused"))
    asked = result["interrupts"][:1] == ["clarification"]
    if case.comportement == "clarification":
        behaviour = asked
    elif case.comportement == "abstention":
        behaviour = refused
    elif case.comportement == "repondre":
        behaviour = bool(history) or (bool(result.get("doc_answer")) and not refused)
    else:
        behaviour = None  # question non fondee : jugee a la main

    precision = recall = None
    if case.sources and case.comportement == "repondre":
        good = [h for h in cited if any(matches(h, c) for c in case.sources)]
        precision = len(good) / len(cited) if cited else None
        recall = sum(any(matches(i, c) for i in cited + history) for c in case.sources) / len(case.sources)
    return {
        "comportement_ok": behaviour,
        "precision": precision,
        "rappel": recall,
        "refus": refused,
        "clarification": asked,
    }


def answer_text(result: dict) -> str:
    if "__interrupt__" in result:
        return "(demande l'equipement)"
    parts = [result.get("doc_answer") or ""]
    parts += [f"antecedent {r['ticket_id']} {r['date']} {r['asset']} : {r['note']}"
              for r in result.get("history") or []]
    return " | ".join(filter(None, parts)) or result.get("final_answer", "")


def average(values) -> str:
    values = [v for v in values if v is not None]
    return f"{sum(values) / len(values):.3f} (sur {len(values)})" if values else "-"


def summary(rows: list[dict]) -> None:
    print(f"\n{len(rows)} questions")
    print("comportement attendu :", average(r["comportement_ok"] for r in rows))
    print("precision des citations :", average(r["precision"] for r in rows))
    print("rappel des citations    :", average(r["rappel"] for r in rows))
    print("duree moyenne :", average(r["secondes"] for r in rows), "s")


def report() -> None:
    rows = json.loads(OUTPUT.read_text(encoding="utf-8"))
    summary(rows)
    with GRADES.open(encoding="utf-8-sig", newline="") as handle:
        grades = {g["id"]: float(g["note"].replace(",", ".")) for g in csv.DictReader(handle, delimiter=";")}
    for scope in ("SAN", "UPS"):
        print(f"exactitude {scope} :", average(grades.get(r["id"]) for r in rows if r["id"].startswith(scope)))
    print("exactitude globale :", average(grades.get(r["id"]) for r in rows))


def run_cases(cases, output: Path) -> list[dict]:
    from langgraph.types import Command

    from maintidoc_anass.evaluation.scenarios import prepare_test_db
    from maintidoc_anass.orchestration import graph as graph_module

    prepare_test_db()
    captured: list[str] = []
    generate = graph_module.generate_answer

    def spy(*args, **kwargs):  # garde les identifiants cites, absents de l'etat du graphe
        answer = generate(*args, **kwargs)
        captured[:] = answer.citations
        return answer

    graph_module.generate_answer = spy
    graph = graph_module.build_graph()
    rows = []
    try:
        for case in cases:
            captured.clear()
            start = time.time()
            result = play(graph, Command, case)
            row = {"id": case.id, "question": case.question, "attendu": list(case.attendu),
                   "reponse": answer_text(result), "citations": list(captured),
                   "sources": result.get("sources") or [], "trace": result.get("trace") or [],
                   **evaluate(case, result, captured), "secondes": round(time.time() - start, 1)}
            rows.append(row)
            output.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
            state = {True: "OK", False: "ECART", None: "a juger"}[row["comportement_ok"]]
            print(f"\n{case.id} [{state}] {row['secondes']} s | {case.question}")
            print("  reponse :", row["reponse"])
            print("  attendu :", " ; ".join(case.attendu or case.sources))
            print("  sources :", " ; ".join(row["sources"]) or "aucune")
    finally:
        graph_module.generate_answer = generate
        graph_module.close_resources()
    print(f"\n{output.name}")
    summary(rows)
    return rows


def main() -> None:
    if "--bilan" in sys.argv:
        report()
    elif "--etendu" in sys.argv:
        run_cases(EXTRA, OUTPUT_EXTRA)
    else:
        run_cases(CASES, OUTPUT)


if __name__ == "__main__":
    main()
