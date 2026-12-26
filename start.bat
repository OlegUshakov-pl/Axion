@echo off
rem ============================================================
rem  Axion - start local server + open browser. (Python 3.14 + OCCT)
rem  Uses project .venv when present, otherwise system Python.
rem  Pass extra args to tools\serve.py, e.g.  start.bat --port 8001
rem ============================================================
setlocal EnableDelayedExpansion
cd /d "%~dp0"

rem --- Choose interpreter --------------------------------------------
set "PY=python"
set "PY_ORIGIN=system PATH"
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
    set "PY_ORIGIN=.venv"
) else (
    echo [INFO] No .venv found; using system Python.
    echo     Run install.bat first for CPython 3.14 + OCCT + CadQuery + test tools.
)

rem --- Banner ---------------------------------------------------------
echo.
echo === Axion start ===
echo   app:      local server + browser
echo   url:      http://localhost:8000 ^(default; override with --port N^)
echo   python:   !PY_ORIGIN!  ^(!PY!^)

rem --- Verify Python 3.14 --------------------------------------------
"%PY%" -c "import sys;print('  version:  '+sys.version.split()[0]);print('  exe:      '+sys.executable);sys.exit(0 if (3,14)<=sys.version_info<(3,15) else 1)"
if errorlevel 1 (
    echo [WARN] CPython 3.14 recommended for OpenCascade + CadQuery wheels.
    echo     Run install.bat to create a Python 3.14 .venv.
)

rem --- Verify OCCT + CadQuery ---------------------------------------
"%PY%" -c "import cadquery,OCP;print('  cadquery: '+cadquery.__version__);print('  OCCT/OCP: ready');" >nul 2>nul
if errorlevel 1 (
    echo [WARN] OCCT not found: cadquery-ocp / OCP missing or not importable.
    echo     Face + edge selection requires OpenCascade. Run install.bat,
    echo     or install into current environment:
    echo       "%PY%" -m pip install -r requirements-kernel.txt
) else (
    "%PY%" -c "import cadquery,OCP;print('  cadquery: '+cadquery.__version__);print('  OCCT/OCP: ready');"
)

rem --- Frontend sanity ----------------------------------------------
if not exist "web\index.html" (
    echo [WARN] web\index.html not found; checkout may be incomplete.
)

rem --- Start server ---------------------------------------------------
echo.
echo   serving ^(Ctrl+C to stop^) ...
echo.

"%PY%" tools\serve.py --open %*
if errorlevel 1 (
    echo.
    echo [X] Axion server stopped with an error.
    pause
)
exit /b %errorlevel%
