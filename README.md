# Universal Viewer

Кроссплатформенный просмотрщик изображений (JPG, PNG, BMP, GIF, WEBP) и PDF
с листанием всех файлов в папке. Каждая страница PDF — отдельный слайд.

## Управление

- Стрелка вправо / Пробел — следующий файл или страница
- Стрелка влево — предыдущий
- O — выбрать папку
- Esc — выход

## Запуск из исходников

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python viewer.py /путь/к/папке

## Локальная сборка

Linux / macOS:

    ./scripts/build.sh

Windows:

    scripts\build.bat

## Релиз

    ./scripts/release.sh 1.0.0

GitHub Actions соберёт viewer-windows.exe, viewer-linux, viewer-macos
и прикрепит их к релизу.
