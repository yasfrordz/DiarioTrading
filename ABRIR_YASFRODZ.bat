@echo off
setlocal
title YasFroRdz v0.19.7
cd /d "%~dp0"

set "PY_CMD="
set "PY_REASON="

rem 1) Preferir Python compatible (3.10-3.14) que ya tenga MetaTrader5 instalado
call :try_mt5 "py -3.13"
if not defined PY_CMD call :try_mt5 "py -3.12"
if not defined PY_CMD call :try_mt5 "py -3.14"
if not defined PY_CMD call :try_mt5 "py -3.11"
if not defined PY_CMD call :try_mt5 "py -3.10"
if not defined PY_CMD call :try_mt5 "py -3"
if not defined PY_CMD call :try_mt5 "python"

rem 2) Si ninguno tiene MetaTrader5, usar el primero compatible disponible
if not defined PY_CMD call :try_py "py -3.13"
if not defined PY_CMD call :try_py "py -3.12"
if not defined PY_CMD call :try_py "py -3.14"
if not defined PY_CMD call :try_py "py -3.11"
if not defined PY_CMD call :try_py "py -3.10"
if not defined PY_CMD call :try_py "py -3"
if not defined PY_CMD call :try_py "python"

if not defined PY_CMD (
    echo.
    echo [ERROR] No se encontro Python 3 en este equipo.
    echo Instala Python 3.13 desde python.org o Microsoft Store y vuelve a intentarlo.
    echo.
    pause
    exit /b 1
)

echo Iniciando YasFroRdz v0.19.7 con %PY_CMD% (%PY_REASON%)...
%PY_CMD% server.py %*
if errorlevel 1 (
    echo.
    echo [ERROR] YasFroRdz se cerro con un error. Revisa yasfrordz_error.log.
    echo.
    pause
    exit /b 1
)
endlocal
exit /b 0

:try_mt5
%~1 -c "import MetaTrader5" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=%~1"
    set "PY_REASON=MetaTrader5 disponible"
)
exit /b 0

:try_py
%~1 -c "import sys" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=%~1"
    set "PY_REASON=sin MetaTrader5 instalado"
)
exit /b 0
