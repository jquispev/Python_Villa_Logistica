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


def Ejecutar_DataPicking_Consolidado():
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
        CARPETA_ORIGEN = os.getenv("CARPETA_DATAPICKING", r"Adjuntos") 
        salida_txt = os.getenv("SALIDA_TXT_DATAPICKING", r"Output_Data_csv\Archivo_DataPicking_Consolidado.csv")
        
        # 2. Filtro de Archivos: Busca cualquier archivo Excel que contenga 'picking'
        FILTRO_NOMBRE = "picking"
        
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
        mapa_picking = {
            "Fecha Creación Gest": "Fec_Crea_Gest",
            "Nro Gestión": "Nro_Gestion",
            "Estado Gestión": "Est_Gestion",
            "Nro OP": "Nro_OP",
            "Estado OP": "Est_OP",
            "Nro Orden": "Nro_Orden",
            "Nro Documento": "Nro_Documento",
            "Fecha Inicio Picker": "Fecha_Inicio_Picker",
            "Fecha Cierre Picker": "Fecha_Cierre_Picker",
            "Tiempo Recorrido Picker": "Tiempo_Recorrido_Picker",
            "Tiempo Movimiento Prom. Picker": "Tiempo_Mov_Prom_Picker",
            "Nro Códigos": "Nro_Codigos",
            "Nro Ubicaciones": "Nro_Ubicaciones",
            "Cantidad Solicitada": "Cantidad_Solicitada",
            "Cantidad Picking": "Cantidad_Picking",
            "Nro Registros": "Nro_Registros",
            "Fecha Creación Gestion": "Fecha_Creacion_Gestion",
            "Tipo Gestión": "Tipo_Gestion",
            "Total General": "Total_General",
            # AÑADE AQUÍ EL RESTO DE COLUMNAS LARGAS Y SUS NOMBRES CORTOS
        }
        df_final = df_final.rename(columns={k: v for k, v in mapa_picking.items() if k in df_final.columns})
        logging.info("Transformación: Columnas clave renombradas.")

        # --- 3.b) Aplicación de Formatos (Tipos de Datos) ---

        # 1. FECHAS (Fec_Crea_Gest)
        if "Fec_Crea_Gest" in df_final.columns:
            df_final["Fec_Crea_Gest"] = pd.to_datetime(
                df_final["Fec_Crea_Gest"], format='mixed', errors="coerce" 
            )
            # Creación de claves de tiempo para el Data Warehouse
            df_final["Tiempo_Id"] = df_final["Fec_Crea_Gest"].dt.strftime("%Y%m%d")
            df_final["Fecha_Corte"] = df_final["Fec_Crea_Gest"].dt.strftime("%Y-%m-%d")

        # 2. Tipos de Datos Específicos (IDs, Categorías, Números)
        tipos_de_datos = {
            # ID's como 'string' para preservar ceros a la izquierda y evitar cálculos.
            'Nro_Gestion': 'string', 'Nro_OP': 'string', 'Nro_Orden': 'string',
            'Nro_Documento': 'string', 
            # Categorías ('category') para optimizar el uso de memoria.
            'Est_Gestion': 'category', 'Est_OP': 'category', 'Tipo_Gestion': 'category'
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
            "Nro_Gestion",
            "Glosa",
            "Est_Gestion",
            "Nro_OP",
            "Nro_Orden",
            "Est_OP",
            "Fecha_Inicio_Picker",
            "Fecha_Cierre_Picker",	
            "Tiempo_Recorrido_Picker",	
            "Tiempo_Mov_Prom_Picker",
            "Nro_Codigos",
            "Nro_Ubicaciones",	
            "Cantidad_Solicitada",
            "Cantidad_Picking",
            "Nro_Registros",
            "Nro_Documento",
            "Tipo_Gestion",
            "Fecha_Creacion_Gestion",
            "Picker"
        ]
        
        # Elige primero las columnas del orden preferido, luego el resto
        cols_finales = [c for c in orden_preferido if c in df_final.columns] + \
                       [c for c in df_final.columns if c not in orden_preferido]
        df_final = df_final[cols_finales]
        

        # =======================================================
        # PASO 4: EXPORTACIÓN
        # =======================================================
        
        # Exporta el DataFrame final a un archivo de texto con separador '|'
        df_final.to_csv(salida_txt, index=False, sep="|", encoding="cp1252")
        logging.info(f"✅ EXPORTACIÓN EXITOSA: TXT generado: {salida_txt} | Filas Finales: {len(df_final)} | Cols: {len(df_final.columns)}")

    except Exception as e:
        logging.error(f"❌ ERROR CRÍTICO en la ejecución de DataPicking Consolidado: {e}")
        # Se lanza el error para que la herramienta de orquestación (Airflow) lo detecte.
        raise


if __name__ == '__main__':
    Ejecutar_DataPicking_Consolidado()