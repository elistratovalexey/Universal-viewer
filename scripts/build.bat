@echo off
setlocal
cd /d %~dp0\..

python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller

pyinstaller ^
  --onefile ^
  --windowed ^
  --clean ^
  --noconfirm ^
  --name viewer-windows ^
  --collect-all fitz ^
  viewer.py

echo Готово: dist\viewer-windows.exe
