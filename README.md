# Universal Viewer

Просмотрщик изображений (JPG, PNG, BMP, GIF, WEBP) и PDF с листанием всех файлов в папке.
Каждая страница PDF — отдельный слайд.

## Платформы

- Windows: UniversalViewer-Setup-x.y.z.exe (обновляется поверх старой версии)
- Ubuntu/Debian: universal-viewer_x.y.z_amd64.deb
- Android: UniversalViewer-x.y.z.apk

## Проверка обновлений

Приложение при запуске проверяет последний релиз на GitHub:
https://github.com/elistratovalexey/Universal-viewer/releases/latest

Если вышла новая версия — предложит открыть загрузку нужного файла
(.exe / .deb / .apk). Ручная проверка: клавиша U или кнопка «Обновления»
на десктопе, кнопка «Обн.» на Android.

Установка нового файла поверх старого = обновление (данные сохраняются).

## Горячие клавиши (десктоп)

    Вправо / Пробел / PgDn — следующий      Влево / PgUp — предыдущий
    Home / End — первый / последний         Колесо мыши — зум
    Перетаскивание — панорама (в зуме)      F — вписать, 1 — 100%
    + / - — зум                             R — поворот на 90 градусов
    S — слайдшоу                            F11 — полный экран
    O — открыть папку                       U — проверить обновления
    Esc — выйти из полного экрана / закрыть

Android: свайпы — листание, двойной тап — зум 2.5x с панорамированием.

## Установка и обновление

Ubuntu:

    sudo apt install ./universal-viewer_1.1.0_amd64.deb

Windows: запустите новый Setup-файл поверх старой версии.
Android: установите новый APK поверх старого (подпись одна и та же).

## Android: ключ подписи (один раз!)

    sudo apt install -y openjdk-17-jdk-headless
    ./scripts/make_android_keystore.sh

Секреты репозитория (Settings -> Secrets and variables -> Actions):

    ANDROID_KEYSTORE_BASE64     — base64-строка из вывода скрипта
    ANDROID_KEYSTORE_PASSWORD   — пароль хранилища
    ANDROID_KEY_PASSWORD        — пароль ключа

ХРАНИТЕ universal-viewer.keystore и пароли вечно — без них обновления
Android-версии невозможны. В git ключ не попадает (.gitignore).

## Релиз

    ./scripts/release.sh 1.1.0

Версия автоматически вшивается в приложения при сборке (CI),
versionCode Android = major*1000000 + minor*1000 + patch.
