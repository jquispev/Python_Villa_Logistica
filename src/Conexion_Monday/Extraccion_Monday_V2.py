import os
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dotenv import load_dotenv

# =============================
# Configuración base
# =============================
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

# Cargar API Key
load_dotenv("./.env")
api_key = os.getenv("API") or os.getenv("MONDAY_API")
if not api_key:
    raise Exception("❌ No se encontró 'API' (o 'MONDAY_API') en el entorno/.env")

# Conexión
URL = "https://api.monday.com/v2"
HEADERS = {"Authorization": api_key, "Content-Type": "application/json"}

# Session con pooling y reintentos (429/5xx + Retry-After)
session = requests.Session()
retry = Retry(
    total=6,
    backoff_factor=0.6,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods={"POST"},
    respect_retry_after_header=True,
)
adapter = HTTPAdapter(max_retries=retry, pool_connections=20, pool_maxsize=20)
session.mount("https://", adapter)

# =============================
# Core GraphQL
# =============================
def graphql(query: str, variables: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """POST a GraphQL con timeout, pooling y reintentos."""
    try:
        resp = session.post(
            URL,
            json={"query": query, "variables": variables or {}},
            headers=HEADERS,
            timeout=(5, 90),  # (connect, read)
        )
        resp.raise_for_status()
        data = resp.json()
        if "errors" in data and data["errors"]:
            # Levantar primer error para detectar incompatibilidades (p. ej., subitems embebidos)
            raise RuntimeError(data["errors"][0].get("message", str(data["errors"][0])))
        return data["data"]
    except requests.RequestException as e:
        logging.error(f"Error HTTP: {e}")
        raise

# =============================
# Parsing de valores de columna
# =============================
def parse_column_value(cv: Dict[str, Any]) -> str:
    """Devuelve el 'mejor texto' para una column_value de Monday (igual que tu versión)."""
    if not cv:
        return "N/A"
    if cv.get("text"):
        return cv["text"]
    raw = cv.get("value")
    if not raw:
        return "N/A"
    try:
        val = json.loads(raw)
    except Exception:
        return raw
    if isinstance(val, dict):
        if "label" in val:  # status/dropdown
            return val["label"]
        if "personsAndTeams" in val:  # people
            return ", ".join(p.get("name", "") for p in val["personsAndTeams"] if p.get("name"))
        if "date" in val and val.get("date"):
            return val["date"]
        if "text" in val:
            return val["text"]
        return json.dumps(val, ensure_ascii=False)
    if isinstance(val, list):
        return ", ".join(map(str, val))
    return str(val)

# =============================
# Extractor rápido (items + subitems)
# =============================
def get_board_dataframe(board_id: int, page_limit: int = 200) -> pd.DataFrame:
    """
    Extrae TODOS los items (y sus subitems) de un tablero Monday rápidamente.
    Devuelve el mismo esquema de columnas que tu función original.
    - Intenta traer subitems embebidos en cada página (0 llamadas extra).
    - Si no es posible, hace fallback por lotes (muy superior a 1 llamada por item).
    """
    # 1) Intentar bootstrap con subitems embebidos
    bootstrap_with_subs = f"""
    {{
      boards(ids: {board_id}) {{
        id
        name
        columns {{ id title }}
        items_page(limit: {int(page_limit)}) {{
          cursor
          items {{
            id name created_at updated_at
            group {{ title }}
            column_values {{ id text value }}
            subitems {{
              id name created_at updated_at
              group {{ title }}
              column_values {{ id text value }}
            }}
          }}
        }}
      }}
    }}
    """

    try:
        data = graphql(bootstrap_with_subs)
        use_embedded_subitems = True
    except RuntimeError as e:
        logging.warning(f"No se pudieron traer subitems embebidos (usaré fallback por lotes). Detalle: {e}")
        use_embedded_subitems = False
        data = graphql(f"""
        {{
          boards(ids: {board_id}) {{
            id
            name
            columns {{ id title }}
            items_page(limit: {int(page_limit)}) {{
              cursor
              items {{
                id name created_at updated_at
                group {{ title }}
                column_values {{ id text value }}
              }}
            }}
          }}
        }}
        """)

    boards = data.get("boards") or []
    if not boards:
        raise ValueError(f"No se encontró el tablero con ID {board_id}")
    board = boards[0]

    board_name = board["name"]
    column_map = {c["id"]: c["title"] for c in (board.get("columns") or [])}
    fecha_consulta = datetime.now().strftime("%Y-%m-%d")

    rows: List[Dict[str, Any]] = []
    parent_ids_missing_subs: List[str] = []  # para fallback

    def add_item_and_subitems(it: Dict[str, Any]) -> None:
        # Fila del item (mismo esquema que tu versión)
        base = {
            "ID_Tablero": board_id,
            "Nombre_Tablero": board_name,
            "Nombre_Item": it.get("name", ""),
            "Actividad": "",
            "ID_Item": it.get("id", ""),
            "Creado": it.get("created_at", ""),
            "Actualizado": it.get("updated_at", ""),
            "Grupo": (it.get("group") or {}).get("title", "") if it.get("group") else "",
            "Es_Subitem": False,
            "ID_Item_Padre": "",
            "Fecha_Consulta": fecha_consulta,
        }
        for cv in it.get("column_values", []) or []:
            base[column_map.get(cv["id"], cv["id"])] = parse_column_value(cv)
        rows.append(base)

        # Subitems
        if use_embedded_subitems:
            for sub in it.get("subitems", []) or []:
                sub_row = base.copy()
                sub_row.update({
                    "Actividad": sub.get("name", ""),
                    "ID_Item": sub.get("id", ""),
                    "Creado": sub.get("created_at", ""),
                    "Actualizado": sub.get("updated_at", ""),
                    "Es_Subitem": True,
                    "ID_Item_Padre": it.get("id", ""),
                })
                for cv in sub.get("column_values", []) or []:
                    sub_row[column_map.get(cv["id"], cv["id"])] = parse_column_value(cv)
                rows.append(sub_row)
        else:
            # Guardamos para pedirlos luego en batch
            if it.get("id"):
                parent_ids_missing_subs.append(str(it["id"]))

    # 2) Primera página
    page = board.get("items_page") or {}
    for it in (page.get("items") or []):
        add_item_and_subitems(it)
    cursor = page.get("cursor")

    # 3) Paginación con next_items_page
    sub_block = """
        subitems {
          id name created_at updated_at
          group { title }
          column_values { id text value }
        }
    """ if use_embedded_subitems else ""

    while cursor:
        q = f"""
        {{
          next_items_page(cursor: "{cursor}") {{
            cursor
            items {{
              id name created_at updated_at
              group {{ title }}
              column_values {{ id text value }}
              {sub_block}
            }}
          }}
        }}
        """
        next_page = graphql(q).get("next_items_page") or {}
        for it in (next_page.get("items") or []):
            add_item_and_subitems(it)
        cursor = next_page.get("cursor")

    # 4) Fallback: traer subitems por lotes (si no vinieron embebidos)
    if not use_embedded_subitems and parent_ids_missing_subs:
        def chunk(lst: List[str], size: int):
            for i in range(0, len(lst), size):
                yield lst[i:i + 80]  # 80 suele ir bien

        for part in chunk(parent_ids_missing_subs, 80):
            ids_csv = ",".join(part)
            q = f"""
            {{
              items(ids: [{ids_csv}]) {{
                id
                subitems {{
                  id name created_at updated_at
                  group {{ title }}
                  column_values {{ id text value }}
                }}
              }}
            }}
            """
            resp = graphql(q)
            for parent in resp.get("items") or []:
                pid = str(parent.get("id", ""))
                subitems = parent.get("subitems") or []
                # Encontrar la fila-base del parent (ID_Item == pid y no subitem)
                parent_bases = [r for r in rows if r["ID_Item"] == pid and not r["Es_Subitem"]]
                base = parent_bases[0] if parent_bases else None

                for sub in subitems:
                    sub_row = (base or {
                        "ID_Tablero": board_id,
                        "Nombre_Tablero": board_name,
                        "Nombre_Item": "",
                        "Actividad": "",
                        "ID_Item": pid,
                        "Creado": "",
                        "Actualizado": "",
                        "Grupo": "",
                        "Es_Subitem": False,
                        "ID_Item_Padre": "",
                        "Fecha_Consulta": fecha_consulta,
                    }).copy()
                    sub_row.update({
                        "Actividad": sub.get("name", ""),
                        "ID_Item": sub.get("id", ""),
                        "Creado": sub.get("created_at", ""),
                        "Actualizado": sub.get("updated_at", ""),
                        "Es_Subitem": True,
                        "ID_Item_Padre": pid,
                    })
                    for cv in sub.get("column_values", []) or []:
                        sub_row[column_map.get(cv["id"], cv["id"])] = parse_column_value(cv)
                    rows.append(sub_row)

    df = pd.DataFrame(rows)
    return df

# =============================
# (Opcional) Ejemplo de uso
# =============================
if __name__ == "__main__":
    # Sustituye por tu tablero real
    BOARD_ID = 9860752821
    df = get_board_dataframe(BOARD_ID, page_limit=200)
    logging.info(f"Filas totales: {len(df)}")
    df.to_csv("tablero.csv", index=False, encoding="utf-8-sig")
