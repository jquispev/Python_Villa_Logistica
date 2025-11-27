import os
import requests
from dotenv import load_dotenv

load_dotenv("./.env")
api_key = os.getenv("API")
if not api_key:
    raise Exception("❌ No se encontró 'API' en el archivo .env")

URL = "https://api.monday.com/v2"
HEADERS = {
    "Authorization": api_key,
    "Content-Type": "application/json",
}

def es_subelementos(nombre: str) -> bool:
    """Detecta tableros de subelementos por el nombre."""
    n = (nombre or "").strip().casefold()
    return (
        n.startswith("subelementos de")
        or n.startswith("subitems of")
        or n.startswith("subitems de")
        or n.startswith("sub-items of")
        or n.startswith("sub-items de")
    )

def fetch_boards(limit=200):
    """Pagina por todos los tableros."""
    page = 1
    out = []
    while True:
        query = {
            "query": """
                query ($page: Int!, $limit: Int!) {
                  boards (page: $page, limit: $limit) {
                    id
                    name
                  }
                }
            """,
            "variables": {"page": page, "limit": limit},
        }
        resp = requests.post(URL, json=query, headers=HEADERS)
        resp.raise_for_status()
        data = resp.json()
        if "errors" in data:
            raise Exception(data["errors"])
        batch = data["data"]["boards"] or []
        out.extend(batch)
        if len(batch) < limit:
            break
        page += 1
    return out

boards = fetch_boards()

# Filtrar solo los que NO son subelementos
solo_principales = [b for b in boards if not es_subelementos(b.get("name", ""))]

# (Opcional) ordenar alfabéticamente
solo_principales.sort(key=lambda b: (b.get("name") or "").lower())

# Imprimir solo "id → nombre"
for b in solo_principales:
    print(f"{b['id']} → {b['name']}")
