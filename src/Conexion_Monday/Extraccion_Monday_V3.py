import os
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List, Iterable, Tuple

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dotenv import load_dotenv

# =============================
# Config & HTTP
# =============================
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")

load_dotenv("./.env")
api_key = os.getenv("API") or os.getenv("MONDAY_API")
if not api_key:
    raise Exception("❌ No se encontró 'API' (o 'MONDAY_API') en el entorno/.env")

URL = "https://api.monday.com/v2"
HEADERS = {"Authorization": api_key, "Content-Type": "application/json"}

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

# Cache simple de nombres de items (para mirrors)
ITEM_NAME_CACHE: Dict[str, str] = {}

# =============================
# GraphQL helper
# =============================
def graphql(query: str, variables: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    resp = session.post(
        URL,
        json={"query": query, "variables": variables or {}},
        headers=HEADERS,
        timeout=(5, 120),
    )
    resp.raise_for_status()
    data = resp.json()
    if "errors" in data and data["errors"]:
        raise RuntimeError(data["errors"][0].get("message", str(data["errors"][0])))
    return data["data"]

# =============================
# Column parsing (genérico + mirrors básicos)
# =============================
def parse_column_value(cv: Dict[str, Any]) -> str:
    """
    Devuelve el mejor texto posible a partir de column_values de Monday.
    - Usa 'text' si existe.
    - Si es JSON: soporta status, people, date, long text.
    - Soporte básico de mirror: si hay 'linkedPulseIds', intenta devolver nombres
      de los ítems conectados usando ITEM_NAME_CACHE.
    """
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

    # Mirror / Connect boards: linkedPulseIds -> devolver nombres si están en caché
    if isinstance(val, dict) and val.get("linkedPulseIds"):
        names = []
        for lp in val["linkedPulseIds"]:
            # La estructura puede variar; probamos claves típicas
            iid = str(lp.get("linkedPulseId") or lp.get("linkedPulseId"))
            if iid and iid in ITEM_NAME_CACHE:
                names.append(ITEM_NAME_CACHE[iid])
        if names:
            return ", ".join(names)

    if isinstance(val, dict):
        if "label" in val and val["label"]:
            return val["label"]
        if "personsAndTeams" in val:
            return ", ".join(p.get("name", "") for p in val["personsAndTeams"] if p.get("name"))
        if val.get("date"):
            return val["date"]
        if "text" in val and val["text"]:
            return val["text"]
        return json.dumps(val, ensure_ascii=False)

    if isinstance(val, list):
        return ", ".join(map(str, val))

    return str(val)

# =============================
# Utilidades opcionales
# =============================
def coerce_numeric_columns(df: pd.DataFrame, cols: Iterable[str]) -> pd.DataFrame:
    df = df.copy()
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df

# =============================
# Núcleo de extracción
# =============================
def _fill_from_column_values(row: Dict[str, Any], cvs: List[Dict[str, Any]], cmap: Dict[str, str]) -> None:
    for cv in cvs or []:
        row[cmap.get(cv["id"], cv["id"])] = parse_column_value(cv)

def _set_cache_item_name(it: Dict[str, Any]) -> None:
    iid = str(it.get("id", ""))
    if iid:
        ITEM_NAME_CACHE[iid] = it.get("name", "")

def _add_parent_row(rows: List[Dict[str, Any]], it: Dict[str, Any], board_id: int, board_name: str, fecha_consulta: str, parent_map: Dict[str, str]) -> Dict[str, Any]:
    _set_cache_item_name(it)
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
    _fill_from_column_values(base, it.get("column_values", []), parent_map)
    rows.append(base)
    return base

def _add_subitems_embedded(rows: List[Dict[str, Any]], parent_it: Dict[str, Any], parent_row: Dict[str, Any], subboard_maps: Dict[str, Dict[str, str]]) -> None:
    for sub in parent_it.get("subitems", []) or []:
        _set_cache_item_name(sub)

        sb = (sub.get("board") or {})
        sb_id = str(sb.get("id", ""))
        if sb_id:
            # columnas traídas con type/settings_str para detectar mirrors si luego quisieras
            sub_map = subboard_maps.setdefault(
                sb_id, {c["id"]: c["title"] for c in (sb.get("columns") or [])}
            )
        else:
            sub_map = {}

        sub_row = parent_row.copy()
        sub_row.update({
            "Actividad": sub.get("name", ""),
            "ID_Item": sub.get("id", ""),
            "Creado": sub.get("created_at", ""),
            "Actualizado": sub.get("updated_at", ""),
            "Es_Subitem": True,
            "ID_Item_Padre": parent_it.get("id", ""),
        })
        _fill_from_column_values(sub_row, sub.get("column_values", []), sub_map)
        rows.append(sub_row)

def _fetch_with_items_page(board_id: int, page_limit: int, include_subitems: bool) -> Tuple[List[Dict[str, Any]], str, Dict[str, str]]:
    """
    Estrategia 1: items_page + next_items_page (moderna).
    Devuelve (rows, board_name, parent_column_map). Si no hay nada, rows=[].
    """
    fecha_consulta = datetime.now().strftime("%Y-%m-%d")
    rows: List[Dict[str, Any]] = []
    subboard_maps: Dict[str, Dict[str, str]] = {}

    q_boot = f"""
    {{
      boards(ids: {board_id}) {{
        id
        name
        columns {{ id title type settings_str }}
        items_page(limit: {int(page_limit)}) {{
          cursor
          items {{
            id name created_at updated_at
            group {{ title }}
            column_values {{ id text value }}
            {"subitems { id name created_at updated_at group { title } board { id name columns { id title type settings_str } } column_values { id text value } }" if include_subitems else ""}
          }}
        }}
      }}
    }}
    """
    data = graphql(q_boot)
    boards = data.get("boards") or []
    if not boards:
        logging.warning(f"Board {board_id} no encontrado con items_page.")
        return [], "", {}
    board = boards[0]
    board_name = board["name"]
    parent_map = {c["id"]: c["title"] for c in (board.get("columns") or [])}

    page = board.get("items_page") or {}
    items = page.get("items") or []
    logging.info(f"[items_page] Primera página: {len(items)} items")
    for it in items:
        base = _add_parent_row(rows, it, board_id, board_name, fecha_consulta, parent_map)
        if include_subitems:
            _add_subitems_embedded(rows, it, base, subboard_maps)

    cursor = page.get("cursor")
    sub_block = (
        """
        subitems {
          id name created_at updated_at
          group { title }
          board { id name columns { id title type settings_str } }
          column_values { id text value }
        }
        """ if include_subitems else ""
    )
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
        nxt = graphql(q).get("next_items_page") or {}
        page_items = nxt.get("items") or []
        logging.info(f"[items_page] Siguiente página: {len(page_items)} items")
        for it in page_items:
            base = _add_parent_row(rows, it, board_id, board_name, fecha_consulta, parent_map)
            if include_subitems:
                _add_subitems_embedded(rows, it, base, subboard_maps)
        cursor = nxt.get("cursor")

    return rows, board_name, parent_map

def _fetch_with_legacy(board_id: int, include_subitems: bool, max_pages: int = 200, page_size: int = 200) -> Tuple[List[Dict[str, Any]], str, Dict[str, str]]:
    """
    Estrategia 2: items(limit:, page:) legacy.
    Devuelve (rows, board_name, parent_column_map). Si no hay nada, rows=[].
    """
    fecha_consulta = datetime.now().strftime("%Y-%m-%d")
    rows: List[Dict[str, Any]] = []
    subboard_maps: Dict[str, Dict[str, str]] = {}

    meta = graphql(f"""
    {{
      boards(ids: {board_id}) {{
        id
        name
        columns {{ id title type settings_str }}
      }}
    }}
    """)
    boards = meta.get("boards") or []
    if not boards:
        logging.warning(f"Board {board_id} no encontrado en fallback legacy.")
        return [], "", {}
    board = boards[0]
    board_name = board["name"]
    parent_map = {c["id"]: c["title"] for c in (board.get("columns") or [])}

    for page in range(1, max_pages + 1):
        q = f"""
        {{
          boards(ids: {board_id}) {{
            items(limit: {page_size}, page: {page}) {{
              id name created_at updated_at
              group {{ title }}
              column_values {{ id text value }}
              {"subitems { id name created_at updated_at group { title } board { id name columns { id title type settings_str } } column_values { id text value } }" if include_subitems else ""}
            }}
          }}
        }}
        """
        data = graphql(q)
        items = (data.get("boards") or [{}])[0].get("items") or []
        logging.info(f"[legacy] Página {page}: {len(items)} items")
        if not items:
            break

        for it in items:
            base = _add_parent_row(rows, it, board_id, board_name, fecha_consulta, parent_map)
            if include_subitems:
                _add_subitems_embedded(rows, it, base, subboard_maps)

    return rows, board_name, parent_map

# =============================
# API principal
# =============================
def get_board_dataframe(
    board_id: int,
    page_limit: int = 200,
    include_subitems: bool = True,
    return_mode: str = "all",   # "all" (items + subitems) o "subitems" (solo subitems consolidados)
    numeric_cols: Iterable[str] = ("Duración", "Duración (horas)", "Duracion", "Duracion (horas)"),
) -> pd.DataFrame:
    """
    Extrae datos de un tablero de Monday de forma genérica y robusta.
    - Devuelve todas las columnas del board padre y de los boards de subitems.
    - Reconstruye parcialmente mirrors mostrando nombres de ítems conectados.
    - return_mode:
        * "all": items + subitems (una fila por cada uno)
        * "subitems": solo subitems (heredan campos del padre) -> típico "consolidado"
    """
    # 1) Estrategia moderna
    try:
        rows, board_name, parent_map = _fetch_with_items_page(board_id, page_limit, include_subitems)
    except RuntimeError as e:
        logging.warning(f"[items_page] Error: {e}. Usando fallback legacy…")
        rows, board_name, parent_map = [], "", {}

    # 2) Fallback si no hubo resultados
    if not rows:
        rows, board_name, parent_map = _fetch_with_legacy(board_id, include_subitems)

    if not rows:
        raise RuntimeError(
            "No se obtuvieron filas del tablero. Revisa:\n"
            "- El ID del board y permisos de lectura\n"
            "- Si el board tiene items visibles\n"
            "- Si puedes leer subitems (si 'include_subitems=True')\n"
        )

    df = pd.DataFrame(rows)

    # Modo "subitems": deja solo subitems (heredan campos del padre en la construcción)
    if return_mode.lower() == "subitems":
        if "Es_Subitem" in df.columns:
            df = df[df["Es_Subitem"] == True].copy()
        else:
            # Si por alguna razón no vino la bandera, no filtramos.
            logging.warning("No se encontró la columna 'Es_Subitem'; devolviendo todo.")

    # Cast numérico opcional
    if numeric_cols:
        df = coerce_numeric_columns(df, numeric_cols)

    return df

# =============================
# Ejemplo de uso
# =============================
if __name__ == "__main__":
    BOARD_ID = 9860752821  # ← cambia por el que necesites

    # 1) TODO (items + subitems) en un solo DF
    df_all = get_board_dataframe(
        board_id=BOARD_ID,
        page_limit=200,
        include_subitems=True,
        return_mode="all",   # "all" o "subitems"
        numeric_cols=("Duración", "Duración (horas)", "Duracion", "Duracion (horas)"),
    )
    df_all.to_csv(f"monday_board_{BOARD_ID}_all.csv", index=False, encoding="utf-8-sig")
    logging.info(f"✅ all: {len(df_all)} filas")

    # 2) Consolidado de subitems (una sola “tabla buena” como el Excel)
    df_sub = get_board_dataframe(
        board_id=BOARD_ID,
        page_limit=200,
        include_subitems=True,
        return_mode="subitems",
        numeric_cols=("Duración", "Duración (horas)", "Duracion", "Duracion (horas)"),
    )
    df_sub.to_csv(f"monday_board_{BOARD_ID}_subitems.csv", index=False, encoding="utf-8-sig")
    logging.info(f"✅ subitems: {len(df_sub)} filas")
