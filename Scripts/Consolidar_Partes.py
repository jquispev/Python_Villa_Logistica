import os
import pandas as pd
import logging
from pathlib import Path
from dotenv import load_dotenv
# Si la función de logging está en src/log/logging.py, descomenta la línea de abajo:
# from src.log.logging import configurar_logging 


# ==============================================================================
# Bloque de Configuración de Logging (¡IMPORTANTE!)
# ==============================================================================
def configurar_logging(archivo):
    """
    Configura el logging básico del script.
    Si usas un archivo 'logging.py' personalizado, esta función debe ser reemplazada.
    """
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
# ==============================================================================


def Ejecutar_DataChecking_Consolidado():
    # --- 0. Configuración Inicial ---
    Archivo = Path(__file__).stem
    configurar_logging(Archivo)
    logging.info(f"==> INICIANDO PROCESO DE CONSOLIDACIÓN: {Archivo}.py <==")

    try:
        # ======================================================================
        # CONFIGURACIÓN DE RUTAS Y FILTROS (MODIFICAR AQUÍ)
        # ======================================================================
        load_dotenv()
        
        # 1. Rutas (Usa 'Adjuntos' si se ejecuta desde la carpeta 'Scripts')
        CARPETA_ORIGEN = os.getenv("CARPETA_DATACHECKING", r"Adjuntos") 
        salida_txt = os.getenv("SALIDA_TXT_DATACHECKING", r"Output_Data_csv\Archivo_DataPartes_Consolidado.csv")
        
        # 2. Filtro de Archivos: Busca cualquier archivo Excel que contenga 'picking'
        FILTRO_NOMBRE = "partes"
        
        # 3. DEBUG: Muestra la ruta de búsqueda (Ayuda a depurar si no encuentra archivos)
        ruta_absoluta_origen = Path(CARPETA_ORIGEN).resolve()
        logging.info(f"DEBUG: La carpeta donde se buscan los archivos es: {ruta_absoluta_origen}")
        
        # Crear carpeta de salida si no existe
        os.makedirs(os.path.dirname(salida_txt), exist_ok=True)
        # ======================================================================


        # =======================================================
        # PASO 1: CONSOLIDACIÓN DE ARCHIVOS
        # =======================================================
        
        # Busca archivos .xlsx que contengan el 'FILTRO_NOMBRE'
        lista_archivos = [p for p in Path(CARPETA_ORIGEN).glob("*.xlsx") 
                          if FILTRO_NOMBRE in p.name.lower()]
        
        if not lista_archivos:
            # Corrección de la advertencia: Usar doble barra para que no se malinterprete.
            logging.warning(f"No se encontraron archivos con '{FILTRO_NOMBRE}' en el nombre dentro de '{CARPETA_ORIGEN}'. Finalizando.")
            return

        logging.info(f"Archivos de Picking encontrados: {len(lista_archivos)}. Leyendo y concatenando...")
        
        dataframes = []
        for archivo_path in lista_archivos:
            try:
                # Se lee todo como string (dtype=str) para evitar problemas de formato al inicio.
                df_temp = pd.read_excel(archivo_path, header=0, dtype=str) 
                dataframes.append(df_temp)
                logging.info(f"   -> Cargado: {archivo_path.name} ({len(df_temp)} filas)")
            except Exception as e:
                logging.error(f"   -> ERROR al cargar {archivo_path.name}: {e}")
                
        df_consolidado = pd.concat(dataframes, ignore_index=True)
        logging.info(f"DataFrames consolidados. Filas Totales (incl. duplicados): {len(df_consolidado)}")
        
        
        # =======================================================
        # PASO 2: ELIMINACIÓN DE DUPLICADOS
        # =======================================================

        filas_antes = len(df_consolidado)

        # Criterio: La fila completa debe ser idéntica. 
        # keep='last' garantiza que se conserve el registro del corte más reciente.
        df_final = df_consolidado.drop_duplicates(subset=None, keep='last')

        filas_despues = len(df_final)
        logging.info(f"Deduplicación completada (por fila completa).")
        logging.info(f"Filas eliminadas: {filas_antes - filas_despues}. Filas Finales: {filas_despues}")
        
        
        # =======================================================
        # PASO 3: TRANSFORMACIÓN DE DATOS (Renombrado y Formato)
        # =======================================================
         # --- 3.a) Mapa de Renombrado: Columna Larga -> Columna Corta ---
        mapa_Checking = {
            "Fecha": "Fecha",
            "Mov. Almacén": "Mov_Almacen",
            "Nro Orden": "Nro_Orden",
            "Estado": "Estado",
            "Código": "Codigo",
            "Producto": "Producto",
            "Bultos": "Bultos",
            "Ingresos": "Ingresos",
            "Salidas": "Salidas",
            # AÑADE AQUÍ EL RESTO DE COLUMNAS LARGAS Y SUS NOMBRES CORTOS
        }
        df_final = df_final.rename(columns={k: v for k, v in mapa_Checking.items() if k in df_final.columns})
        logging.info("Transformación: Columnas clave renombradas.")

        # --- 3.b) Aplicación de Formatos (Tipos de Datos) ---

        # 1. FECHAS (Fec_Crea_Gest)
        if "Fecha" in df_final.columns:
            df_final["Fecha"] = pd.to_datetime(
                df_final["Fecha"], format='mixed', errors="coerce" 
            )
            # Creación de claves de tiempo para el Data Warehouse
            df_final["Tiempo_Id"] = df_final["Fecha"].dt.strftime("%Y%m%d")

        # 2. Tipos de Datos Específicos (IDs, Categorías, Números)
        tipos_de_datos = {
            # ID's como 'string' para preservar ceros a la izquierda y evitar cálculos.
            'Ingresos': 'float64', 'Salidas': 'float64', 'Bultos': 'float64',
            'Codigo': 'string', 'Nro_Orden':'string'
            # AÑADE AQUÍ MÁS COLUMNAS CON SU TIPO FINAL ('float64' para números, etc.)
        }
        for col, dtype in tipos_de_datos.items():
            if col in df_final.columns:
                df_final[col] = df_final[col].astype(dtype, errors='ignore')
        
        logging.info("Transformación: Tipos de datos aplicados.")

        # --- 3.c) Reordenar columnas (Opcional, pero recomendado) ---
        
        #orden_preferido = [
         #   "Tiempo_Id", "Fecha_Corte", "Fec_Crea_Gest", "Nro_Gestion", "Est_Gestion", 
          #  "Nro_OP", "Est_OP", "Nro_Orden", "Nro_Documento", "Tipo_Gestion"
            # AÑADE EL RESTO DE TUS COLUMNAS EN EL ORDEN DESEADO AQUÍ
        #]
        orden_preferido = [
            "Fecha",
            "Mov_Almacen",
            "Nro_Orden",
            "Estado",
            "Codigo",
            "Producto",
            "Bultos",
            "Ingresos",	
            "Salidas"
        ]
        
        # Elige primero las columnas del orden preferido, luego el resto
        cols_finales = [c for c in orden_preferido if c in df_final.columns] + \
                       [c for c in df_final.columns if c not in orden_preferido]
        df_final = df_final[cols_finales]
        

        # =======================================================
        # PASO 4: EXPORTACIÓN
        # =======================================================
        
        # Exporta el DataFrame final a un archivo de texto con separador '|'
        #df_final.to_csv(salida_txt, index=False, sep="|", encoding="cp1252")

        df_final.to_csv(salida_txt, index=False, sep="|", encoding="utf-8-sig")


        logging.info(f"✅ EXPORTACIÓN EXITOSA: TXT generado: {salida_txt} | Filas Finales: {len(df_final)} | Cols: {len(df_final.columns)}")

    except Exception as e:
        logging.error(f"❌ ERROR CRÍTICO en la ejecución de DataChecking Consolidado: {e}")
        # Se lanza el error para que la herramienta de orquestación (Airflow) lo detecte.
        raise


if __name__ == '__main__':
    Ejecutar_DataChecking_Consolidado()