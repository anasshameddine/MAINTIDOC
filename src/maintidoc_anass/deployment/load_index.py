"""Copie l'index local (qdrant_storage/) vers le serveur Qdrant de Docker Compose.

Lance avant l'application par le service `index`. Aucun vecteur n'est recalcule.
Une collection deja identique est laissee telle quelle ; sinon elle est remplacee,
donc relancer Compose apres une nouvelle ingestion met le serveur a jour.
"""
import os
import time

from qdrant_client import QdrantClient

from maintidoc_anass.core.store import IMAGE_COLLECTION, STORAGE, TEXT_COLLECTION

COLLECTIONS = (TEXT_COLLECTION, IMAGE_COLLECTION)


def wait_for_server(url: str, seconds: int = 60) -> QdrantClient:
    client = QdrantClient(url=url, timeout=30, check_compatibility=False)
    for _ in range(seconds):
        try:
            client.get_collections()
            return client
        except Exception:
            time.sleep(1)
    raise SystemExit(f"Qdrant ne repond pas sur {url}")


def content(client: QdrantClient, name: str) -> dict:
    """Identifiant -> contenu de chaque point : sert a comparer les deux bases."""
    if not client.collection_exists(name):
        return {}
    points, _ = client.scroll(name, limit=10_000, with_payload=True)
    return {str(p.id): p.payload for p in points}


def main() -> None:
    server = wait_for_server(os.environ["QDRANT_URL"])
    if not (STORAGE / "meta.json").exists():
        raise SystemExit("Index local introuvable : lancez d'abord l'ingestion (index_text, index_images).")
    local = QdrantClient(path=str(STORAGE))
    try:
        for name in COLLECTIONS:
            source = content(local, name)
            if not source:
                raise SystemExit(f"{name} : collection locale vide")
            if content(server, name) == source:
                print(f"{name} : deja a jour ({len(source)} elements)")
                continue
            local.migrate(server, collection_names=[name], recreate_on_collision=True)
            if len(content(server, name)) != len(source):
                raise SystemExit(f"{name} : copie incomplete")
            print(f"{name} : {len(source)} elements copies")
    finally:
        local.close()
        server.close()


if __name__ == "__main__":
    main()
