import os
import pandas as pd

# ======================================================================
# CONFIGURACIÓN DE ARCHIVOS Y RUTAS
# ======================================================================

ARCHIVO_EXCEL = r"../Adjuntos/Tracking_Retail.xlsx"
ARCHIVO_CSV   = r"../Output_Data_csv/Tracking_Retail_LIMPIO.csv"
HOJA_EXCEL    = "CONSOLIDADO"


# ======================================================================
# MAPEO DE COLUMNAS (Original → Nuevo nombre)
# ======================================================================

COLUMNAS_RENOMBRADAS = {
    "N°": "N",
    "ALMACÉN": "ALMACEN",
    "PROPIETARIO": "PROPIETARIO",
    "TIPO": "TIPO",
    "MES": "MES",
    "F. DESPACHO": "FECHA_DESPACHO",
    "DESTINATARIO": "DESTINATARIO",
    "PROVINCIA": "PROVINCIA",
    "DISTRITO": "DISTRITO",
    "TRANSPORTE": "TRANSPORTE",
    "QT CAJAS/ BULTOS": "QT_CAJAS_BULTOS",
    "REGION": "REGION",
    "DIRECTIVA": "DIRECTIVA",
    "GUIA": "GUIA",
    "CONFIRMACION DE TIENDA": "CONFIRMACION_TIENDA",
    "STATUS": "STATUS",
    "F. ENTREGA": "FECHA_ENTREGA",
    "HORA MAX . ENTREGA": "HORA_MAX_ENTREGA",
    "HORA REAL DE ENTREGA": "HORA_REAL_ENTREGA",
    "V.B HORAS": "VB_HORAS",
    "ARRIBADO EN DESTINO": "ARRIBADO_DESTINO",
    "F. TENTATIVA DE ENTREGA": "FECHA_TENTATIVA_ENTREGA",
    "F. CONFIRMACIÓN RMS": "FECHA_CONFIRMACION_RMS",
    "LEAD TIME": "LEAD_TIME",
    "DÍAS PROMETIDOS": "DIAS_PROMETIDOS",
    "DESFASE": "DESFASE",
    "V.B  LEAD TIME": "VB_LEAD_TIME",
    "OBS": "OBS",
    "V.B FINAL": "VB_FINAL",
    "CONTEO1": "CONTEO1",
    "TRANSPORTE": "TRANSPORTE_FINAL"
}


# ======================================================================
# PROCESAMIENTO
# ======================================================================

try:
    print("-" * 60)
    print(f"Leyendo hoja '{HOJA_EXCEL}' desde: {ARCHIVO_EXCEL}")

    # Leer el archivo Excel omitiendo las 2 primeras filas
    df = pd.read_excel(
        ARCHIVO_EXCEL,
        sheet_name=HOJA_EXCEL,
        engine="openpyxl",
        skiprows=2
    )

    print(f"✅ Filas leídas inicialmente: {len(df)}")

    # Limpiar nombres de columnas (espacios extra, caracteres invisibles, etc.)
    df.columns = df.columns.astype(str).str.strip()

    # ------------------------------------------------------------------
    # 1️⃣ Eliminar filas donde la columna 'MES' esté vacía o NaN
    # ------------------------------------------------------------------
    if "MES" in df.columns:
        df = df[~df["MES"].astype(str).str.strip().eq("")]
        df = df.dropna(subset=["MES"])
        print(f"✅ Filas después de eliminar 'MES' vacíos: {len(df)}")
    else:
        print("⚠️ Advertencia: No se encontró la columna 'MES' en el archivo.")

    # ------------------------------------------------------------------
    # 2️⃣ Renombrar columnas según el mapeo
    # ------------------------------------------------------------------
    df = df.rename(columns=COLUMNAS_RENOMBRADAS)

    print("✅ Columnas renombradas correctamente.")
    print(f"Columnas finales: {list(df.columns)}")

    # ------------------------------------------------------------------
    # 3️⃣ Guardar el CSV limpio
    # ------------------------------------------------------------------
    os.makedirs(os.path.dirname(ARCHIVO_CSV), exist_ok=True)
    df.to_csv(ARCHIVO_CSV, index=False, encoding="utf-8-sig")

    print(f"✅ Archivo limpio generado en:\n   {ARCHIVO_CSV}")
    print("-" * 60)

except FileNotFoundError:
    print(f"❌ ERROR: No se encontró el archivo {ARCHIVO_EXCEL}. Verifica la ruta.")
except Exception as e:
    print(f"❌ Error transformando archivo: {e}")
