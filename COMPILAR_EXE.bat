@echo off
setlocal
title Compilar YasFroRdz v0.19.7 (.exe)
cd /d "%~dp0"

echo =========================================================
echo   Compilador automatico YasFroRdz v0.19.7 (Windows 11)
echo =========================================================
echo.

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
  echo [ERROR] No se encontro Python 3 en este equipo.
  echo Instala Python 3.13 desde python.org marcando 'Add Python to PATH'.
  pause
  exit /b 1
)

echo Usando Python: %PY_CMD% (%PY_REASON%)
echo.

echo [1/4] Verificando / instalando PyInstaller (obligatorio)...
%PY_CMD% -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
  %PY_CMD% -m pip install --upgrade pyinstaller
  if errorlevel 1 (
    echo [ERROR] No se pudo instalar PyInstaller. Revisa tu conexion a Internet.
    pause
    exit /b 1
  )
)

echo [2/4] Intentando instalar pywebview (opcional, ventana nativa propia)...
%PY_CMD% -c "import webview" >nul 2>&1
if errorlevel 1 (
  %PY_CMD% -m pip install --upgrade pywebview
  if errorlevel 1 (
    echo [AVISO] No se pudo instalar pywebview. El .exe abrira usando Microsoft Edge.
  )
)

echo [3/4] Intentando instalar MetaTrader5 (opcional, sincronizacion MT5)...
%PY_CMD% -c "import MetaTrader5" >nul 2>&1
if errorlevel 1 (
  %PY_CMD% -m pip install --upgrade MetaTrader5
  if errorlevel 1 (
    echo [AVISO] No se pudo instalar MetaTrader5. El .exe funcionara igual sin MT5.
  )
)

echo [4/4] Compilando YasFroRdz.exe con %PY_CMD%...
%PY_CMD% -m PyInstaller --clean --noconfirm YasFroRdz.spec
if errorlevel 1 (
  echo [ERROR] La compilacion fallo. Revisa los mensajes anteriores.
  pause
  exit /b 1
)

if not exist "dist\YasFroRdz.exe" (
  echo [ERROR] No se genero dist\YasFroRdz.exe.
  pause
  exit /b 1
)

echo Comprobando que MetaTrader5 carga dentro del .exe...
"dist\YasFroRdz.exe" --check-mt5
if errorlevel 1 (
  echo [ERROR] El .exe NO puede cargar MetaTrader5. Detalle en %%LOCALAPPDATA%%\TradingJournalYAS\yasfrordz_error.log
  pause
  exit /b 1
)
echo [OK] MetaTrader5 carga correctamente en el .exe.

for %%I in ("dist\YasFroRdz.exe") do (
  echo.
  echo =========================================================
  echo   LISTO! YasFroRdz.exe compilado correctamente
  echo =========================================================
  echo   Archivo: %%~fI
  echo   Tamano:  %%~zI bytes
  echo   Python:  %PY_CMD% (%PY_REASON%)
  echo.
  echo   Para crear un acceso directo en tu Escritorio:
  echo   1. Haz clic derecho sobre YasFroRdz.exe
  echo   2. Elige 'Mostrar mas opciones' ^> 'Enviar a' ^> 'Escritorio (crear acceso directo)'
  echo.
  echo   Tus datos viven seguros en %%LOCALAPPDATA%%\TradingJournalYAS\
  echo =========================================================
)
start "" explorer.exe "dist"
echo.
pause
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
