import maintidoc_anass.core.hf_compat  # noqa: F401

import time
from dataclasses import asdict
from maintidoc_anass.orchestration import maintenance_agent
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from maintidoc_anass.core.store import get_client
from maintidoc_anass.orchestration.doc_agent import generate_answer
from maintidoc_anass.orchestration.state import MaintiState
from maintidoc_anass.orchestration.supervisor import detect_equipment, supervisor
from maintidoc_anass.retrieval.hybrid import hybrid_search

WORKERS = ("clarification", "documentation", "maintenance", "validation")
_client = None


def _get_client():
    global _client
    if _client is None:
        _client = get_client()
    return _client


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
    start = time.time()
    result = generate_answer(state["question"], hits)
    status = "refus" if result.refused else f"{len(result.citations)} citation(s) verifiee(s)"
    labels = [h.label or h.element_id.split("_", 1)[1] for h in hits]
    return {
        "hits": [asdict(h) for h in hits],
        "doc_answer": result.answer,
        "sources": result.sources,
        "doc_refused": result.refused,
        "trace": [
            f"documentation : passages {labels}",
            f"documentation : {status}, {result.attempts} essai(s), {time.time() - start:.1f} s"
            + (f", problemes : {result.problems}" if result.problems else ""),
        ],
    }


def maintenance_node(state: MaintiState) -> dict:
    result = maintenance_agent.run(
        state["question"], state["equipment"], state["intent"],
        state.get("doc_answer") or "", state.get("doc_refused", False), state.get("sources", []),
    )
    return {
        "history": result["history"],
        "open_tickets": result["open_tickets"],
        "duplicate": result["duplicate"],
        "ticket_draft": result["draft"],
        "trace": [
            f"maintenance : {len(result['history'])} antecedent(s), "
            f"{len(result['open_tickets'])} ticket(s) ouvert(s), "
            f"doublon={'oui' if result['duplicate'] else 'non'}, "
            f"brouillon={'oui' if result['draft'] else 'non'}"
        ],
    }



def validation_node(state: MaintiState) -> dict:
    decision = interrupt({"type": "validation", "ticket": state["ticket_draft"]})
    approved = str(decision).strip().lower() in {"oui", "o", "yes", "valider"}
    return {
        "approved": approved,
        "trace": [f"validation humaine : {'acceptee' if approved else 'refusee'}"],
    }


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
        if state.get("ticket_draft"):
            parts.append("Ticket : " + ("valide, creation via MCP (ticket 4)" if state.get("approved") else "non cree (refuse)"))
        text = "\n".join(parts)
    return {"final_answer": text, "trace": ["final"]}


def build_graph():
    g = StateGraph(MaintiState)
    g.add_node("superviseur", supervisor)
    g.add_node("clarification", clarification_node)
    g.add_node("documentation", documentation_node)
    g.add_node("maintenance", maintenance_node)
    g.add_node("validation", validation_node)
    g.add_node("final", final_node)

    g.add_edge(START, "superviseur")
    g.add_conditional_edges(
        "superviseur", lambda s: s["next"], {n: n for n in (*WORKERS, "final")}
    )
    for node in WORKERS:
        g.add_edge(node, "superviseur")  # chaque noeud rend la main au superviseur
    g.add_edge("final", END)
    return g.compile(checkpointer=InMemorySaver())


def run(graph, thread: str, question: str, groups: list[str], answers: list[str]) -> None:
    config = {"configurable": {"thread_id": thread}}
    print(f"\n=== {question}  (groupes : {groups})")
    result = graph.invoke({"question": question, "groups": groups}, config)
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
    tech, resp = ["technicien"], ["responsable"]
    run(graph, "t1", "Que signifie le code AL-01 sur la baie SAN ?", tech, [])
    run(graph, "t2", "Que signifie le code AL-01 ?", tech, ["l'onduleur"])
    run(graph, "t3", "Le disque B03 est en defaut, que faire ?", tech, ["oui"])
    run(graph, "t4", "Le module B2 a-t-il un antecedent ?", tech, [])
    run(graph, "t5", "Quelle est la marque des batteries de l'onduleur ?", tech, [])
    run(graph, "t6", "Sur la baie SAN, quand faut-il escalader une alerte critique ?", resp, [])
    run(graph, "t7", "Sur la baie SAN, quand faut-il escalader une alerte critique ?", tech, [])
    run(graph, "t8", "Quels sont les antecedents de la baie SAN ?", tech, [])
    run(graph, "t9", "Le module B3 a-t-il un antecedent ?", tech, [])
    run(graph, "t10", "Quelque chose ne va pas", tech, ["je ne sais pas", "aucune idee"])    
    if _client is not None:
        _client.close()