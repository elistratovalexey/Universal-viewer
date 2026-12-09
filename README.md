# Universal Viewer

Просмотрщик изображений (JPG, PNG, BMP, GIF, WEBP) и PDF с листанием всех файлов в папке.
Каждая страница PDF — отдельный слайд.

## Платформы

- Windows: установщик UniversalViewer-Setup-x.y.z.exe (обновляется поверх старой версии)
- Ubuntu/Debian: пакет universal-viewer_x.y.z_amd64.deb
- Android: UniversalViewer-x.y.z.apk (Kivy, PDF через системный PdfRenderer)

## Установка и обновление

Ubuntu:

    sudo apt install ./universal-viewer_1.0.0_amd64.deb

Повторная установка нового .deb обновляет программу поверх старой.

Windows: запустите новый Setup-файл — он обновит существующую установку.

Android: установите новый APK поверх старого — система предложит «Обновить».
При первом запуске дайте приложению «Доступ ко всем файлам».

## Android: ключ подписи (один раз!)

1. Установите Java и создайте ключ:

    sudo apt install -y openjdk-17-jdk-headless
    ./scripts/make_android_keystore.sh

2. В репозитории: Settings -> Secrets and variables -> Actions -> New repository secret:

    ANDROID_KEYSTORE_BASE64     — строка base64, которую вывел скрипт
    ANDROID_KEYSTORE_PASSWORD   — пароль хранилища, введённый при создании
    ANDROID_KEY_PASSWORD        — пароль ключа (если нажали Enter — тот же пароль)

3. СОХРАНИТЕ universal-viewer.keystore и пароли в надёжном месте.
   Без этого ключа обновления Android-версии невозможны.
   Файл ключа намеренно исключён из git (.gitignore).

## Релиз

    ./scripts/release.sh 1.1.0

GitHub Actions соберёт установщик Windows, .deb и подписанный APK и прикрепит к релизу.
versionCode Android вычисляется из версии: major*1000000 + minor*1000 + patch.

## Управление

Десктоп: стрелки/пробел — листание, O — папка, Esc — выход.
Android: свайпы влево/вправо, кнопки «Назад/Вперёд», кнопка «Папка».
