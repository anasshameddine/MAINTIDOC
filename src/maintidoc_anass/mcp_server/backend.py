import json
import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path("data/maintenance.db")


def _connect() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE IF NOT EXISTS history ("
        "ticket_id TEXT PRIMARY KEY, equipment_id TEXT, date TEXT, asset TEXT, note TEXT)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS tickets ("
        "ticket_id TEXT PRIMARY KEY, equipment_id TEXT, title TEXT, description TEXT, "
        "sources TEXT, status TEXT, created_at TEXT)"
    )
    return con


def get_equipment_history(equipment_id: str, asset: str | None = None) -> list[dict]:
    """Interventions passees d'un equipement, filtrables sur un composant (ex. B03)."""
    with closing(_connect()) as con:
        rows = con.execute(
            "SELECT ticket_id, date, asset, note FROM history WHERE equipment_id = ? ORDER BY date DESC",
            (equipment_id,),
        ).fetchall()
    result = [dict(r) for r in rows]
    if asset:
        result = [r for r in result if asset.lower() in (r["asset"] or "").lower()]
    return result


def get_open_tickets(equipment_id: str) -> list[dict]:
    with closing(_connect()) as con:
        rows = con.execute(
            "SELECT ticket_id, title, description, sources, created_at FROM tickets "
            "WHERE equipment_id = ? AND status = 'open' ORDER BY created_at DESC",
            (equipment_id,),
        ).fetchall()
    return [{**dict(r), "sources": json.loads(r["sources"])} for r in rows]