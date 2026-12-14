@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=python"
where python >nul 2>nul || set "PY=py"
%PY% -c "import openpyxl" 2>nul || %PY% -m pip install --user openpyxl
%PY% "code\experiments\build_thesis_excel.py"
if %errorlevel%==0 start "" "%~dp0benchmarks_thesis.xlsx"
echo.
pause
