from contextlib import closing

from maintidoc_anass.core.store import TEXT_COLLECTION, get_client
from maintidoc_anass.mcp_server.backend import _connect


def parse_row(content: str) -> dict[str, str]:
    data = {}
    for part in content.split(" | "):
        key, _, value = part.partition(": ")
        data[key.strip()] = value.strip()
    return data


if __name__ == "__main__":
    client = get_client()
    points = client.scroll(TEXT_COLLECTION, limit=500, with_payload=True)[0]
    client.close()

    rows = []
    for p in points:
        pl = p.payload
        if pl["element_type"] == "table_row" and (pl["label"] or "").startswith("INC-"):
            d = parse_row(pl["content"])
            rows.append((
                d.get("Ticket"), pl["equipment_id"], d.get("Date", ""),
                d.get("Actif", ""), d.get("Observation / suite") or pl["content"],
            ))

    with closing(_connect()) as con, con:
        con.execute("DELETE FROM history")
        con.executemany("INSERT INTO history VALUES (?, ?, ?, ?, ?)", rows)
    print(f"{len(rows)} interventions chargees")
    for r in sorted(rows, key=lambda r: (r[1], r[2])):
        print("  ", r)