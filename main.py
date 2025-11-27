import os
from dotenv import load_dotenv
from src.log.logging import (configurar_logging)
# ------------------ Importar todas las funciones principales ------------------
#STG_DIM_TIENDA_M2
# Compras
from Scripts.Fact_Evaluacion_Jefe_Ventas import Ejecutar_Tablero_Jefe_Ventas
from Scripts.Fact_Evaluacion_Jefe_Decoracion import Ejecutar_Tablero_Jefe_Decoracion
from Scripts.Fact_Evaluacion_Decoradoras import Ejecutar_Tablero_Decoradoras
from Scripts.Fact_Evaluacion_Supervisora import Ejecutar_Tablero_Supervisora
from Scripts.Fact_Encuentas_Clima_Laboral import Ejecutar_Tablero_Clima_Laboral
from Scripts.Fact_Encuentas_Clima_Laboral_Villa import Ejecutar_Tablero_Clima_Laboral_Villa
#from Scripts.Dim_Tableros_Monday import Ejecutar_Tablero_Clima_Laboral_Villa

from Scripts.Fact_Encuesta_Pulso import Ejecutar_Encuesta_Pulso
from Scripts.Fact_Cursos_Capacitaciones import Ejecutar_Horas_Formacion
from Scripts.Dim_Cursos_Capacitaciones import Ejecutar_Cursos_Capacitaciones

from pathlib import Path

# ------------------ Cargar .env y conexión ------------------

load_dotenv('.env')


def main():
   
    Archivo = Path(__file__).stem
    #sArchivo='Wps_Ejecucion_Exito'
    configurar_logging(Archivo)
    #conexion = conectar_hana(address, port, user, password)

    # Ejecutar scripts de compras
    
    #Ejecutar_Dim_Tiendas_Metros()
    #Ejecutar_Tablero_Jefe_Ventas()
    #Ejecutar_Tablero_Jefe_Decoracion()
    #Ejecutar_Tablero_Decoradoras()
    #Ejecutar_Tablero_Supervisora()
    #Ejecutar_Tablero_Clima_Laboral()
    #Ejecutar_Encuesta_Pulso()
    #Ejecutar_Horas_Formacion()
    Ejecutar_Tablero_Clima_Laboral_Villa()
    #Ejecutar_Cursos_Capacitaciones()

    #(conexion)

if __name__ == '__main__':
    main()
