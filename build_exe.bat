@echo off
REM Builds dist\SolarScope\SolarScope.exe. Run from this folder, the exe uses this folder's data and models.
cd /d %~dp0
if not exist .venv (
    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
)
.venv\Scripts\python -m pip install -q pyinstaller
.venv\Scripts\pyinstaller --noconfirm --windowed --name SolarScope ^
    --collect-submodules solarscope --exclude-module tkinter --hidden-import PySide6.QtWebEngineWidgets ^
    run.py
if exist build rmdir /s /q build
if exist SolarScope.spec del SolarScope.spec
echo.
echo Done: dist\SolarScope\SolarScope.exe
pause
