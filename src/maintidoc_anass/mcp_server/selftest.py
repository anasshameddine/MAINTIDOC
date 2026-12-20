from pathlib import Path

from maintidoc_anass.mcp_server import backend
from maintidoc_anass.mcp_server.approval import ApprovalError, issue_token

backend.DB = Path("data/test_maintenance.db")
backend.DB.unlink(missing_ok=True)

DRAFT = {
    "equipment_id": "SAN-LAB-2000",
    "title": "Disque B03 en defaut",
    "description": "Verifier le groupe de protection.",
    "sources": ["SAN-MAN-001 p.4 (texte)"],
}
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'OK  ' if ok else 'FAIL'}  {name} {detail}")


def refused(token, draft) -> str | None:
    try:
        backend.create_ticket(**draft, approval_token=token)
    except ApprovalError as error:
        return str(error)
    return None


token = issue_token(DRAFT, approved_by="anass")
first = backend.create_ticket(**DRAFT, approval_token=token)
check("creation avec jeton valide", first["created"], str(first))

again = backend.create_ticket(**DRAFT, approval_token=token)
check("meme jeton : meme ticket, pas de doublon",
      not again["created"] and again["ticket_id"] == first["ticket_id"], str(again))

reason = refused(token, {**DRAFT, "title": "Remplacer tous les disques"})
check("contenu modifie apres validation : refuse", reason is not None, f"({reason})")

reason = refused("abc.def", DRAFT)
check("jeton invente : refuse", reason is not None, f"({reason})")

body, _ = token.split(".")
reason = refused(f"{body}.signaturebidon", DRAFT)
check("signature falsifiee : refuse", reason is not None, f"({reason})")

reason = refused(issue_token(DRAFT, "anass", ttl=-1), DRAFT)
check("jeton expire : refuse", reason is not None, f"({reason})")

second = backend.create_ticket(**DRAFT, approval_token=issue_token(DRAFT, "anass"))
check("nouvelle validation : nouveau ticket", second["ticket_id"] == "TCK-0002", str(second))

check("tickets ouverts", len(backend.get_open_tickets("SAN-LAB-2000")) == 2)

print("\nJournal d'audit (du plus recent au plus ancien) :")
for row in backend.read_audit(10):
    print(f"  {row['tool']:22} {row['outcome']:7} {row['ticket_id'] or '-':9} {row['detail']}")

print(f"\n{sum(results)}/{len(results)} controles reussis")