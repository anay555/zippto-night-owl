@echo off
cd /d "%~dp0"
set "PYEXE=python"
if exist ".venv\Scripts\python.exe" set "PYEXE=.venv\Scripts\python.exe"
"%PYEXE%" -c "import urllib.request,webbrowser; assert urllib.request.urlopen('http://127.0.0.1:8516/_stcore/health',timeout=2).read()==b'ok'; webbrowser.open('http://127.0.0.1:8516')" 2>nul
if not errorlevel 1 exit /b 0
"%PYEXE%" -m streamlit run app.py --server.port 8516 --server.address 127.0.0.1 --server.headless false
if errorlevel 1 pause
