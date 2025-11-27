import os
import requests
import pandas as pd
from dotenv import load_dotenv
from datetime import datetime
from pathlib import Path
from src.log.logging import configurar_logging

# === Configuración de entorno ===
load_dotenv(".env")
API_KEY = os.getenv("API")
MONDAY_URL = "https://api.monday.com/v2"

# === Función para traer activity logs solo de cambios de columna Estado ===
def get_activity_logs_estado(board_id, limit=100, page=1):
    query = """
    query ($board_id: Int!, $limit: Int!, $page: Int!) {
        activity_logs (board_id: $board_id, limit: $limit, page: $page) {
            id
            event
            entity
            data
            created_at
            user_id
        }
    }
    """
    variables = {"board_id": int(board_id), "limit": limit, "page": page}
    headers = {"Authorization": API_KEY, "Content-Type": "application/json"}
    r = requests.post(MONDAY_URL, json={"query": query, "variables": variables}, headers=headers)
    r.raise_for_status()
    return r.json().get("data", {}).get("activity_logs", [])

# === Ejecutor principal ===
def Ejecutar_Cambios_Estado_Historico():
    Archivo = Path(__file__).stem
    configurar_logging(Archivo)
    board_ids = ["4920728598"]  # Tu tablero de importaciones

    output_path = Path("./Output_Data_csv/Cambios_Estado_Historico.csv")
    if output_path.exists():
        df_hist = pd.read_csv(output_path, sep="|", encoding="utf-8")
    else:
        df_hist = pd.DataFrame()

    df_cambios = pd.DataFrame()

    for board_id in board_ids:
        logs = get_activity_logs_estado(board_id)
        registros = []

        for log in logs:
            if log["event"] == "change_column_value":
                data = log.get("data", {})
                if not data:
                    continue

                # Solo columna "Estado"
                if data.get("column_title") == "Estado":
                    prev = data.get("previous_value", "")
                    val = data.get("value", "")
                    # Guarda cualquier cambio (para histórico completo)
                    registros.append({
                        "Board_ID": board_id,
                        "Log_ID": log["id"],
                        "Fecha_Cambio": log["created_at"],
                        "Columna": "Estado",
                        "De": prev,
                        "A": val,
                        "Usuario_ID": log["user_id"]
                    })

        if registros:
            df_temp = pd.DataFrame(registros)
            df_cambios = pd.concat([df_cambios, df_temp], ignore_index=True)

    if not df_cambios.empty:
        # Concatenar con histórico existente y eliminar duplicados
        if not df_hist.empty:
            df_final = pd.concat([df_hist, df_cambios], ignore_index=True)
            df_final.drop_duplicates(subset=["Log_ID"], inplace=True)
        else:
            df_final = df_cambios

        # Ordenar por fecha
        df_final["Fecha_Cambio"] = pd.to_datetime(df_final["Fecha_Cambio"])
        df_final.sort_values("Fecha_Cambio", ascending=False, inplace=True)

        # Guardar histórico
        df_final.to_csv(output_path, sep="|", index=False, encoding="utf-8")

        # Mostrar los que pasaron de "En Tránsito" a "Almacén Villa MBC"
        df_filtrado = df_final[
            (df_final["De"] == "En Transito") &
            (df_final["A"] == "Almacén Villa")
        ]

        if not df_filtrado.empty:
            print("✅ Cambios detectados de 'En Tránsito' → 'Almacén Villa MBC':")
            print(df_filtrado[["Fecha_Cambio", "De", "A", "Usuario_ID"]])
        else:
            print("⚠️ No se detectaron cambios recientes de 'En Tránsito' a 'Almacén Villa MBC'.")

        print(f"\n📦 Histórico actualizado: {len(df_cambios)} nuevos registros procesados.")
    else:
        print("⚠️ No se encontraron cambios en la columna Estado.")

if __name__ == "__main__":
    Ejecutar_Cambios_Estado_Historico()
