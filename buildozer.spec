[app]
# Title of your application
title = SYAJAMUR

# Package name
package.name = syajamur

# Package domain (needed for android/ios packaging)
package.domain = com.syajamur

# Source code where the main.py live
source.dir = .

# Entry point
source.main = main.py

# Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,kv,atlas,json,xml

# Pastikan semua asset icon ikut terbundle
source.include_patterns = ICON_DALAM_APLIKASI.png,NOTA_PATTERN_ICON.png,LAUNCHER_ICON.png

# Application version
version = 1.0.0

# Application icon
icon.filename = %(source.dir)s/LAUNCHER_ICON.png

# Presplash icon
presplash.filename = %(source.dir)s/LAUNCHER_ICON.png

# Application requirements
# FIX 1: jnius -> pyjnius (nama yang benar di python-for-android)
requirements = python3,kivy==2.3.0,pillow,android,pyjnius

# (str) Supported orientation
orientation = portrait

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 0

# (string) Presplash background color
presplash.color = #F5EACF

# Android specific
android.permissions = CAMERA,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,READ_MEDIA_IMAGES

# FIX 2: Inject FileProvider langsung via extra_manifest_application_arguments
# (android.extra_manifest_xml tidak dikenal buildozer — ini cara yang benar)
android.extra_manifest_application_arguments = <provider android:name="androidx.core.content.FileProvider" android:authorities="${applicationId}.fileprovider" android:exported="false" android:grantUriPermissions="true"><meta-data android:name="androidx.core.content.FileProvider.FILE_PROVIDER_PATHS" android:resource="@xml/provider_paths" /></provider>

# FIX 3: Target path di dalam APK adalah xml/ (tanpa prefix res/)
android.add_resources = res/xml/provider_paths.xml:xml/provider_paths.xml

# The Android archs to build for
android.archs = arm64-v8a, armeabi-v7a

# (int) Target Android API
android.api = 33

# (int) Minimum API
android.minapi = 21

# (int) Android SDK version
android.sdk = 33

# (str) Android NDK version
android.ndk = 25b

# FIX 4: AndroidX WAJIB aktif untuk FileProvider androidx
android.enable_androidx = True

# Android adaptive icon
android.adaptive_icon_foreground = %(source.dir)s/LAUNCHER_ICON.png
android.adaptive_icon_background = #F5EACF

[buildozer]
log_level = 2
warn_on_root = 0
