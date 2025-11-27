@echo off

REM ##########################################################################
REM # CONFIGURACIÓN DE RUTAS Y EJECUCIÓN DEL SCRIPT DE CONSOLIDACIÓN (ETL) #
REM ##########################################################################

REM 1. DEFINIR LA RUTA BASE DEL PROYECTO
REM    Asegúrate de que esta ruta sea la carpeta principal: Python_Villa_Logistica
set RUTA_PROYECTO="D:\MASTER PROYECTOS\LOGISTICA\Python_Villa_Logistica"

REM Navega a la carpeta principal del proyecto
cd %RUTA_PROYECTO%

REM --------------------------------------------------------------------------

REM 2. ACTIVAR EL ENTORNO VIRTUAL
REM    Usamos 'call' para que el script siga ejecutándose después de la activación.
REM    El nombre de tu entorno es .venv
call .venv\Scripts\activate

REM --------------------------------------------------------------------------

REM 3. EJECUTAR EL SCRIPT PRINCIPAL
REM    - Ejecuta el script de consolidación ubicado en la carpeta 'Scripts'.
REM    - Redirecciona la salida (mensajes de log INFO, WARNING) y los errores (2>&1)
REM      a un archivo de log específico.

set SCRIPT_NAME=Consolidar_Picking.py
set LOG_FILE=.\Log\Log_%SCRIPT_NAME%.log

REM Comando de Ejecución (Usamos 'python ruta\script.py' sin -m)
python Scripts\%SCRIPT_NAME% > %LOG_FILE% 2>&1

REM --------------------------------------------------------------------------

REM 4. MANEJO FINAL (Opcional)
REM    - Opcional: Desactivar el entorno (No siempre es necesario en un .bat de tarea programada)
REM deactivate

REM    - Opcional: Pausar la consola si lo ejecutas manualmente (Quitar el REM para usar)
REM pause