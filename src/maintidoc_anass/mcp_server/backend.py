import json
import sqlite3
import os
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from maintidoc_anass.mcp_server.approval import ApprovalError, verify_token

DB = Path(os.environ.get("MAINTIDOC_DB", "data/maintenance.db"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, isolation_level=None)  # transactions explicites
    con.row_factory = sqlite3.Row
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS history (
            ticket_id TEXT PRIMARY KEY, equipment_id TEXT, date TEXT, asset TEXT, note TEXT);
        CREATE TABLE IF NOT EXISTS tickets (
            ticket_id TEXT PRIMARY KEY, equipment_id TEXT, title TEXT, description TEXT,
            sources TEXT, status TEXT, created_at TEXT, approved_by TEXT,
            approval_nonce TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, tool TEXT, actor TEXT,
            equipment_id TEXT, ticket_id TEXT, outcome TEXT, detail TEXT);
        """
    )
    return con


def _audit(con, tool, actor, equipment_id, outcome, ticket_id=None, detail=""):
    con.execute(
        "INSERT INTO audit (ts, tool, actor, equipment_id, ticket_id, outcome, detail) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (_now(), tool, actor, equipment_id, ticket_id, outcome, detail),
    )


def get_equipment_history(equipment_id: str, asset: str | None = None, actor: str = "agent") -> list[dict]:
    """Interventions passees d'un equipement, filtrables sur un composant (ex. B03)."""
    with closing(_connect()) as con:
        rows = con.execute(
            "SELECT ticket_id, date, asset, note FROM history WHERE equipment_id = ? ORDER BY date DESC",
            (equipment_id,),
        ).fetchall()
        result = [dict(r) for r in rows]
        if asset:
            result = [r for r in result if asset.lower() in (r["asset"] or "").lower()]
        _audit(con, "get_equipment_history", actor, equipment_id, "ok", detail=f"{len(result)} resultat(s)")
    return result


def get_open_tickets(equipment_id: str, actor: str = "agent") -> list[dict]:
    with closing(_connect()) as con:
        rows = con.execute(
            "SELECT ticket_id, title, description, sources, created_at FROM tickets "
            "WHERE equipment_id = ? AND status = 'open' ORDER BY created_at DESC",
            (equipment_id,),
        ).fetchall()
        _audit(con, "get_open_tickets", actor, equipment_id, "ok", detail=f"{len(rows)} ticket(s)")
    return [{**dict(r), "sources": json.loads(r["sources"])} for r in rows]


def create_ticket(equipment_id: str, title: str, description: str, sources: list[str],
                  approval_token: str, actor: str = "agent") -> dict:
    """Cree un ticket SEULEMENT avec un jeton d'approbation humaine valide.
    Idempotent : le meme jeton renvoie le meme ticket."""
    draft = {"equipment_id": equipment_id, "title": title,
             "description": description, "sources": list(sources)}
    with closing(_connect()) as con:
        try:
            approval = verify_token(approval_token, draft)
        except ApprovalError as error:
            _audit(con, "create_ticket", actor, equipment_id, "refuse", detail=str(error))
            raise

        con.execute("BEGIN IMMEDIATE")  # verrou d'ecriture : pas de numero en double
        existing = con.execute(
            "SELECT ticket_id FROM tickets WHERE approval_nonce = ?", (approval["n"],)
        ).fetchone()
        if existing:
            con.execute("COMMIT")
            _audit(con, "create_ticket", actor, equipment_id, "rejeu", existing["ticket_id"])
            return {"ticket_id": existing["ticket_id"], "created": False}

        number = con.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] + 1
        ticket_id = f"TCK-{number:04d}"
        con.execute(
            "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, 'open', ?, ?, ?)",
            (ticket_id, equipment_id, title, description, json.dumps(draft["sources"]),
             _now(), approval["by"], approval["n"]),
        )
        con.execute("COMMIT")
        _audit(con, "create_ticket", actor, equipment_id, "cree", ticket_id,
               detail=f"valide par {approval['by']}")
    return {"ticket_id": ticket_id, "created": True}


def read_audit(limit: int = 20) -> list[dict]:
    with closing(_connect()) as con:
        rows = con.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]