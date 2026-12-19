
import time
from pathlib import Path

from PIL import Image
from sentence_transformers import SentenceTransformer, util
import logging

logging.logAsyncioTasks = False  # contournement : plantage natif de logging sous Windows
logging.logMultiprocessing = False
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
IMAGE_MODEL = "clip-ViT-B-32"
TEXT_MODEL = "sentence-transformers/clip-ViT-B-32-multilingual-v1"

_models: dict[str, SentenceTransformer] = {}


def _get(name: str) -> SentenceTransformer:
    if name not in _models:
        _models[name] = SentenceTransformer(name, device="cpu")  # CPU : on garde la VRAM
    return _models[name]


def embed_images(paths: list[Path]) -> list[list[float]]:
    images = [Image.open(p).convert("RGB") for p in paths]
    return _get(IMAGE_MODEL).encode(images, convert_to_numpy=True).tolist()


def embed_queries(texts: list[str]) -> list[list[float]]:
    return _get(TEXT_MODEL).encode(texts, convert_to_numpy=True).tolist()


if __name__ == "__main__":
    files = sorted(Path("data/processed/san").glob("*_p[2-6]_img1.png"))
    start = time.time()
    img_vecs = embed_images(files)
    print(f"images : {len(files)} | dimension : {len(img_vecs[0])} | {time.time() - start:.1f} s")

    queries = [
        "schema des deux fabrics Fibre Channel et du multipathing",
        "voyants et codes d'alarme",
        "controleurs et enceinte de disques",
        "circuit de traitement d'une alerte et validation humaine",
    ]
    for query, qvec in zip(queries, embed_queries(queries)):
        scores = util.cos_sim(qvec, img_vecs)[0].tolist()
        ranked = sorted(zip(scores, files), reverse=True)
        print(f"\n{query}")
        for score, f in ranked[:3]:
            print(f"  {score:.3f} | {f.name.split('_')[-2]}")