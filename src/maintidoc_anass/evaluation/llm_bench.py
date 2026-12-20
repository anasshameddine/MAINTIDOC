import maintidoc_anass.core.hf_compat  # noqa: F401

import json
import time

from maintidoc_anass.core.llm import ANSWER_SCHEMA, chat, unload
from maintidoc_anass.core.store import get_client
from maintidoc_anass.retrieval.hybrid import hybrid_search

MODELS = ["qwen2.5:3b", "qwen2.5:7b"]
SYSTEM = (
    "Tu es MaintiDoc, assistant de maintenance. Reponds en francais, en 3 phrases maximum, "
    "UNIQUEMENT a partir des passages fournis. Dans 'citations', mets les identifiants "
    "entre crochets des passages utilises. Si la reponse n'est pas dans les passages, "
    "reponds exactement : Non trouve dans la documentation."
)
QUESTIONS = [
    ("SAN-LAB-2000", "Que signifie le code AL-01 ?"),
    ("UPS-LAB-3000", "Quelle est la marque des batteries ?"),  # absente : doit refuser
]


def build_prompt(question: str, hits) -> str:
    passages = "\n".join(
        f"[{h.element_id}] (page {h.page}, {h.label or 'texte'}) {h.content[:600]}" for h in hits
    )
    return f"Passages :\n{passages}\n\nQuestion : {question}"


if __name__ == "__main__":
    client = get_client()
    cases = []
    for equipment, question in QUESTIONS:
        hits = hybrid_search(client, question, groups=["technicien"], equipment=equipment, k=5)
        cases.append((question, hits))
    client.close()

    for model in MODELS:
        print(f"\n===== {model}")
        for run in (1, 2):  # 1 = avec chargement, 2 = modele deja en memoire
            for question, hits in cases:
                messages = [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": build_prompt(question, hits)},
                ]
                start = time.time()
                raw = chat(messages, model=model, schema=ANSWER_SCHEMA)
                elapsed = time.time() - start
                data = json.loads(raw)
                allowed = {h.element_id for h in hits}
                invalid = [c for c in data["citations"] if c not in allowed]
                print(f"[run {run}] {elapsed:5.1f} s | {question}")
                if run == 2:
                    print(f"   reponse   : {data['answer']}")
                    print(f"   citations : {data['citations']}  invalides : {invalid}")
        unload(model)