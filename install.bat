@echo off
rem ============================================================
rem  Axion - one-time setup for a new computer. (Python 3.14 + OCCT)
rem  Creates a local CPython 3.14 virtual environment, installs the app,
rem  test tooling, and the local OCCT (OpenCascade) B-rep kernel:
rem      cadquery 2.8.0 + cadquery-ocp (OpenCascade) + ezdxf
rem      + Playwright + Chromium  (test/browser suites)
rem      + dev/test libraries (pytest, fonttools, ...)
rem  Optional: GNU LibreDWG converters for DWG. Run start.bat afterwards.
rem ============================================================
setlocal EnableDelayedExpansion
cd /d "%~dp0"
echo.
echo === Axion setup - Python 3.14 + OpenCascade (OCCT) + CadQuery ===

rem --- 1. Locate CPython 3.14 ----------------------------------------
rem    cadquery-ocp (OpenCascade) ships CPython wheels for 3.14.
set "PY="
for %%V in (14) do if not defined PY call :try_py -3.%%V
if not defined PY call :try_py python3.14
if not defined PY call :try_py -3.14
if not defined PY call :try_py python
if not defined PY call :try_py ""
if not defined PY (
    echo [X] CPython 3.14 was not found.
    echo     Install Python 3.14 from https://www.python.org/downloads/ ^(tick "Add to PATH"^)
    echo     or from the Microsoft Store, then run this script again.
    pause
    exit /b 1
)
for /f "delims=" %%V in ('%PY% -c "import sys;print(str(sys.version_info[0])+chr(46)+str(sys.version_info[1])+chr(46)+str(sys.version_info[2]))"') do set "PYVER=%%V"
echo [1/6] Using Python %PYVER%: %PY%
%PY% -c "import sys;print('       '+sys.executable);sys.exit(0 if (3,14)<=sys.version_info<(3,15) else 1)"
if errorlevel 1 (
    echo [X] This setup requires CPython 3.14; found %PYVER%.
    echo     Install Python 3.14, or remove an incompatible .venv, then rerun.
    pause
    exit /b 1
)

rem --- 2. Create or reuse the local venv (must be CPython 3.14) -------
set "VPYVER="
if exist ".venv\Scripts\python.exe" (
    for /f "delims=" %%V in ('.venv\Scripts\python.exe -c "import sys;print(str(sys.version_info[0])+chr(46)+str(sys.version_info[1]))"') do set "VPYVER=%%V"
    ".venv\Scripts\python.exe" -c "import sys;sys.exit(0 if (3,14)<=sys.version_info<(3,15) else 1)" >nul 2>nul
    if not errorlevel 1 (
        echo [2/6] .venv already exists - reusing it ^(Python !VPYVER!^).
    ) else (
        echo [WARN] Existing .venv uses Python !VPYVER!, which cannot install OpenCascade on 3.14.
        set "RECREATE="
        set /p "RECREATE=       Recreate it with Python !PYVER!? The old one is kept [Y/n] "
        if /i not "!RECREATE:~0,1!"=="n" (
            set "BACKUP=.venv-backup-!VPYVER:.=-!-%RANDOM%"
            ren .venv "!BACKUP!"
            if errorlevel 1 (
                echo [X] Could not rename the old .venv; stopping to avoid mixing environments.
                pause
                exit /b 1
            )
            echo       Old environment kept as !BACKUP!
            echo [2/6] Creating virtual environment in .venv ...
            %PY% -m venv .venv
            if errorlevel 1 goto :venv_fail
        ) else (
            echo       Keeping the old .venv; the OCCT kernel will not work.
        )
    )
) else (
    echo [2/6] Creating virtual environment in .venv ...
    %PY% -m venv .venv
    if errorlevel 1 goto :venv_fail
)
set "VPY=.venv\Scripts\python.exe"

rem --- 3. Install app + dev + OCCT/CadQuery kernel + test libraries ---
echo [3/6] Installing Axion + dev/test tools + OpenCascade (cadquery + OCP + ezdxf) ...
"%VPY%" -m pip install --upgrade pip -q
"%VPY%" -m pip install -e . -r requirements-dev.txt -r requirements-kernel.txt
if errorlevel 1 (
    echo [X] pip install failed. Check your internet connection and rerun.
    pause
    exit /b 1
)
echo       Axion + dev tools + OpenCascade kernel installed.

rem Confirm OCCT (OCP / OpenCascade) + CadQuery are importable.
"%VPY%" -c "import cadquery,OCP; print('       cadquery',cadquery.__version__); import importlib.metadata as m; print('       cadquery-ocp',m.version('cadquery-ocp')); print('       OCCT provider','OpenCascade via CadQuery'); print('       OCP module',OCP.__file__)"
if errorlevel 1 (
    echo [X] CadQuery/OCP did not import. The OCCT kernel is required for face/edge selection.
    pause
    exit /b 1
)

rem --- 4. Playwright Chromium for browser/verification tests ----------
echo [4/6] Installing Playwright Chromium (browser tests + verify) ...
"%VPY%" -m playwright install chromium
if errorlevel 1 (
    echo [WARN] Playwright Chromium install failed; app still works, browser tests need Chromium.
) else (
    echo       Playwright Chromium installed.
    rem Point browser tests at Playwright's Chromium unless CHROMIUM_PATH is set.
    set "CHROMIUM_EXE="
    set "CHROMIUM_TMP=%TEMP%\axion-chromium-path.txt"
    "%VPY%" -c "from playwright.sync_api import sync_playwright;p=sync_playwright().start();print(p.chromium.executable_path);p.stop()" > "!CHROMIUM_TMP!" 2>nul
    if exist "!CHROMIUM_TMP!" (
        set /p CHROMIUM_EXE=<"!CHROMIUM_TMP!"
        del "!CHROMIUM_TMP!" >nul 2>nul
    )
    if exist "!CHROMIUM_EXE!" (
        if not defined CHROMIUM_PATH (
            setx CHROMIUM_PATH "!CHROMIUM_EXE!" >nul 2>nul
            set "CHROMIUM_PATH=!CHROMIUM_EXE!"
            echo       CHROMIUM_PATH set to !CHROMIUM_EXE! ^(restart terminal after setup^).
        ) else (
            echo       CHROMIUM_PATH already set to !CHROMIUM_PATH!.
        )
    )
)

rem --- 5. Optional DWG codec: GNU LibreDWG converters ----------------
set "INSTALL_DWG="
set /p "INSTALL_DWG=Install the GNU LibreDWG DWG codec (dwg2dxf / dxf2dwg, ~12 MB)? [Y/n] "
if /i "!INSTALL_DWG:~0,1!"=="n" (
    echo [5/6] Skipped DWG codec. DWG files will open without conversion for now.
    goto :node_check
)
set "DWG_DIR=%LOCALAPPDATA%\Programs\LibreDWG"
if exist "%DWG_DIR%\dwg2dxf.exe" (
    echo [5/6] LibreDWG is already installed at %DWG_DIR%
) else (
    echo [5/6] Downloading LibreDWG Windows build ...
    powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $r=Invoke-RestMethod 'https://api.github.com/repos/LibreDWG/libredwg/releases/latest'; $a=$r.assets | Where-Object { $_.name -like '*win64.zip' } | Select-Object -First 1; if (-not $a) { throw 'No win64.zip asset in latest LibreDWG release.' }; New-Item -ItemType Directory -Force -Path \"$env:LOCALAPPDATA\Programs\LibreDWG\" | Out-Null; $zip=Join-Path $env:TEMP 'libredwg.zip'; Invoke-WebRequest $a.browser_download_url -OutFile $zip; Expand-Archive $zip -DestinationPath \"$env:LOCALAPPDATA\Programs\LibreDWG\" -Force; Remove-Item $zip"
    if errorlevel 1 (
        echo [WARN] Download failed. DWG conversion stays unavailable;
        echo     install dwg2dxf manually from https://github.com/LibreDWG/libredwg/releases
    ) else (
        echo       Downloaded and extracted to %DWG_DIR%
    )
)
if exist "%DWG_DIR%\dwg2dxf.exe" (
    set "DWG_PATH_ENTRY=%DWG_DIR%"
    call :addpath
    echo       Added to the user PATH. Restart any open terminal windows.
)
:node_check

rem --- 6. Final component check --------------------------------------
echo [6/6] Component check:
where node >nul 2>nul && (echo       node: found ^(needed for node test suites^)) || (echo       node: not found ^(optional; needed only to run node test suites^))
where git >nul 2>nul && (echo       git: found) || (echo       git: not found ^(optional^))
if exist ".venv\Scripts\python.exe" (echo       venv: .venv ready ^(Python 3.14 + OCCT + CadQuery^))
echo.
echo       python   : %PYVER%
echo       cadquery : installed in .venv ^(OCCT / OpenCascade via cadquery-ocp^)
echo       kernel   : face + edge selection + B-rep rebuild enabled
echo.

echo.
echo === Setup finished ===
echo Start the application with:  start.bat  ^(serves http://localhost:8000^)
echo Run core tests with:         .venv\Scripts\python.exe -m pytest tests\core
echo Run verification with:       .venv\Scripts\python.exe tools\verify.py
pause
exit /b 0

rem --- failure path for venv creation -------------------------------
:venv_fail
echo [X] Could not create the venv.
pause
exit /b 1

rem --- helper: accept "py -3.X" (or plain python for an empty argument) ---
rem     Only CPython 3.14 is offered for the venv that hosts OpenCascade.
:try_py
set "TRY_PY_ARGS=%~1"
if not defined TRY_PY_ARGS (
    python -c "import sys;sys.exit(0 if (3,14)<=sys.version_info<(3,15) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=python"
    exit /b 0
)
if /i "%TRY_PY_ARGS%"=="python" (
    python -c "import sys;sys.exit(0 if (3,14)<=sys.version_info<(3,15) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=python"
    exit /b 0
)
if /i "%TRY_PY_ARGS%"=="python3.14" (
    python3.14 -c "import sys;sys.exit(0 if (3,14)<=sys.version_info<(3,15) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=python3.14"
    exit /b 0
)
if /i "%TRY_PY_ARGS%"=="-3.14" (
    py -3.14 -c "import sys;sys.exit(0 if (3,14)<=sys.version_info<(3,15) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=py -3.14"
    exit /b 0
)
if /i "%TRY_PY_ARGS%"=="-3" (
    rem kept for robustness; only accepts actual 3.14
    exit /b 0
)
rem generic fallback: py -3.14 style argument (e.g. -3.14)
py %TRY_PY_ARGS% -c "import sys;sys.exit(0 if (3,14)<=sys.version_info<(3,15) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=py %TRY_PY_ARGS%"
exit /b 0

rem --- helper: add a directory to the user PATH if missing ----------
:addpath
powershell -NoProfile -Command "$p=$env:DWG_PATH_ENTRY; if (-not $p) { exit 1 }; $u=[Environment]::GetEnvironmentVariable('Path','User'); if ($u -notlike ('*'+$p+'*')) { [Environment]::SetEnvironmentVariable('Path', ($u.TrimEnd(';')+';'+$p), 'User'); 'added to user PATH' } else { 'already on PATH' }"
exit /b 0
