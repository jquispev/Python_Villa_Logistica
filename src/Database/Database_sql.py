import os
import pandas as pd
import pyodbc
from dotenv import load_dotenv
import re
import numpy as np
# Cargar variables de entorno
load_dotenv('./.env')

# Leer credenciales
SERVER = os.getenv('SERVER')
DATABASE = os.getenv('DATABASE')
USERNAME = os.getenv('Usuario')
PASSWORD = os.getenv('PASSWORD')

# ✅ FUNC 1: Conectar a SQL Server
def conectar_sql(SERVER,DATABASE,USERNAME,PASSWORD):
    conn_str = (
        'DRIVER={ODBC Driver 17 for SQL Server};'
        f'SERVER={SERVER};'
        f'DATABASE={DATABASE};'
        f'UID={USERNAME};'
        f'PWD={PASSWORD};'
    )
    try:
        conn = pyodbc.connect(conn_str)
        print("✅ Conexión exitosa a la base de datos")
        return conn
    except Exception as e:
        print("❌ Error de conexión:", e)
        return None

# ❌ FUNC 2: Cerrar conexión
def cerrar_conexion(conn):
    if conn:
        conn.close()
        print("🔒 Conexión cerrada")

def adecaudar_dataframe(df): 
    for col in df.columns:
        # Para columnas de texto (objeto)
        if df[col].dtype == 'object':
            # Reemplaza NaN y cadenas vacías por None (para SQL Server como NULL)
            df[col] = df[col].apply(lambda x: None if pd.isna(x) or str(x).strip() == '' else str(x))

        # Para columnas numéricas (int, float)
        elif np.issubdtype(df[col].dtype, np.number):
            # Convierte a numérico, los valores no convertibles a NaN, luego reemplaza NaN por None
            df[col] = pd.to_numeric(df[col], errors='coerce')
            df[col] = df[col].astype(object)         
            df[col] = df[col].where(pd.notna(df[col]), None)

        # Para columnas de fecha (datetime)
        elif np.issubdtype(df[col].dtype, np.datetime64):
            # Reemplaza NaN por None (para que SQL Server lo entienda como NULL)
            df[col] = df[col].where(pd.notna(df[col]), None)


# ⚡️ FUNC 3: Insertar DataFrame por lotes optimizados
def insertar_dataframe_por_lotes_1(df, tabla_destino, conn, lote=100000):
    cursor = conn.cursor()
    cursor.fast_executemany = True
    adecaudar_dataframe(df)
    #print(df)
    columnas = ', '.join(df.columns)
    placeholders = ', '.join(['?'] * len(df.columns))
    query = f"INSERT INTO {tabla_destino} ({columnas}) VALUES ({placeholders})"

    try:
        total = len(df)
        for inicio in range(0, total, lote):
            fin = min(inicio + lote, total)
            sub_df = df.iloc[inicio:fin]
            cursor.executemany(query, sub_df.values.tolist())
            conn.commit()
            print(f"📦 Insertadas filas {inicio + 1} a {fin} de {total}")
        print(f"✅ Inserción completa de {total} registros en '{tabla_destino}'")
    except Exception as e:
        print("❌ Error al insertar datos:", e)
    finally:
        cursor.close()


def detectar_fila_con_error(df, tabla, lote=100000):
    conn = conectar_sql()
    if conn is None:
        print("❌ No se pudo conectar a la base de datos.")
        return

    cursor = conn.cursor()
    cursor.fast_executemany = True

    columnas = ', '.join(df.columns)
    placeholders = ', '.join(['?'] * len(df.columns))
    query = f"INSERT INTO {tabla} ({columnas}) VALUES ({placeholders})"

    try:
        for i in range(len(df)):
            fila = df.iloc[i:i+1]
            try:
                cursor.executemany(query, fila.values.tolist())
                conn.commit()
            except Exception as e:
                print(f"❌ Error en fila {i}:")
                print(fila)
                print("➡️ Error:", e)
                break
    finally:
        cursor.close()
        conn.close()
        print("🔒 Conexión cerrada")



def insertar_dataframe_por_lotes(df, tabla_destino, conn):
    cursor = conn.cursor()
    cursor.fast_executemany = True  # ⚡️ activa envío en bloque

    columnas = ', '.join(df.columns)
    placeholders = ', '.join(['?'] * len(df.columns))
    query = f"INSERT INTO {tabla_destino} ({columnas}) VALUES ({placeholders})"

    try:
        cursor.executemany(query, df.values.tolist())  # 🧠 TODO de golpe
        conn.commit()
        print(f"✅ Insertadas {len(df)} filas en '{tabla_destino}'")
    except Exception as e:
        print("❌ Error al insertar datos:", e)
    finally:
        cursor.close()

