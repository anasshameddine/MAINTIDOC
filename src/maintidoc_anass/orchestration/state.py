import operator
from typing import Annotated, Literal, TypedDict

Route = Literal["clarification", "documentation", "maintenance", "validation", "creation", "final"]
Intent = Literal["question", "incident", "history"]


class TicketDraft(TypedDict):
    equipment_id: str
    title: str
    description: str
    sources: list[str]


class MaintiState(TypedDict, total=False):
    # entree
    question: str
    groups: list[str]
    user: str
    image_path: str | None
    lang: str  # "fr" ou "en", detectee a la premiere question
    # contexte compris par le superviseur
    equipment: str | None
    intent: Intent
    clarification: str | None
    clarifications: int
    # resultats des agents
    hits: list[dict]
    doc_answer: str | None
    sources: list[str]
    doc_refused: bool
    history: list[dict] | None
    open_tickets: list[dict]
    duplicate: bool
    ticket_draft: TicketDraft | None
    # validation humaine et creation
    approved: bool | None
    approval_token: str | None  # emis par l'application, jamais par un agent
    ticket_id: str | None
    ticket_error: str | None
    # controle
    steps: int
    next: Route
    trace: Annotated[list[str], operator.add]  # chaque noeud ajoute sa ligne
    final_answer: str