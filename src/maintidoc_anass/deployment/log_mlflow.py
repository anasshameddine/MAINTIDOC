"""Envoie dans MLflow les resultats deja mesures au ticket 6 (rien n'est recalcule).

A lancer depuis la racine du projet, MLflow demarre (docker compose up) :
    uv run --no-project --with mlflow-skinny==3.19.0 python src/maintidoc_anass/deployment/log_mlflow.py

Relancable : une execution deja presente (meme nom) n'est pas recreee.
"""
import csv
import json
import os
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow  # noqa: E402

URI = os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000")
DATA = Path("data")
ESSAIS = DATA / "essais"
BASE_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
METRICS = {"recall@5": "recall_5", "ndcg@5": "ndcg_5", "mrr@10": "mrr_10"}  # '@' est refuse par MLflow


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def average(values) -> float:
    known = [float(v) for v in values if v is not None]
    return round(sum(known) / len(known), 3)


def record(experiment: str, name: str, params: dict, metrics: dict, files=(), tags=None, steps=()):
    mlflow.set_experiment(experiment)
    found = mlflow.search_runs(filter_string=f"tags.mlflow.runName = '{name}'", output_format="list")
    if any(run.info.status == "FINISHED" for run in found):
        print(f"  deja present : {experiment} / {name}")
        return
    with mlflow.start_run(run_name=name, tags=tags or {}):
        mlflow.log_params(params)
        if metrics:
            mlflow.log_metrics(metrics)
        for step, values in enumerate(steps, start=1):
            mlflow.log_metrics(values, step=step)
        for path in files:
            mlflow.log_artifact(str(path))
    print(f"  ajoute : {experiment} / {name}")


def training() -> None:
    for version, verdict in (("v1", "retenu"), ("v2", "ecarte : ne bat pas v1 au test")):
        report = ESSAIS / f"reranker_training_{version}.json"
        data = read(report)
        steps = [
            {f"validation_{variant}_{METRICS.get(m, 'mrr_10' if m == 'mrr' else m)}": value
             for variant, scores in epoch.items() for m, value in scores.items()}
            for epoch in data["validation"]
        ]
        record(
            "MaintiDoc - entrainement du reranker", f"reranker-{version}",
            {"modele_de_base": BASE_MODEL, "epoques": len(steps), "epoque_retenue": data["retenu"],
             "materiel": "CPU"},
            {}, [report, ESSAIS / f"reranker_pairs_{version}.json"], {"decision": verdict}, steps,
        )


def retrieval() -> None:
    final = DATA / "eval_retrieval.json"
    with_v2 = ESSAIS / "eval_retrieval_76q.json"  # meme jeu de 76 questions, "+" y designe la v2
    variants = [
        ("recherche-hybride-seule", final, "actuel", "aucun", 0),
        ("reranker-de-base", final, "rerank", "base", 20),
        ("fusion-base", final, "fusion", "base", 20),
        ("reranker-v1", final, "rerankv1", "v1", 20),
        ("fusion-v1 (application)", final, "fusionv1", "v1", 20),
        ("fusion-v1-10-candidats", final, "fusion+10", "v1", 10),
        ("reranker-v2", with_v2, "rerank+", "v2", 20),
        ("fusion-v2", with_v2, "fusion+", "v2", 20),
    ]
    for name, source, key, model, candidates in variants:
        summary = read(source)["resume"]
        metrics = {}
        for scope in ("officiel", "etendu", "tous"):
            row = summary.get(f"{key}/{scope}")
            if row:
                metrics |= {f"{scope}_{new}": row[old] for old, new in METRICS.items()}
        if not metrics:
            print(f"  absent de {source.name} : {key}")
            continue
        record("MaintiDoc - recherche", name,
               {"reranker": model, "candidats": candidates, "questions": "25 officielles + 51 etendues"},
               metrics, [source])


def answers() -> None:
    runs = [
        ("avant-corrections", DATA / "eval_answers_avant.json", DATA / "eval_grades_avant.csv", "officiel"),
        ("apres-corrections", DATA / "eval_answers.json", DATA / "eval_grades.csv", "officiel"),
        ("apres-corrections-etendu", DATA / "eval_answers_etendu.json", None, "etendu"),
    ]
    for name, source, grades, scope in runs:
        rows = read(source)
        metrics = {
            "comportement_attendu": average(r["comportement_ok"] for r in rows),
            "precision_citations": average(r["precision"] for r in rows),
            "rappel_citations": average(r["rappel"] for r in rows),
            "duree_moyenne_s": average(r.get("secondes") for r in rows),
        }
        files = [source]
        if grades:
            with grades.open(encoding="utf-8-sig", newline="") as handle:
                marks = {g["id"]: float(g["note"].replace(",", "."))
                         for g in csv.DictReader(handle, delimiter=";")}
            metrics["exactitude"] = average(marks.get(r["id"]) for r in rows)
            files.append(grades)
        record("MaintiDoc - reponses", name,
               {"llm": "qwen2.5:3b", "embeddings": "bge-m3", "jeu": scope, "questions": len(rows)},
               metrics, files)


def main() -> None:
    if not (DATA / "eval_retrieval.json").exists():
        raise SystemExit("Lancez la commande depuis la racine du projet.")
    mlflow.set_tracking_uri(URI)
    training()
    retrieval()
    answers()
    print(f"\nTermine : {URI}")


if __name__ == "__main__":
    main()
