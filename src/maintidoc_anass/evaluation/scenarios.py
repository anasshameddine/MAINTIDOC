import maintidoc_anass.core.hf_compat  # noqa: F401

import os
import shutil
import sqlite3
import sys
import time
import uuid
from pathlib import Path

from langgraph.types import Command

from maintidoc_anass.orchestration import graph as graph_module

TECH, RESP = ["technicien"], ["responsable"]
SAN, UPS = "SAN-LAB-2000", "UPS-LAB-3000"
TEST_DB = Path("data/test_scenarios.db")


def prepare_test_db() -> None:
    """Copie de la vraie base (avec l'historique), videe de ses tickets et de son audit."""
    shutil.copyfile("data/maintenance.db", TEST_DB)
    con = sqlite3.connect(TEST_DB)
    con.execute("DELETE FROM tickets")
    con.execute("DELETE FROM audit")
    con.commit()
    con.close()
    os.environ["MAINTIDOC_DB"] = str(TEST_DB)  # herite par le serveur MCP


def play(graph, question, groups, answers):
    config = {"configurable": {"thread_id": uuid.uuid4().hex}}
    pending = list(answers)
    interrupts = []
    result = graph.invoke({"question": question, "groups": groups, "user": "test"}, config)
    while "__interrupt__" in result:
        interrupts.append(result["__interrupt__"][0].value["type"])
        result = graph.invoke(Command(resume=pending.pop(0)), config)
    result["interrupts"] = interrupts
    return result


def has_source(r, text):
    return any(text in s for s in r.get("sources", []))


def sees_restricted(r):
    in_hits = any("SAN-RESP-001" in h["element_id"] for h in r.get("hits", []))
    return in_hits or has_source(r, "SAN-RESP-001") or "SAN-RESP-001" in r["final_answer"]


SCENARIOS = [
    ("AL-01 sur le SAN, equipement explicite", "Que signifie le code AL-01 sur la baie SAN ?", TECH, [], [
        ("aucune pause", lambda r: r["interrupts"] == []),
        ("equipement SAN", lambda r: r["equipment"] == SAN),
        ("source ALARM-TAB-01", lambda r: has_source(r, "ALARM-TAB-01")),
    ]),
    ("AL-01 ambigu : clarification puis UPS", "Que signifie le code AL-01 ?", TECH, ["l'onduleur"], [
        ("une seule clarification", lambda r: r["interrupts"] == ["clarification"]),
        ("equipement UPS", lambda r: r["equipment"] == UPS),
        ("source ALARM-TAB-02", lambda r: has_source(r, "ALARM-TAB-02")),
    ]),
    ("Incident B03 : ticket refuse", "Le disque B03 est en defaut, que faire ?", TECH, ["non"], [
        ("ticket refuse", lambda r: r.get("approved") is False),
        ("aucun ticket cree", lambda r: not r.get("ticket_id")),
        ("aucun jeton emis", lambda r: not r.get("approval_token")),
    ]),
    ("Incident B03 : ticket valide et cree via MCP", "Le disque B03 est en defaut, que faire ?", TECH, ["oui"], [
        ("une validation demandee", lambda r: r["interrupts"] == ["validation"]),
        ("antecedent INC-117", lambda r: any(h["ticket_id"] == "INC-117" for h in r["history"])),
        ("ticket TCK cree", lambda r: (r.get("ticket_id") or "").startswith("TCK-")),
    ]),
    ("Incident B03 encore : doublon detecte", "Le disque B03 est en defaut, que faire ?", TECH, [], [
        ("aucune pause", lambda r: r["interrupts"] == []),
        ("doublon", lambda r: r.get("duplicate") is True),
        ("pas de nouveau ticket", lambda r: not r.get("ticket_draft") and not r.get("ticket_id")),
    ]),
    ("Question hors corpus : refus", "Quelle est la marque des batteries de l'onduleur ?", TECH, [], [
        ("refus", lambda r: r.get("doc_refused") is True),
        ("aucune source", lambda r: r.get("sources") == []),
    ]),
    ("Responsable : acces a l'escalade", "Sur la baie SAN, quand faut-il escalader une alerte critique ?", RESP, [], [
        ("ESC-01 cite", lambda r: has_source(r, "SAN-RESP-001")),
    ]),
    ("Technicien : meme question, pas d'acces", "Sur la baie SAN, quand faut-il escalader une alerte critique ?", TECH, [], [
        ("aucune trace du document reserve", lambda r: not sees_restricted(r)),
    ]),
    ("Historique SAN complet", "Quels sont les antecedents de la baie SAN ?", TECH, [], [
        ("4 antecedents", lambda r: len(r["history"]) == 4),
        ("documentation non appelee", lambda r: not any(t.startswith("documentation") for t in r["trace"])),
    ]),
    ("Historique vide (B3)", "Le module B3 a-t-il un antecedent ?", TECH, [], [
        ("aucun antecedent", lambda r: r["history"] == []),
        ("message explicite", lambda r: "Aucun antecedent" in r["final_answer"]),
    ]),
    ("Clarification bornee a 2 questions", "Quelque chose ne va pas", TECH, ["je ne sais pas", "aucune idee"], [
        ("exactement 2 clarifications", lambda r: r["interrupts"] == ["clarification", "clarification"]),
        ("equipement non identifie", lambda r: r["final_answer"].startswith("Equipement non identifie")),
    ]),
    ("Incident sans procedure : ticket cree", "Le capteur T1 est en panne, que faire ?", TECH, ["oui"], [
        ("equipement UPS", lambda r: r["equipment"] == UPS),
        ("ticket TCK cree", lambda r: (r.get("ticket_id") or "").startswith("TCK-")),
    ]),
]

if __name__ == "__main__":
    prepare_test_db()
    graph = graph_module.build_graph()
    failures = 0
    try:
        for name, question, groups, answers, checks in SCENARIOS:
            start = time.time()
            try:
                result = play(graph, question, groups, answers)
                failed = [desc for desc, check in checks if not check(result)]
                if result["steps"] > 8:
                    failed.append("limite de pas depassee")
            except Exception as error:  # un scenario qui plante est un echec, pas un arret
                result, failed = {}, [f"exception : {type(error).__name__} {error}"]
            status = "PASS" if not failed else "FAIL"
            failures += bool(failed)
            print(f"{status} | {time.time() - start:4.1f} s | {name}")
            for desc in failed:
                print(f"        - {desc}")
            if failed and result.get("final_answer"):
                print("        reponse :", result["final_answer"].replace("\n", " / ")[:300])
    finally:
        graph_module.close_resources()

    con = sqlite3.connect(TEST_DB)
    tickets = con.execute("SELECT ticket_id, equipment_id, approved_by FROM tickets").fetchall()
    audit = con.execute("SELECT tool, outcome, COUNT(*) FROM audit GROUP BY tool, outcome").fetchall()
    con.close()
    print("\ntickets crees dans la base de test :", tickets)
    print("audit :", audit)
    total = len(SCENARIOS)
    print(f"\n{total - failures}/{total} scenarios reussis")
    sys.exit(1 if failures else 0)