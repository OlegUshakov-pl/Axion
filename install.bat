@echo off
rem ============================================================
rem  Axion - one-time setup for a new computer.
rem  Creates a local Python venv on a version supported by OpenCascade,
rem  installs the app + dev dependencies and (optionally) the local
rem  OCCT kernel and the GNU LibreDWG DWG codec.
rem  The application itself needs no packages to run; the venv
rem  is for the app package, tests and tooling. Run start.bat afterwards.
rem ============================================================
setlocal EnableDelayedExpansion
cd /d "%~dp0"
echo.
echo === Axion setup ===

rem --- 1. Locate a Python supported by the optional OpenCascade kernel ---
rem    cadquery-ocp (OpenCascade) ships CPython wheels for 3.11-3.14 only.
rem    Require CPython 3.11+ here (pyproject.toml allows >=3.10 for the
rem    headless core, but this setup + optional kernel need 3.11+; install.sh
rem    uses 3.11+; verification is recorded on 3.14). Prefer the newest.
set "PY="
set "PYVER="
for %%V in (14 13 12 11) do if not defined PY call :try_py -3.%%V
if not defined PY call :try_py -3
if not defined PY call :try_py ""
if not defined PY (
    echo [X] Python 3.11+ was not found.
    echo     Install Python from https://www.python.org/downloads/ ^(tick "Add to PATH"^)
    echo     or from the Microsoft Store, then run this script again.
    pause
    exit /b 1
)
for /f "delims=" %%V in ('%PY% -c "import sys;print(str(sys.version_info[0])+chr(46)+str(sys.version_info[1]))"') do set "PYVER=%%V"
echo [1/6] Using Python %PYVER%: %PY%
%PY% -c "import sys;print('       '+sys.executable)"

rem --- 2. Create the local venv ---
set "VPYVER="
if exist ".venv\Scripts\python.exe" (
    for /f "delims=" %%V in ('.venv\Scripts\python.exe -c "import sys;print(str(sys.version_info[0])+chr(46)+str(sys.version_info[1]))"') do set "VPYVER=%%V"
    ".venv\Scripts\python.exe" -c "import sys;sys.exit(0 if (3,11)<=sys.version_info<(3,15) else 1)" >nul 2>nul
    if not errorlevel 1 (
        echo [2/6] .venv already exists - reusing it ^(Python !VPYVER!^).
    ) else (
        echo [WARN] Existing .venv uses Python !VPYVER!, which cannot install OpenCascade.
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
            echo       Keeping the old .venv; the optional B-rep kernel will not work.
        )
    )
) else (
    echo [2/6] Creating virtual environment in .venv ...
    %PY% -m venv .venv
    if errorlevel 1 goto :venv_fail
)
set "VPY=.venv\Scripts\python.exe"

rem --- 3. Install app + dev/test dependencies inside the venv ---
echo [3/6] Installing Axion + dev dependencies (pytest, playwright, ezdxf, fonttools) ...
"%VPY%" -m pip install --upgrade pip -q
"%VPY%" -m pip install -e . -r requirements-dev.txt -q
if errorlevel 1 (
    echo [X] pip install failed. Check your internet connection and rerun.
    pause
    exit /b 1
)
echo       Axion + dev dependencies installed.

rem --- 4. Optional local OpenCascade B-rep kernel (large download) ---
set "VPYVER="
for /f "delims=" %%V in ('%VPY% -c "import sys;print(str(sys.version_info[0])+chr(46)+str(sys.version_info[1]))"') do set "VPYVER=%%V"
"%VPY%" -c "import sys;sys.exit(0 if (3,11)<=sys.version_info<(3,15) else 1)" >nul 2>nul
if errorlevel 1 (
    echo [4/6] Skipping OpenCascade kernel: venv Python !VPYVER! is not supported ^(requires 3.11-3.14^).
) else (
    set "INSTALL_OCCT="
    set /p "INSTALL_OCCT=Install the optional OpenCascade B-rep kernel ~400 MB? [Y/n] "
    if /i not "!INSTALL_OCCT:~0,1!"=="n" (
        echo [4/6] Installing OpenCascade kernel ^(cadquery + OCP^) ...
        "%VPY%" -m pip install -r requirements-kernel.txt -q
        if errorlevel 1 (
            echo [WARN] Kernel install failed; the app still works without it.
        ) else (
            echo       OpenCascade kernel installed.
        )
    ) else (
        echo [4/6] Skipped OpenCascade kernel; install later with requirements-kernel.txt.
    )
)

rem --- 5. Optional DWG codec: GNU LibreDWG converters ---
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

rem --- 6. Report auxiliary tools ---
echo [6/6] Component check:
where node >nul 2>nul && (echo       node: found ^(needed only for the node test suites^)) || (echo       node: not found ^(optional; needed only to run node test suites^))
where git >nul 2>nul && (echo       git: found) || (echo       git: not found ^(optional^))
if exist ".venv\Scripts\python.exe" (echo       venv: .venv ready)

echo.
echo === Setup finished ===
echo Start the application with:  start.bat  ^(serves http://localhost:8000^)
echo Run core tests with:         .venv\Scripts\python.exe -m pytest tests\core
echo Run browser test suites: see tools\serve.py + tests\ folder docs.
pause
exit /b 0

rem --- failure path for venv creation ---
:venv_fail
echo [X] Could not create the venv.
pause
exit /b 1

rem --- helper: accept "py -3.X" (or plain python for an empty argument) ---
rem     Only CPython 3.11-3.14 is offered for the venv that may host OpenCascade.
:try_py
set "TRY_PY_ARGS=%~1"
if not defined TRY_PY_ARGS (
    python -c "import sys;sys.exit(0 if (3,11)<=sys.version_info<(3,15) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=python"
    exit /b 0
)
py %TRY_PY_ARGS% -c "import sys;sys.exit(0 if (3,11)<=sys.version_info<(3,15) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=py %TRY_PY_ARGS%"
exit /b 0

rem --- helper: add a directory to the user PATH if missing ---
:addpath
powershell -NoProfile -Command "$p=$env:DWG_PATH_ENTRY; if (-not $p) { exit 1 }; $u=[Environment]::GetEnvironmentVariable('Path','User'); if ($u -notlike ('*'+$p+'*')) { [Environment]::SetEnvironmentVariable('Path', ($u.TrimEnd(';')+';'+$p), 'User'); 'added to user PATH' } else { 'already on PATH' }"
exit /b 0
