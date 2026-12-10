[app]
title = Universal Viewer
package.name = universalviewer
package.domain = org.elistratov
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version.regex = __version__ = ['"](.*)['"]
version.filename = %(source.dir)s/main.py
requirements = python3,kivy==2.3.0,pillow,pyjnius,android
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,READ_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE,VIBRATE
android.api = 34
android.minapi = 24
android.ndk = 25b
android.ndk_api = 24
android.archs = arm64-v8a
android.release_artifact = apk
android.numeric_version = 1
android.allow_backup = True
android.accept_sdk_license = True
p4a.branch = v2024.01.21

android.sdk_path = ~/android-sdk

android.ndk_path = ~/android-sdk/ndk/25.2.9519653

android.skip_update = True

[buildozer]
log_level = 2
warn_on_root = 1
