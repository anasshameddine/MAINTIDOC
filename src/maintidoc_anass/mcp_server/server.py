from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from maintidoc_anass.mcp_server import backend
from maintidoc_anass.mcp_server.approval import ApprovalError

EQUIPMENTS = {"SAN-LAB-2000", "UPS-LAB-3000"}
MAX_TITLE, MAX_DESCRIPTION, MAX_SOURCES = 200, 2000, 10

mcp = MCPServer("maintidoc-maintenance", log_level="WARNING")


def _check_equipment(equipment_id: str) -> None:
    if equipment_id not in EQUIPMENTS:
        raise ToolError(f"equipement inconnu : {equipment_id}")


@mcp.tool()
def get_equipment_history(equipment_id: str, asset: str | None = None) -> dict:
    """Historique des interventions d'un equipement (SAN-LAB-2000 ou UPS-LAB-3000),
    filtrable sur un composant, par exemple B03 ou B2."""
    _check_equipment(equipment_id)
    return {"history": backend.get_equipment_history(equipment_id, asset, actor="mcp")}


@mcp.tool()
def get_open_tickets(equipment_id: str) -> dict:
    """Tickets encore ouverts sur un equipement."""
    _check_equipment(equipment_id)
    return {"tickets": backend.get_open_tickets(equipment_id, actor="mcp")}


@mcp.tool()
def create_ticket(equipment_id: str, title: str, description: str,
                  sources: list[str], approval_token: str) -> dict:
    """Cree un ticket de maintenance. Exige un approval_token delivre par l'application
    apres validation humaine : il ne peut pas etre fabrique par l'agent.
    Idempotent : le meme jeton renvoie le meme ticket."""
    _check_equipment(equipment_id)
    if not title.strip() or len(title) > MAX_TITLE:
        raise ToolError(f"titre vide ou trop long (max {MAX_TITLE} caracteres)")
    if len(description) > MAX_DESCRIPTION or len(sources) > MAX_SOURCES:
        raise ToolError("description ou liste de sources trop longue")
    try:
        return backend.create_ticket(
            equipment_id, title, description, sources, approval_token, actor="mcp"
        )
    except ApprovalError as error:
        raise ToolError(f"creation refusee : {error}") from None


if __name__ == "__main__":
    mcp.run()  # transport stdio : ne jamais ecrire sur stdout dans ce processus