import math
import time

import ollama

MODEL = "bge-m3"


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Un vecteur de 1024 nombres par texte, calculé sur le CPU."""
    response = ollama.embed(model=MODEL, input=texts, options={"num_gpu": 0})
    return response["embeddings"]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


if __name__ == "__main__":
    question = "Que signifie le code AL-01 sur la baie SAN ?"
    proche = "AL-01 Orange Chemin FC degrade Verifier DIAG-FC-01 et FIG-02"
    loin = "Quel est le seuil de temperature de l'onduleur ?"

    start = time.time()
    vecs = embed_texts([question, proche, loin])
    print(f"duree : {time.time() - start:.1f} s | nombre de vecteurs : {len(vecs)} | dimension : {len(vecs[0])}")
    print(f"question vs passage pertinent : {cosine(vecs[0], vecs[1]):.3f}")
    print(f"question vs passage hors sujet : {cosine(vecs[0], vecs[2]):.3f}")
    