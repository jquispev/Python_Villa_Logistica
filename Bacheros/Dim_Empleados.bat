
@echo off
REM Navega a la carpeta donde está el entorno virtual

cd  "C:\MASTER_BI\SSIS_GESTION_HUMANA\Python_Gestion_Humana"

REM Activa el entorno virtual
call venv\Scripts\activate

REM Ejecuta el script principal
python -m Scripts.Dim_Empleados > ".\src\log\Error\Error_Dim_Empleados.log" 2>&1

REM Desactiva el entorno virtual
REM deactivate

REM Pausa para ver cualquier mensaje de error o confirmación
REM pause