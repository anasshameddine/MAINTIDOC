"""Ticket 6.4 (1/2) : fabrique les exemples d'entrainement du reranker, a partir des manuels.

questions.json associe a chaque passage des questions auxquelles il repond : les meilleures de celles
ecrites par Qwen, triees une par une, et d'autres redigees a partir du manuel.
Toute question trop proche d'une question de test est retiree : le test reste une vraie mesure.
Le document reserve aux responsables n'est pas utilise.

Lancer (application arretee) : uv run python -m maintidoc_anass.training.make_pairs
Premiere version (questions brutes de Qwen) : ajouter --qwen
"""
import maintidoc_anass.core.hf_compat  # noqa: F401

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

from maintidoc_anass.core.access import build_filter
from maintidoc_anass.core.embed import cosine, embed_texts
from maintidoc_anass.core.llm import DEFAULT_MODEL, chat, unload
from maintidoc_anass.core.store import TEXT_COLLECTION, get_client
from maintidoc_anass.evaluation.testset import CASES, EXTRA
from maintidoc_anass.retrieval.hit import Hit
from maintidoc_anass.retrieval.hybrid import hybrid_search
from maintidoc_anass.retrieval.rerank import _passage

GROUPS = ["technicien"]
CURATED = Path(__file__).with_name("questions.json")
QUESTIONS = Path("data/reranker_questions.json")  # brouillon de Qwen
PAIRS = Path("data/reranker_pairs.json")
CANDIDATES = 20
MAX_WITH_TEST = 0.88  # similarite bge-m3 au-dela de laquelle une question copie le test
MAX_WORDS_WITH_TEST = 0.7  # part de mots communs
NAMES = {"SAN-LAB-2000": "la baie de stockage SAN-LAB 2000", "UPS-LAB-3000": "l'onduleur UPS-LAB 3000"}
CODE_RE = re.compile(r"\b(?:[A-Z]{2,5}-)+\d+\b")
SCHEMA = {
    "type": "object",
    "properties": {
        "francais": {"type": "array", "items": {"type": "string"}, "minItems": 4, "maxItems": 4},
        "anglais": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 1},
    },
    "required": ["francais", "anglais"],
}
PROMPT = (
    "Voici un passage du manuel de {name} :\n\n{passage}\n\n"
    "Ecris 4 questions en francais et 1 question en anglais qu'un technicien poserait et auxquelles CE "
    "passage repond. Questions courtes (15 mots maximum), toutes differentes : une sur le sens, une sur "
    "la conduite a tenir, une avec des mots du quotidien plutot que ceux du manuel, une tres breve. "
    "Ne parle jamais du passage, du document ni du manuel."
)


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", text))


def load_corpus(client) -> list[Hit]:
    points, offset, hits = [], None, []
    while True:
        batch, offset = client.scroll(
            TEXT_COLLECTION, scroll_filter=build_filter(GROUPS), limit=100, offset=offset, with_payload=True)
        points += batch
        if offset is None:
            break
    for point in points:
        p = point.payload
        hits.append(Hit(p["element_id"], p["label"], p["page"], p["equipment_id"], p["element_type"],
                        0.0, p["content"], p.get("image_file")))
    return sorted(hits, key=lambda h: h.element_id)


def is_index_row(hit: Hit) -> bool:
    """Ligne de l'annexe « Reference | Type | Contenu » : elle ne repond a aucune question."""
    return hit.element_type == "table_row" and plain(hit.content).startswith("reference ")


def write_questions(corpus: list[Hit]) -> dict[str, list[str]]:
    done = json.loads(QUESTIONS.read_text(encoding="utf-8")) if QUESTIONS.exists() else {}
    todo = [h for h in corpus if h.element_id not in done and not is_index_row(h)]
    start = time.time()
    for n, hit in enumerate(todo, start=1):
        text = _passage(hit).split(" - ", 1)[1][:900]
        prompt = PROMPT.format(name=NAMES[hit.equipment_id], passage=text)
        try:
            data = json.loads(chat([{"role": "user", "content": prompt}], schema=SCHEMA, temperature=0.7))
        except json.JSONDecodeError:
            data = {"francais": [], "anglais": []}
        done[hit.element_id] = [q.strip() for q in data["francais"] + data["anglais"] if q.strip()]
        QUESTIONS.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        if n == 5 or n % 20 == 0 or n == len(todo):
            left = (time.time() - start) / n * (len(todo) - n)
            print(f"questions : {n}/{len(todo)} passages, reste environ {left / 60:.0f} min")
    return done


def usable(question: str) -> bool:
    words = plain(question).split()
    return 2 <= len(words) <= 22 and not {"passage", "document", "manuel", "manual", "texte"} & set(words)


def too_close(question: str, vector, equipment: str, tests) -> bool:
    words = set(plain(question).split())
    for case, case_words, case_vector in tests:
        if case.equipment and case.equipment != equipment:
            continue
        if len(words & case_words) / len(words | case_words) >= MAX_WORDS_WITH_TEST:
            return True
        if cosine(vector, case_vector) >= MAX_WITH_TEST:
            return True
    return False


def may_also_answer(positive: Hit, other: Hit) -> bool:
    """Passage qui cite un meme code : il repond peut-etre aussi, donc jamais un contre-exemple.

    Exception : deux lignes d'un meme tableau (AL-01 et AL-02) sont justement a distinguer.
    """
    if positive.element_type == other.element_type == "table_row" and positive.page == other.page:
        return False
    codes = lambda h: set(CODE_RE.findall(_passage(h).split(" - ", 1)[1])) | ({h.label} if h.label else set())
    return bool(codes(positive) & codes(other))


def main() -> None:
    client = get_client()
    try:
        corpus = load_corpus(client)
        by_id = {h.element_id: h for h in corpus}
        print(f"{len(corpus)} passages dans l'index")
        if "--qwen" in sys.argv:
            questions = write_questions(corpus)
            unload(DEFAULT_MODEL)
        else:
            questions = json.loads(CURATED.read_text(encoding="utf-8"))

        cases = CASES + EXTRA
        test_vectors = embed_texts([c.question for c in cases])
        tests = [(c, set(plain(c.question).split()), v) for c, v in zip(cases, test_vectors)]
        rows, seen, close, bad = [], set(), 0, 0
        print("recherche des contre-exemples...")
        for element_id, items in questions.items():
            positive = by_id.get(element_id)
            items = [q for q in items if usable(q)] if positive else []
            bad += len(questions[element_id]) - len(items)
            if not items:
                continue
            for question, vector in zip(items, embed_texts(items)):
                key = (positive.equipment_id, plain(question))
                if key in seen:
                    bad += 1
                    continue
                if too_close(question, vector, positive.equipment_id, tests):
                    close += 1
                    continue
                seen.add(key)
                found = hybrid_search(
                    client, question, groups=GROUPS, equipment=positive.equipment_id, k=CANDIDATES)
                rows.append({
                    "question": question, "positif": element_id,
                    "candidats": [h.element_id for h in found],
                    "exclus": [h.element_id for h in found
                               if h.element_id != element_id and may_also_answer(positive, h)],
                })
    finally:
        client.close()

    PAIRS.write_text(json.dumps(
        {"passages": {h.element_id: _passage(h) for h in corpus}, "exemples": rows},
        ensure_ascii=False, indent=1), encoding="utf-8")
    present = sum(r["positif"] in r["candidats"] for r in rows)
    print(f"{len(rows)} questions gardees | {close} trop proches du test | {bad} inutilisables ou en double")
    print(f"bon passage present dans les {CANDIDATES} candidats : {present / max(len(rows), 1):.0%}")
    print("exemples :", *(r["question"] for r in rows[:: max(1, len(rows) // 8)]), sep="\n  - ")


if __name__ == "__main__":
    main()
