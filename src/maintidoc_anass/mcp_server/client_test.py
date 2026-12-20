import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

from maintidoc_anass.mcp_server.approval import issue_token

TEST_DB = Path("data/test_maintenance.db")
DRAFT = {
    "equipment_id": "SAN-LAB-2000",
    "title": "Disque B03 en defaut",
    "description": "Verifier le groupe de protection.",
    "sources": ["SAN-MAN-001 p.4 (texte)"],
}


def text(result) -> str:
    return result.content[0].text


async def main() -> None:
    TEST_DB.unlink(missing_ok=True)
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "maintidoc_anass.mcp_server.server"],
        cwd=str(Path.cwd()),
        env={**os.environ, "MAINTIDOC_DB": str(TEST_DB)},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("outils :", [t.name for t in tools.tools])

            r = await session.call_tool("get_equipment_history", {"equipment_id": "SAN-LAB-2000"})
            print("historique (base de test vide) :", json.loads(text(r)))

            r = await session.call_tool("get_open_tickets", {"equipment_id": "SATELLITE-9"})
            print("equipement inconnu -> erreur :", r.is_error, "|", text(r))

            r = await session.call_tool("create_ticket", {**DRAFT, "approval_token": "invente.par.agent"})
            print("jeton invente -> erreur :", r.is_error, "|", text(r))

            token = issue_token(DRAFT, approved_by="anass")
            r1 = await session.call_tool("create_ticket", {**DRAFT, "approval_token": token})
            r2 = await session.call_tool("create_ticket", {**DRAFT, "approval_token": token})
            print("creation :", json.loads(text(r1)))
            print("rejeu du meme jeton :", json.loads(text(r2)))

            r = await session.call_tool("get_open_tickets", {"equipment_id": "SAN-LAB-2000"})
            print("tickets ouverts :", [t["ticket_id"] for t in json.loads(text(r))["tickets"]])


if __name__ == "__main__":
    asyncio.run(main())