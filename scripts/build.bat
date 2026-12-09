@echo off
setlocal
cd /d %~dp0\..
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
pyinstaller --onedir --windowed --clean --noconfirm --name UniversalViewer --collect-all fitz viewer.py
where iscc >nul 2>nul
if %errorlevel%==0 (
  iscc installer\universal-viewer.iss
  echo Готово: dist\UniversalViewer-Setup-0.0.0.exe
) else (
  echo Inno Setup не найден. Приложение: dist\UniversalViewer\UniversalViewer.exe
)
