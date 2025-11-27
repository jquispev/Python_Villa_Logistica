import os
import pandas as pd
import logging
from pathlib import Path
from dotenv import load_dotenv
from src.log.logging import configurar_logging


def Ejecutar_Empleados():
    # === Configuración de logging ===
    Archivo = Path(__file__).stem
    configurar_logging(Archivo)

    logging.info("Iniciando ejecución de procesamiento de Empleados.xlsx")

    try:
        # =========================
        # Cargar variables de entorno (.env opcional)
        # =========================
        load_dotenv()
        archivo = os.getenv("ARCHIVO_EMPLEADOS", r"C:/MASTER_BI/SSIS_GESTION_HUMANA/Python_Gestion_Humana/Adjuntos/Empleados.xlsx")

        salida_txt = os.getenv("SALIDA_TXT_EMPLEADOS", r"./Output_Data_csv/Archivo_Empleados_BUK.csv")



        # Crear carpeta de salida si no existe
        os.makedirs(os.path.dirname(salida_txt), exist_ok=True)

        # =========================
        # 1) Detectar fila de cabecera
        # =========================
        raw = pd.read_excel(archivo, header=None, dtype=str)
        hdr_row = next(
            (i for i, r in raw.iterrows()
             if r.astype(str).str.contains("Boleta de Pago - Período", na=False).any()),
            None
        )
        if hdr_row is None:
            raise ValueError("No se encontró la cabecera 'Boleta de Pago - Período'.")

        df = pd.read_excel(archivo, header=hdr_row, dtype=str)
        logging.info(f"Cabecera detectada en fila {hdr_row}. Filas cargadas: {len(df)}")

        # =========================
        # 2) Renombrar columnas
        # =========================
        mapa = {
            "Boleta de Pago - Período": "Periodo",
            "Empleado - ID Empleado": "Emp_ID",
            "Empleado - Número de Documento": "Doc_Num",
            "Empleado - Tipo de Documento": "Doc_Tipo",
            "Empleado - Estado Civil": "Estado_Civil",
            "Empleado - Estado": "Emp_Estado",
            "Empleado - Nombre Completo": "Nom_Completo",
            "Empresa - Nombre Empresa": "Empresa",
            "Trabajo - Fecha Ingreso Compañía": "Fec_Ing",
            "Trabajo - Fecha Término Trabajo": "Fec_Term",
            "Empleado - Situación Educativa": "Educ_Sit",
            "Empleado - Tipo Centro de Formación Perú": "Centro_Tipo",
            "Empleado - Carrera": "Carrera",
            "Empleado - Sexo": "Sexo",
            "Empleado - Fecha de Nacimiento": "Fec_Nac",
            "Empleado - Distrito": "Distrito",
            "Empleado - Departamento": "Departamento",
            "Empleado - Nacionalidad": "Nacionalidad",
            "Empleado - Provincia": "Provincia",
            "Trabajo - Tipo de Contrato": "Tipo_Contrato",
            "Trabajo - Nombre Área": "Area_Nom",
            "Trabajo - Cargo": "Cargo",
            "Trabajo - Cargo Supervisor": "Cargo_Sup",
            "Campos Personalizados de Empleado - Horario Asignado": "Horario_Asig",
            "Trabajo - Nombre Sub-área Asignada(o)": "Subarea_Asig_Nom",
            "Trabajo - Nombre Sub-área Nivel 1": "Subarea_N1_Nom",
            "Trabajo - Nombre Sub-área Nivel 2": "Subarea_N2_Nom",
            "Trabajo - Nombre Sub-área Nivel 3": "Subarea_N3_Nom",
            "Trabajo - ID Sub-área Asignada(o)": "Subarea_Asig_ID",
            "Trabajo - ID Sub-área Nivel 1": "Subarea_N1_ID",
            "Trabajo - ID Sub-área Nivel 2": "Subarea_N2_ID",
            "Trabajo - ID Sub-área Nivel 3": "Subarea_N3_ID",
            "Trabajo - Región Área": "Area_Region",
            "Trabajo - Razón de Término": "Razon_Termino",
            "Vacaciones - Saldo de Vacaciones Legales Truncas": "Vacaciones_Legales",
            "Vacaciones - Vacaciones Legales Pendientes": "Vacaciones_Pendientes",
            "Vacaciones - Saldo de Vacaciones Legales Vencidas": "Vacaciones_Vencidas",
            "Centro de Costo - Cód Tienda":"Centro_Costo",
        }
        df = df.rename(columns={k: v for k, v in mapa.items() if k in df.columns})

        # =========================
        # 3) Crear campo Tiempo_Id
        # =========================
        if "Periodo" in df.columns:
            df["Tiempo_Id"] = pd.to_datetime(df["Periodo"], errors="coerce").dt.strftime("%Y%m%d")
        
        if "Periodo" in df.columns:
            #df["Fecha_Corte"] = pd.to_datetime(df["Periodo"], errors="coerce").dt.date
            df["Fecha_Corte"] = pd.to_datetime(df["Periodo"], errors="coerce").dt.strftime("%Y-%m-%d")



        # =========================
        # 4) Reordenar columnas
        # =========================
        orden_preferido = [
            "Tiempo_Id", "Periodo", "Emp_ID", "Nom_Completo", "Doc_Num", "Doc_Tipo",
            "Estado_Civil", "Emp_Estado", "Empresa",
            "Fec_Ing", "Fec_Term", "Educ_Sit", "Centro_Tipo", "Carrera", "Sexo",
            "Fec_Nac", "Distrito", "Departamento", "Provincia", "Nacionalidad",
            "Tipo_Contrato", "Centro_Costo","Area_Nom", "Cargo", "Cargo_Sup", "Horario_Asig",
            "Subarea_Asig_Nom", "Subarea_N1_Nom", "Subarea_N2_Nom", "Subarea_N3_Nom",
            "Subarea_Asig_ID", "Subarea_N1_ID", "Subarea_N2_ID", "Subarea_N3_ID",
            "Area_Region", "Razon_Termino",
            "Vacaciones_Legales", "Vacaciones_Pendientes", "Vacaciones_Vencidas"
        ]

        cols_finales = [c for c in orden_preferido if c in df.columns] + [c for c in df.columns if c not in orden_preferido]
        df = df[cols_finales]

        # =========================
        # 5) Exportar a TXT (tabulado)
        # =========================

#df.to_csv("./Output_Data_csv/Empleados.csv", index=False, sep="|", encoding="cp1252")

        df.to_csv(salida_txt, index=False, sep="|", encoding="cp1252")
        logging.info(f"✅ TXT generado: {salida_txt} | Filas: {len(df)} | Cols: {len(df.columns)}")

    except Exception as e:
        logging.error(f"Error general en la ejecución: {e}")
        raise


if __name__ == '__main__':
    Ejecutar_Empleados()
