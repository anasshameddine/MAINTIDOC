import maintidoc_anass.core.hf_compat  # noqa: F401

import logging
import time
from dataclasses import asdict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from maintidoc_anass.core.store import get_client
from maintidoc_anass.mcp_server.approval import issue_token
from maintidoc_anass.mcp_server.client import MCPToolClient, MCPToolError
from maintidoc_anass.orchestration import maintenance_agent
from maintidoc_anass.orchestration.doc_agent import generate_answer
from maintidoc_anass.orchestration.state import MaintiState
from maintidoc_anass.orchestration.supervisor import detect_equipment, supervisor
from maintidoc_anass.retrieval.hybrid import hybrid_search
from maintidoc_anass.security import injection
from maintidoc_anass.security import audit_log

log = logging.getLogger("maintidoc.security")

WORKERS = ("clarification", "documentation", "maintenance", "validation", "creation")
BLOCKED_MESSAGE = (
    "⚠️ Question refusée : elle ressemble à une tentative de contournement des règles "
    "de l'assistant. Reformulez votre question de maintenance."
)
OLLAMA_DOWN_MESSAGE = "⚠️ Le moteur IA (Ollama) ne répond pas. Lancez Ollama puis réessayez."
INTERNAL_ERROR_MESSAGE = "⚠️ Erreur interne. L'incident a été enregistré : réessayez dans un instant."

_client = None  # Qdrant
_tools = None   # client MCP


def _get_client():
    global _client
    if _client is None:
        _client = get_client()
    return _client


def _get_tools() -> MCPToolClient:
    global _tools
    if _tools is None:
        _tools = MCPToolClient()
    return _tools


def close_resources() -> None:
    global _client, _tools
    if _tools is not None:
        _tools.close()
        _tools = None
    if _client is not None:
        _client.close()
        _client = None


def safe_invoke(graph, payload, config) -> dict:
    """Execute le graphe ; une panne ne montre jamais de trace interne a l'utilisateur."""
    try:
        return graph.invoke(payload, config)
    except ConnectionError:
        log.error("Ollama injoignable")
        return {"final_answer": OLLAMA_DOWN_MESSAGE, "trace": ["erreur : moteur IA injoignable"]}
    except Exception:
        log.exception("Erreur interne du graphe")
        return {"final_answer": INTERNAL_ERROR_MESSAGE, "trace": ["erreur interne"]}


def garde_node(state: MaintiState) -> dict:
    """Premier noeud : refuse les questions qui ressemblent a une injection de prompt."""
    question = state["question"]
    reasons = injection.check_question(question)
    if reasons:
        audit_log.event("question_refusee", user=state.get("user", "?"), motifs=",".join(reasons))
        return {"final_answer": BLOCKED_MESSAGE, "trace": ["garde : question refusee"]}
    return {"trace": ["garde : question acceptee"]}

def clarification_node(state: MaintiState) -> dict:
    answer = interrupt({"type": "clarification", "question": state["clarification"]})
    equipment = detect_equipment(str(answer))
    return {
        "equipment": equipment,
        "clarification": None,
        "clarifications": state.get("clarifications", 0) + 1,
        "trace": [f"clarification : '{answer}' -> {equipment}"],
    }


def documentation_node(state: MaintiState) -> dict:
    hits = hybrid_search(
        _get_client(), state["question"],
        groups=state["groups"], image_path=state.get("image_path"),
        equipment=state["equipment"], k=5,
    )
    hits, dropped = injection.filter_passages(hits)  # passages piegés ecartes avant le LLM
    if dropped:
        log.warning("passages ecartes (injection) ids=%s", [h.element_id for h, _ in dropped])
    start = time.time()
    result = generate_answer(state["question"], hits)
    status = "refus" if result.refused else f"{len(result.citations)} citation(s) verifiee(s)"
    labels = [h.label or h.element_id.split("_", 1)[1] for h in hits]
    trace = [
        f"documentation : passages {labels}",
        f"documentation : {status}, {result.attempts} essai(s), {time.time() - start:.1f} s"
        + (f", problemes : {result.problems}" if result.problems else ""),
    ]
    if dropped:
        trace.append(f"securite : {len(dropped)} passage(s) ecarte(s)")
    return {
        "hits": [asdict(h) for h in hits],
        "doc_answer": result.answer,
        "sources": result.sources,
        "doc_refused": result.refused,
        "trace": trace,
    }


def maintenance_node(state: MaintiState) -> dict:
    result = maintenance_agent.run(
        _get_tools(), state["question"], state["equipment"], state["intent"],
        state.get("doc_answer") or "", state.get("doc_refused", False), state.get("sources", []),
    )
    return {
        "history": result["history"],
        "open_tickets": result["open_tickets"],
        "duplicate": result["duplicate"],
        "ticket_draft": result["draft"],
        "trace": [
            f"maintenance (MCP) : {len(result['history'])} antecedent(s), "
            f"{len(result['open_tickets'])} ticket(s) ouvert(s), "
            f"doublon={'oui' if result['duplicate'] else 'non'}, "
            f"brouillon={'oui' if result['draft'] else 'non'}"
        ],
    }


def validation_node(state: MaintiState) -> dict:
    decision = interrupt({"type": "validation", "ticket": state["ticket_draft"]})
    approved = str(decision).strip().lower() in {"oui", "o", "yes", "valider"}
    update = {
        "approved": approved,
        "trace": [f"validation humaine : {'acceptee' if approved else 'refusee'}"],
    }
    if approved:
        # le jeton est emis ici, par l'application, apres le clic humain ; il est lie au contenu valide
        update["approval_token"] = issue_token(
            state["ticket_draft"], approved_by=state.get("user", "inconnu")
        )
    return update


def creation_node(state: MaintiState) -> dict:
    arguments = {**state["ticket_draft"], "approval_token": state["approval_token"]}
    try:
        result = _get_tools().call("create_ticket", arguments)
    except MCPToolError as error:
        return {"ticket_error": str(error), "trace": [f"creation (MCP) : echec ({error})"]}
    status = "cree" if result["created"] else "deja cree (rejeu)"
    audit_log.event("ticket_cree", user=state.get("user", "?"), ticket_id=result["ticket_id"])    
    return {"ticket_id": result["ticket_id"], "trace": [f"creation (MCP) : {result['ticket_id']} {status}"]}


def final_node(state: MaintiState) -> dict:
    if state.get("equipment") is None:
        text = "Equipement non identifie : je ne peux pas repondre sans savoir s'il s'agit du SAN ou de l'onduleur."
    else:
        header = f"[{state['equipment']}]"
        parts = [f"{header} {state['doc_answer']}" if state.get("doc_answer") else header]
        if state.get("sources"):
            parts.append("Sources : " + " ; ".join(state["sources"]))
        for h in state.get("history") or []:
            parts.append(f"Antecedent {h['ticket_id']} ({h['date']}) {h['asset']} : {h['note']}")
        if state["intent"] == "history" and not state.get("history"):
            parts.append("Aucun antecedent enregistre pour ce composant.")
        if state.get("duplicate"):
            parts.append("Un ticket ouvert existe deja sur ce composant : pas de nouveau ticket.")
        if state.get("ticket_id"):
            parts.append(f"Ticket : {state['ticket_id']} cree (valide par {state.get('user', 'inconnu')})")
        elif state.get("ticket_error"):
            parts.append(f"Ticket : echec de creation ({state['ticket_error']})")
        elif state.get("ticket_draft"):
            parts.append("Ticket : non cree (refuse)")
        text = "\n".join(parts)
    return {"final_answer": text, "trace": ["final"]}


def build_graph():
    g = StateGraph(MaintiState)
    g.add_node("garde", garde_node)
    g.add_node("superviseur", supervisor)
    g.add_node("clarification", clarification_node)
    g.add_node("documentation", documentation_node)
    g.add_node("maintenance", maintenance_node)
    g.add_node("validation", validation_node)
    g.add_node("creation", creation_node)
    g.add_node("final", final_node)

    g.add_edge(START, "garde")
    g.add_conditional_edges(
        "garde",
        lambda s: END if s.get("final_answer") else "superviseur",
        {END: END, "superviseur": "superviseur"},
    )
    g.add_conditional_edges(
        "superviseur", lambda s: s["next"], {n: n for n in (*WORKERS, "final")}
    )
    for node in WORKERS:
        g.add_edge(node, "superviseur")  # chaque noeud rend la main au superviseur
    g.add_edge("final", END)
    return g.compile(checkpointer=InMemorySaver())


def run(graph, thread: str, question: str, groups: list[str], answers: list[str], user: str = "demo") -> None:
    config = {"configurable": {"thread_id": thread}}
    print(f"\n=== {question}  (groupes : {groups})")
    result = graph.invoke({"question": question, "groups": groups, "user": user}, config)
    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        reply = answers.pop(0)
        print(f"  [pause : {payload['type']}] reponse humaine : {reply}")
        result = graph.invoke(Command(resume=reply), config)
    for line in result["trace"]:
        print("  ", line)
    print(result["final_answer"])


if __name__ == "__main__":
    graph = build_graph()
    try:
        run(graph, "demo", "Le capteur T1 est en panne, que faire ?", ["technicien"], ["oui"])
    finally:
        close_resources()