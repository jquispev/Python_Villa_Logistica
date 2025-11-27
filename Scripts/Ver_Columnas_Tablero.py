import os
import requests
from dotenv import load_dotenv
from tabulate import tabulate

# === CONFIGURACIÓN ===
load_dotenv('.env')  # Carga el token desde tu archivo .env
MONDAY_API_URL = "https://api.monday.com/v2"
API_TOKEN = os.getenv("API")  # Asegúrate de tener esta variable en .env

# === FUNCIÓN PARA OBTENER SOLO METADATA ===
def get_board_columns(board_id):
    """Devuelve título, id y tipo de las columnas del tablero de Monday."""
    query = f"""
    query {{
      boards (ids: {board_id}) {{
        name
        columns {{
          title
          id
          type
        }}
      }}
    }}
    """
    headers = {"Authorization": API_TOKEN}
    response = requests.post(MONDAY_API_URL, json={"query": query}, headers=headers)

    if response.status_code != 200:
        raise Exception(f"Error HTTP {response.status_code}: {response.text}")

    data = response.json()
    board_data = data["data"]["boards"][0]
    board_name = board_data["name"]
    columns = board_data["columns"]

    # Devuelve lista de tuplas [(titulo, id, tipo)]
    return board_name, [(c["title"], c["id"], c["type"]) for c in columns]

# === EJECUCIÓN PRINCIPAL ===
if __name__ == "__main__":
    board_id = "9860752821"  # Cambia el ID según tu tablero
    print(f"\n🚀 Extrayendo metadatos del tablero {board_id}...\n")

    board_name, columns = get_board_columns(board_id)

    print(f"📋 Tablero: {board_name}")
    print(f"🔢 Total columnas: {len(columns)}\n")

    print(tabulate(columns, headers=["Título (Nombre en Monday)", "Columna_ID", "Tipo"], tablefmt="grid"))
