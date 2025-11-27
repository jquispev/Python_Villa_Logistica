import os
import pandas as pd
import string
import logging
from itertools import product
from pathlib import Path
from dotenv import load_dotenv
from src.log.logging import configurar_logging


# ==============================================================
# 🔹 FUNCIÓN GENÉRICA PARA PROCESAR ARCHIVOS EXCEL A CSV
# ==============================================================

def procesar_archivo_excel(
    nombre_archivo_env,
    nombre_salida_env,
    nombre_proceso,
    header_index=5,
    limpiar=False,
    preservar_decimales=False,
    columnas_texto=None
):
    """
    Procesa un archivo Excel y genera un CSV delimitado por “|”.
    Permite limpiar filas vacías, preservar decimales y forzar columnas como texto.
    """
    try:
        Archivo = Path(__file__).stem
        configurar_logging(Archivo)

        logging.info(f"=== Iniciando ejecución de procesamiento de {nombre_proceso} ===")

        # === Cargar variables desde .env ===
        load_dotenv()
        archivo = os.getenv(nombre_archivo_env)
        salida_csv = os.getenv(nombre_salida_env)

        # Valores por defecto si no se definen en el .env
        if not archivo:
            archivo = fr"C:/MASTER_BI/SSIS_GESTION_HUMANA/Python_Gestion_Humana/Adjuntos/{nombre_proceso}.xlsx"
        if not salida_csv:
            salida_csv = fr"./Output_Data_csv/{nombre_proceso}.csv"

        os.makedirs(os.path.dirname(salida_csv), exist_ok=True)

        # === Lectura del Excel ===
        logging.info(f"Leyendo archivo: {archivo}")

        if preservar_decimales:
            # 🟢 Lee los valores respetando sus tipos nativos
            df = pd.read_excel(archivo, header=header_index, dtype=None)
            logging.info("Preservando decimales originales desde el Excel.")
        else:
            # Lectura estándar como texto
            df = pd.read_excel(archivo, header=header_index, dtype=str)

        logging.info(f"Archivo leído correctamente: {len(df)} filas, {df.shape[1]} columnas")

        # === Forzar columnas específicas a texto (si aplica) ===
        if columnas_texto:
            for col in columnas_texto:
                coincidencias = [c for c in df.columns if c.strip().lower() == col.strip().lower()]
                for c in coincidencias:
                    df[c] = df[c].astype(str).apply(lambda x: x.strip() if x else "")
                    logging.info(f"Columna forzada como texto: {c}")

        # === Limpieza opcional ===
        if limpiar:
            logging.info("🧹 Eliminando filas y columnas vacías...")
            df = df.dropna(how='all')         # eliminar filas vacías
            df = df.dropna(axis=1, how='all') # eliminar columnas vacías
            df = df.applymap(lambda x: x.strip() if isinstance(x, str) else x)
            logging.info(f"Filas después de limpieza: {len(df)} | Columnas: {df.shape[1]}")

        # === Renombrar columnas secuenciales (A, B, C... AA, AB...) ===
        n_cols = df.shape[1]
        letters = list(string.ascii_uppercase)
        if n_cols > 26:
            letters += [''.join(p) for p in product(string.ascii_uppercase, repeat=2)]
        df.columns = letters[:n_cols]

        logging.info(f"Columnas renombradas secuencialmente (ejemplo): {', '.join(df.columns[:10])}")

        # === Exportar CSV delimitado por “|” ===
        df.to_csv(salida_csv, index=False, sep='|', encoding='utf-8-sig')
        logging.info(f"✅ CSV generado correctamente: {salida_csv}")
        logging.info(f"Filas exportadas: {len(df)} | Columnas: {df.shape[1]}")

    except Exception as e:
        logging.error(f"❌ Error general en la ejecución de {nombre_proceso}: {e}")
        raise


# ==============================================================
# 🔹 PROCESOS ESPECÍFICOS
# ==============================================================

def Ejecutar_Nomina():
    procesar_archivo_excel(
        nombre_archivo_env="ARCHIVO_NOMINA",
        nombre_salida_env="SALIDA_CSV_NOMINA",
        nombre_proceso="Nomina"
    )


def Ejecutar_Aportes():
    procesar_archivo_excel(
        nombre_archivo_env="ARCHIVO_APORTES",
        nombre_salida_env="SALIDA_CSV_APORTES",
        nombre_proceso="Aportes"
    )


def Ejecutar_Provisiones():
    procesar_archivo_excel(
        nombre_archivo_env="ARCHIVO_PROVISIONES",
        nombre_salida_env="SALIDA_CSV_PROVISIONES",
        nombre_proceso="Provisiones"
    )


# ==============================================================
# 🔹 EJECUCIÓN PRINCIPAL
# ==============================================================

if __name__ == '__main__':
    # Descomenta el proceso que quieras ejecutar
    Ejecutar_Nomina()
    Ejecutar_Aportes()
    Ejecutar_Provisiones()
