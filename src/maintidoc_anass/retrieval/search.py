"""Recherche utilisee par l'application : vecteurs, puis fusion avec le reranker adapte (ticket 6.4)."""
import logging

from maintidoc_anass.retrieval.fusion import rrf_fuse
from maintidoc_anass.retrieval.hit import Hit
from maintidoc_anass.retrieval.hybrid import hybrid_search
from maintidoc_anass.retrieval.rerank import ADAPTED, BASE, rerank

log = logging.getLogger("maintidoc.search")
CANDIDATES = 20  # passages reclasses par question


def search_passages(client, question: str, *, groups: list[str], equipment: str | None = None,
                    image_path=None, k: int = 5) -> list[Hit]:
    """Les k meilleurs passages autorises pour cet utilisateur."""
    if image_path is not None:  # le reranker ne lit que du texte : la photo garde la recherche hybride
        return hybrid_search(client, question, groups=groups, image_path=image_path, equipment=equipment, k=k)
    base = hybrid_search(client, question, groups=groups, equipment=equipment, k=CANDIDATES)
    try:
        reranked = rerank(question, base, top=CANDIDATES, model=ADAPTED if ADAPTED.exists() else BASE)
    except Exception:  # modele absent ou illisible : l'assistant continue avec la recherche seule
        log.exception("reranker indisponible, recherche simple")
        return base[:k]
    return rrf_fuse({"hybride": base, "rerank": reranked}, top=k)
