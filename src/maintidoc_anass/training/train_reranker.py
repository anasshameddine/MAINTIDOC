"""Ticket 6.4 (2/2) : adapte le reranker au vocabulaire des manuels (CPU, sans Ollama ni Qdrant).

Seules les dernieres couches sont entrainees : plus rapide, et moins de risque d'apprendre par coeur
un petit corpus. Le meilleur passage est choisi sur des questions de validation, jamais sur le test.
Une partie des textes perd ses accents, car le manuel SAN est ecrit sans accents.

Lancer : uv run python -m maintidoc_anass.training.train_reranker
"""
import maintidoc_anass.core.hf_compat  # noqa: F401

import json
import math
import random
import time
import unicodedata
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from maintidoc_anass.retrieval.rerank import ADAPTED, BASE

PAIRS = Path("data/reranker_pairs.json")
REPORT = Path("data/reranker_training.json")
SEED = 7
DEV_SIZE = 60
EPOCHS = 4
NEGATIVES = 6
BATCH = 4  # questions par lot, soit 28 couples
MAX_TOKENS = 192
LEARNING_RATE = 3e-5
RRF_K = 60


def without_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def split(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Validation : au plus une question par passage ; les autres restent pour l'entrainement."""
    rows = rows[:]
    random.Random(SEED).shuffle(rows)
    dev, train, used = [], [], set()
    for row in rows:
        if len(dev) < DEV_SIZE and row["positif"] not in used and row["positif"] in row["candidats"]:
            dev.append(row)
            used.add(row["positif"])
        else:
            train.append(row)
    return train, dev


def encode(tokenizer, pairs):
    return tokenizer([a for a, _ in pairs], [b for _, b in pairs], padding=True, truncation="only_second",
                     max_length=MAX_TOKENS, return_tensors="pt")


def ranks(order: list[str], row: dict) -> int:
    """Rang du bon passage, sans compter ceux qui repondent peut-etre aussi."""
    return [c for c in order if c not in row["exclus"]].index(row["positif"]) + 1


def validate(model, tokenizer, rows, passages) -> dict:
    model.eval()
    found = {"actuel": [], "rerank": [], "fusion": []}
    with torch.inference_mode():
        for row in rows:
            ids = row["candidats"]
            scores = model(**encode(tokenizer, [(row["question"], passages[i]) for i in ids])).logits[:, 0]
            order = [ids[i] for i in scores.argsort(descending=True).tolist()]
            fused = sorted(ids, key=lambda i: -(1 / (RRF_K + ids.index(i) + 1) + 1 / (RRF_K + order.index(i) + 1)))
            for name, ranking in (("actuel", ids), ("rerank", order), ("fusion", fused)):
                found[name].append(ranks(ranking, row))
    return {name: {"mrr": round(sum(1 / r for r in v) / len(v), 3),
                   "recall@5": round(sum(r <= 5 for r in v) / len(v), 3)} for name, v in found.items()}


def make_group(row, passages, rng) -> list[tuple[str, str]]:
    """Le bon passage d'abord, puis des contre-exemples pris parmi les mieux classes."""
    pool = [c for c in row["candidats"] if c != row["positif"] and c not in row["exclus"]]
    hard, rest = pool[:8], pool[8:]
    chosen = rng.sample(hard, min(NEGATIVES - 1, len(hard)))
    chosen += rng.sample(rest, min(NEGATIVES - len(chosen), len(rest)))
    question = without_accents(row["question"]) if rng.random() < 0.5 else row["question"]
    strip = rng.random() < 0.3
    texts = [passages[i] for i in [row["positif"], *chosen]]
    return [(question, without_accents(t) if strip else t) for t in texts]


def freeze(model) -> list:
    body = model.base_model
    layers = body.encoder.layer
    for module in (body.embeddings, *layers[: len(layers) // 2]):
        for parameter in module.parameters():
            parameter.requires_grad = False
    return [p for p in model.parameters() if p.requires_grad]


def show(label: str, scores: dict) -> None:
    print(f"{label:12}" + " | ".join(f"{n} MRR={s['mrr']:.3f} R@5={s['recall@5']:.3f}" for n, s in scores.items()))


def main() -> None:
    torch.manual_seed(SEED)
    rng = random.Random(SEED)
    data = json.loads(PAIRS.read_text(encoding="utf-8"))
    passages = data["passages"]
    train, dev = split(data["exemples"])
    train = [r for r in train if len(set(r["candidats"]) - {r["positif"], *r["exclus"]}) >= 2]
    print(f"{len(train)} questions d'entrainement, {len(dev)} de validation")

    tokenizer = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForSequenceClassification.from_pretrained(BASE)
    weights = freeze(model)
    optimizer = torch.optim.AdamW(weights, lr=LEARNING_RATE, weight_decay=0.01)
    steps = math.ceil(len(train) / BATCH) * EPOCHS
    warmup = max(1, steps // 10)
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda s: min((s + 1) / warmup, max(0.0, (steps - s) / max(1, steps - warmup))))

    history = [validate(model, tokenizer, dev, passages)]
    show("avant", history[0])
    best = -1.0
    start, step = time.time(), 0
    for epoch in range(1, EPOCHS + 1):
        model.train()
        rng.shuffle(train)
        losses = []
        for begin in range(0, len(train), BATCH):
            groups = [make_group(r, passages, rng) for r in train[begin:begin + BATCH]]
            logits = model(**encode(tokenizer, [pair for g in groups for pair in g])).logits[:, 0]
            # pour chaque question, le bon passage (le premier) doit battre les autres
            loss = torch.stack([-part.log_softmax(0)[0] for part in logits.split([len(g) for g in groups])]).mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(weights, 1.0)
            optimizer.step()
            schedule.step()
            optimizer.zero_grad()
            losses.append(loss.item())
            step += 1
            if step == 10 or step % 50 == 0:
                left = (time.time() - start) / step * (steps - step)
                print(f"  lot {step}/{steps}, erreur {sum(losses[-10:]) / len(losses[-10:]):.3f}, "
                      f"reste environ {left / 60:.0f} min")
        history.append(validate(model, tokenizer, dev, passages))
        show(f"passage {epoch}", history[-1])
        if history[-1]["rerank"]["mrr"] > best:
            best = history[-1]["rerank"]["mrr"]
            ADAPTED.mkdir(parents=True, exist_ok=True)
            model.save_pretrained(ADAPTED)
            tokenizer.save_pretrained(ADAPTED)
            chosen = epoch

    REPORT.write_text(json.dumps({"retenu": chosen, "validation": history}, indent=1), encoding="utf-8")
    print(f"meilleur modele : passage {chosen}, enregistre dans {ADAPTED} ({(time.time() - start) / 60:.0f} min)")


if __name__ == "__main__":
    main()
