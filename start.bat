@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"
set "ROOT=%CD%"
set "PORT=8000"
set "FORCE_BUILD=0"

for %%A in (%*) do (
    if /I "%%~A"=="--build" (
        set "FORCE_BUILD=1"
    ) else (
        set "PORT=%%~A"
    )
)

echo ==================================================
echo   AuraRupee - Unified Full-Stack Launcher
echo ==================================================

if "%FORCE_BUILD%"=="1" goto :build_frontend
if not exist "%ROOT%\frontend\AuraRupee\dist\index.html" goto :build_frontend
goto :check_backend

:build_frontend
echo [1/3] Preparing AuraRupee frontend...
pushd "%ROOT%\frontend\AuraRupee"
if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install --legacy-peer-deps
    if errorlevel 1 (
        popd
        echo ERROR: Frontend npm install failed.
        pause
        exit /b 1
    )
)
echo Building frontend production bundle...
call npm run build
if errorlevel 1 (
    popd
    echo ERROR: Frontend build failed.
    pause
    exit /b 1
)
popd

:check_backend
set "PYTHON_EXE=%ROOT%\backend\.venv311\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    echo [2/3] Creating Python virtual environment and installing backend dependencies...
    python -m venv "%ROOT%\backend\.venv311"
    if errorlevel 1 (
        echo ERROR: Failed to create Python virtual environment. Ensure Python 3.11+ is installed.
        pause
        exit /b 1
    )
    "%PYTHON_EXE%" -m pip install -r "%ROOT%\backend\requirements.txt"
    if errorlevel 1 (
        echo ERROR: Failed to install backend dependencies.
        pause
        exit /b 1
    )
) else (
    echo [2/3] Using existing backend environment: %PYTHON_EXE%
)

echo [3/3] Starting AuraRupee server at http://127.0.0.1:%PORT%
echo       API Docs available at http://127.0.0.1:%PORT%/docs
echo       Press Ctrl+C to stop the server.
echo.

if not defined AURARUPEE_NO_BROWSER (
    start "" /b cmd /c "timeout /t 4 /nobreak >nul && start http://127.0.0.1:%PORT%"
)

pushd "%ROOT%\backend"
"%PYTHON_EXE%" -m uvicorn app.main:app --host 127.0.0.1 --port %PORT%
set "EXIT_CODE=%ERRORLEVEL%"
popd

if not "%EXIT_CODE%"=="0" (
    echo.
    echo Server exited with code %EXIT_CODE%.
    pause
)
exit /b %EXIT_CODE%
