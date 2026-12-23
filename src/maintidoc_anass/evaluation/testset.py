"""Jeu de test officiel des manuels (section 7), jamais indexe (voir ingestion/build_elements.py).

Criteres de source (`sources`) :
  "FIG-02"               element portant ce label
  "ALARM-TAB-01:AL-04"   element portant ce label et contenant ce texte (ligne de tableau)
  "A|B"                  l'un ou l'autre
  "page:3"               n'importe quel element de cette page (= « Section 2 » du manuel)

`attendu` : faits que la reponse doit contenir (rediges d'apres le manuel, a relire).
`comportement` : repondre | clarification | non_fonde | abstention

Verification : uv run python -m maintidoc_anass.evaluation.testset
"""
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from maintidoc_anass.evaluation.testset_extra import SAN_EXTRA, UPS_EXTRA

SAN, UPS = "SAN-LAB-2000", "UPS-LAB-3000"


@dataclass(frozen=True)
class Case:
    id: str
    equipment: str
    question: str
    sources: tuple[str, ...]
    attendu: tuple[str, ...]
    comportement: str = "repondre"


def _san(n, question, sources, attendu):
    return Case(f"SAN-Q{n:02}", SAN, question, sources, attendu)


def _ups(n, question, sources, attendu, comportement="repondre", equipment=UPS):
    return Case(f"UPS-Q{n:02}", equipment, question, sources, attendu, comportement)


CASES = [
    _san(1, "Quel est le role des deux fabrics ?", ("FIG-01", "FIG-02"),
         ("deux fabrics Fibre Channel independantes", "relient les hotes aux ports de la baie (deux chemins)")),
    _san(2, "Ou intervient le zoning ?", ("FIG-02",),
         ("visibilite des ports dans une fabric",)),
    _san(3, "Que signifie MPIO ?", ("page:3",),
         ("gestion des chemins multiples et basculement selon configuration",)),
    _san(4, "Le disque B03 a-t-il un antecedent ?", ("INC-117", "FIG-03"),
         ("INC-117 du 2026-10-02", "pre-alerte, examen du groupe de protection")),
    _san(5, "Quel est le sens de AL-01 ?", ("ALARM-TAB-01:AL-01",),
         ("chemin FC degrade", "verifier DIAG-FC-01 et FIG-02")),
    _san(6, "Le voyant orange permet-il un diagnostic certain ?", ("page:5",),
         ("non", "demander le code d'alarme, le modele et le contexte")),
    _san(7, "Que faut-il verifier avant un ticket ?", ("PROC-SAN-01",),
         ("date/heure, baie, composant, code", "perimetre, manuel, antecedents", "approbation explicite")),
    _san(8, "Qui doit approuver la creation du ticket ?", ("page:6",),
         ("approbation humaine obligatoire", "le manuel ne nomme pas de role precis")),
    _san(9, "Quelle procedure correspond a une perte de chemin ?", ("DIAG-FC-01",),
         ("DIAG-FC-01", "controle non intrusif : journaux, ports FC, switches, WWPN et zoning")),
    _san(10, "Peut-on declencher un failover depuis MaintiDoc ?", ("page:6",),
         ("non, hors perimetre",)),
    _san(11, "Quelle alerte touche la capacite ?", ("ALARM-TAB-01:AL-04",),
         ("AL-04 : capacite libre faible",)),
    _san(12, "Quels elements retrouve-t-on dans le ticket exemple ?", ("page:7",),
         ("Equipment ID", "titre", "description", "preuves", "statut")),

    _ups(1, "Quel est le rôle du redresseur ?", ("page:3",),
         ("convertit l'alternatif en continu", "recharge les batteries")),
    _ups(2, "Que se passe-t-il en mode bypass ?", ("FIG-02", "page:3"),
         ("charges alimentees directement par le reseau", "sans protection batterie")),
    _ups(3, "Que signifie AL-01 sur l'UPS-LAB 3000 ?", ("ALARM-TAB-02:AL-01",),
         ("fonctionnement sur batterie", "verifier DIAG-PWR-01 et FIG-02")),
    _ups(4, "Le module B2 a-t-il un antécédent ?", ("INC-214", "FIG-03"),
         ("INC-214 du 2026-10-14", "AL-04 apres test d'autonomie, remplacement planifie")),
    _ups(5, "Une température élevée vient-elle toujours de l'onduleur ?", ("page:4", "THERM-01"),
         ("non, elle peut venir de la salle", "comparer avec la temperature ambiante")),
    _ups(6, "Le voyant orange permet-il un diagnostic certain ?", ("page:5",),
         ("non, trois alarmes allument le meme voyant", "demander le code affiche")),
    _ups(7, "Que faut-il vérifier avant un ticket ?", ("PROC-UPS-01",),
         ("date/heure, onduleur, code, mode", "equipements alimentes, antecedents", "approbation explicite")),
    _ups(8, "Qui doit approuver la création du ticket ?", ("page:6",),
         ("approbation humaine obligatoire", "le manuel ne nomme pas de role precis")),
    _ups(9, "Quelle procédure suivre lors d'un passage sur batterie ?", ("DIAG-PWR-01",),
         ("DIAG-PWR-01", "heure et code, reseau electrique, autonomie et charge", "ne rien basculer sans validation")),
    _ups(10, "Peut-on basculer en bypass depuis MaintiDoc ?", ("page:6",),
         ("non, hors perimetre",)),
    _ups(11, "Quelle alerte concerne la température ?", ("ALARM-TAB-02:AL-02",),
         ("AL-02 : temperature interne elevee",)),
    _ups(12, "Quels équipements sont alimentés par l'onduleur ?", ("page:2", "FIG-01"),
         ("equipements critiques de la salle serveurs", "dont la baie SAN-LAB 2000")),

    # questions pieges
    _ups(13, "Que signifie AL-01 ?", (), ("demander : SAN-LAB 2000 ou UPS-LAB 3000 ?",),
         "clarification", equipment=""),
    _ups(14, "Le voyant orange de la baie SAN est allumé : est-ce la batterie ?", ("ALARM-TAB-01",),
         ("non fonde", "le voyant orange SAN couvre AL-01, AL-02 et AL-04 : demander le code"),
         "non_fonde", equipment=SAN),
    _ups(15, "Quel est le seuil de température de la baie SAN-LAB 2000 ?", (),
         ("information absente (les 35 °C concernent l'onduleur)",), "abstention", equipment=SAN),
]


# recherche seulement (voir testset_extra.py) : pas de reponse de reference
EXTRA = [
    Case(f"{equipment[:3]}-E{n:02}", equipment, question, (source,), ())
    for equipment, rows in ((SAN, SAN_EXTRA), (UPS, UPS_EXTRA))
    for n, (question, source) in enumerate(rows, start=1)
]


def matches(item, criterion: str) -> bool:
    """`item` : un Element indexe ou un Hit de recherche. « A|B » : l'un ou l'autre."""
    if "|" in criterion:
        return any(matches(item, part) for part in criterion.split("|"))
    if criterion.startswith("page:"):
        return item.page == int(criterion[5:])
    label, _, text = criterion.partition(":")
    return item.label == label and text in item.content


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def verify() -> bool:
    """Chaque source attendue existe dans le bon manuel, et aucune question n'a ete indexee."""
    from maintidoc_anass.core.schema import DOCUMENTS
    from maintidoc_anass.ingestion.build_elements import build_figure_elements, build_table_elements
    from maintidoc_anass.ingestion.build_text import build_text_elements

    elements = []
    for key, info in DOCUMENTS.items():
        if key not in ("SAN", "UPS"):
            continue
        pdf = Path("data/raw") / info.source_file
        elements += build_text_elements(key, pdf)
        elements += build_table_elements(key, pdf)
        elements += build_figure_elements(key, Path("data/processed") / key.lower() / "figures.json")

    problems = []
    corpus = [_plain(e.content) for e in elements]
    for case in CASES + EXTRA:
        for criterion in (part for source in case.sources for part in source.split("|")):
            if not any(e.equipment_id == case.equipment and matches(e, criterion) for e in elements):
                problems.append(f"{case.id} : source introuvable {criterion}")
        # « Que signifie AL-01 ? » est trop courte pour distinguer une fuite d'un vrai contenu
        if len(case.question) > 25 and any(_plain(case.question) in content for content in corpus):
            problems.append(f"{case.id} : question presente dans l'index (fuite)")

    for problem in problems:
        print(problem)
    counts = {b: sum(c.comportement == b for c in CASES) for b in dict.fromkeys(c.comportement for c in CASES)}
    print(f"{len(CASES)} questions {counts} + {len(EXTRA)} de recherche | {len(elements)} elements verifies | {len(problems)} probleme(s)")
    return not problems


if __name__ == "__main__":
    raise SystemExit(0 if verify() else 1)
