import os
import json
import requests
import logging
import pandas as pd
from dotenv import load_dotenv
from pathlib import Path

# ============================================================
# 🔐 Cargar token desde .env
# ============================================================
env_path = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(env_path)

MONDAY_TOKEN = os.getenv("API") or os.getenv("MONDAY_TOKEN")
MONDAY_URL = "https://api.monday.com/v2"

if not MONDAY_TOKEN:
    raise Exception("❌ No se encontró MONDAY_TOKEN en el archivo .env")

# ============================================================
# ⚙️ Configuración
# ============================================================
TABLERO_ORIGEN = 9860752821          # Horas de Formación
TABLERO_CURSOS = 9827680860          # Lista de Cursos de Capacitación

headers = {"Authorization": MONDAY_TOKEN, "Content-Type": "application/json"}

# ============================================================
# 🧩 Función auxiliar
# ============================================================
def parse_value(value):
    """Devuelve lista de IDs desde JSON de connect_boards"""
    if not value:
        return []
    try:
        parsed = json.loads(value)
        if isinstance(parsed, dict) and "linkedPulseIds" in parsed:
            return [str(i["linkedPulseId"]) for i in parsed["linkedPulseIds"]]
        return []
    except Exception:
        return []

# ============================================================
# 📋 Obtener nombres de ítems desde tablero vinculado
# ============================================================
def obtener_nombres_cursos(ids):
    """Dado un conjunto de IDs, devuelve {id: nombre} desde el tablero de cursos"""
    if not ids:
        return {}

    query = f"""
    query {{
      items (ids: [{','.join(ids)}]) {{
        id
        name
      }}
    }}
    """

    response = requests.post(MONDAY_URL, headers=headers, json={"query": query})
    if response.status_code != 200:
        logging.error(f"Error al obtener nombres de cursos: {response.text}")
        return {}

    data = response.json().get("data", {}).get("items", [])
    return {str(item["id"]): item["name"] for item in data}

# ============================================================
# 🧱 Función principal
# ============================================================
def get_board_dataframe(board_id: int, page_limit: int = 100) -> pd.DataFrame:
    all_items = []
    cursor = None
    page = 1
    linked_ids = set()

    logging.info(f"📦 Extrayendo datos del tablero {board_id}...")

    while page <= page_limit:
        cursor_clause = f', cursor: "{cursor}"' if cursor else ""

        query = f"""
        query {{
          boards (ids: [{board_id}]) {{
            name
            items_page (limit: 50{cursor_clause}) {{
              cursor
              items {{
                id
                name
                created_at
                updated_at
                group {{ title }}
                column_values {{
                  id
                  type
                  text
                  value
                  display_value
                }}
              }}
            }}
          }}
        }}
        """

        response = requests.post(MONDAY_URL, headers=headers, json={"query": query})
        if response.status_code != 200:
            raise Exception(f"HTTP {response.status_code}: {response.text}")

        data = response.json()
        board_data = data.get("data", {}).get("boards", [])
        if not board_data:
            break

        board = board_data[0]
        items_page = board.get("items_page", {})
        items = items_page.get("items", [])
        cursor = items_page.get("cursor")

        if not items:
            break

        for item in items:
            row = {
                "Id_Tablero": board_id,
                "Nombre_Tablero": board.get("name"),
                "Id_Item": item.get("id"),
                "Nombre_Item": item.get("name"),
                "Creado": item.get("created_at"),
                "Actualizado": item.get("updated_at"),
                "Grupo": item.get("group", {}).get("title"),
            }

            for col in item.get("column_values", []):
                col_id = col.get("id")
                col_type = col.get("type")
                text = col.get("text") or col.get("display_value") or ""
                value = col.get("value")

                # Detectar conexiones
                if col_type in ["connect_boards", "board_relation"]:
                    ids = parse_value(value)
                    if ids:
                        linked_ids.update(ids)
                        row[col_id] = ",".join(ids)
                    else:
                        row[col_id] = text or "N/A"
                else:
                    row[col_id] = text or "N/A"

            all_items.append(row)

        if not cursor:
            break
        page += 1

    df = pd.DataFrame(all_items)
    df.replace("", "N/A", inplace=True)
    df.fillna("N/A", inplace=True)

    # 🔁 Resolver nombres de los cursos
    if linked_ids:
        logging.info(f"🔁 Resolviendo {len(linked_ids)} vínculos con tablero {TABLERO_CURSOS}...")
        mapa_nombres = obtener_nombres_cursos(list(linked_ids))

        for col in df.columns:
            df[col] = df[col].apply(
                lambda x: ", ".join([mapa_nombres.get(i, i) for i in x.split(",")])
                if isinstance(x, str) and any(ch.isdigit() for ch in x)
                else x
            )

    logging.info(f"✅ Extracción completa: {len(df)} filas | {len(df.columns)} columnas.")
    return df


# ============================================================
# 🚀 Ejecutar
# ============================================================
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s::%(levelname)s::%(message)s")
    df = get_board_dataframe(TABLERO_ORIGEN)
    df.to_excel("Horas_Formacion_Resuelto.xlsx", index=False)
    print("✅ Archivo generado: Horas_Formacion_Resuelto.xlsx")
