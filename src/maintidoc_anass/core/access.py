from qdrant_client import models

KNOWN_GROUPS = {"technicien", "responsable"}


def build_filter(groups: list[str], equipment: str | None = None) -> models.Filter:
    """Filtre Qdrant appliqué DANS la requête : les éléments non autorisés
    ne sortent jamais, même comme candidats."""
    groups = [g for g in groups if g in KNOWN_GROUPS]
    if not groups:
        raise PermissionError("Aucun groupe autorise : recherche refusee.")
    must = [
        models.FieldCondition(key="access_groups", match=models.MatchAny(any=groups))
    ]
    if equipment:
        must.append(
            models.FieldCondition(key="equipment_id", match=models.MatchValue(value=equipment))
        )
    return models.Filter(must=must)