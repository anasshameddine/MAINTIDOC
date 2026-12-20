import maintidoc_anass.core.hf_compat  # noqa: F401

from maintidoc_anass.core.llm import chat
from maintidoc_anass.core.store import get_client
from maintidoc_anass.orchestration.doc_agent import build_prompt
from maintidoc_anass.retrieval.hybrid import hybrid_search

QUESTION = "Le disque B03 est en defaut, que faire ?"

client = get_client()
hits = hybrid_search(client, QUESTION, groups=["technicien"], equipment="SAN-LAB-2000", k=5)
client.close()

for h in hits:
    print(f"\n--- {h.element_id} | {h.label} | {len(h.content)} car.\n{h.content[:700]}")

prompt = build_prompt(QUESTION, hits)
print("\nlongueur du prompt :", len(prompt), "caracteres")

system = "Reponds en francais, en 3 phrases maximum, a partir des passages uniquement."
out = chat(
    [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
    model="qwen2.5:3b",
)
print("\nSANS schema JSON ni consigne de refus :\n", out)
