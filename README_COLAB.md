# SYAJAMUR — Panduan Build APK di Google Colab

## ⚠️ Pastikan Struktur Folder Benar Sebelum Build

```
syajamur/
├── main.py
├── buildozer.spec
├── ICON_DALAM_APLIKASI.png
├── LAUNCHER_ICON.png            ← huruf kecil semua
├── NOTA_PATTERN_ICON.png
└── res/
    ├── AndroidManifest.xml
    └── xml/
        └── provider_paths.xml
```

---

## Langkah Build di Google Colab

### Sel 1 — Fix autotools (jalankan PERTAMA)
```python
%%bash
set -e
apt-get install -y -qq libtool libtool-bin automake autoconf m4 gettext
echo "libtool: $(libtool --version | head -1)"
echo "autoconf: $(autoconf --version | head -1)"
```

### Sel 2 — Install dependensi build
```python
%%bash
pip install buildozer==1.5.0 cython==0.29.33
apt-get install -y git zip unzip openjdk-17-jdk python3-pip \
    pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev cmake \
    libffi-dev libssl-dev ccache lld
```

### Sel 3 — Upload dan ekstrak project
```python
from google.colab import files
import zipfile, os

uploaded = files.upload()  # upload SYAJAMUR.zip

zip_name = list(uploaded.keys())[0]
with zipfile.ZipFile(zip_name, 'r') as z:
    z.extractall('/content/')

os.chdir('/content/syajamur')
print("Direktori:", os.getcwd())
print("Isi folder:", os.listdir('.'))
print("res/:", os.listdir('res'))
print("res/xml/:", os.listdir('res/xml'))
```

### Sel 4 — Setup Android SDK env
```python
%%bash
source ~/.bashrc
export ANDROID_SDK_ROOT=/root/.buildozer/android/platform/android-sdk
export ANDROID_HOME=$ANDROID_SDK_ROOT
export PATH=$PATH:$ANDROID_SDK_ROOT/cmdline-tools/latest/bin:$ANDROID_SDK_ROOT/platform-tools:$ANDROID_SDK_ROOT/tools/bin:$ANDROID_SDK_ROOT/build-tools/33.0.2

cd /content/syajamur
buildozer android debug 2>&1 | tail -100
```

### Sel 5 — Download APK
```python
from google.colab import files
import glob

apks = glob.glob('/content/syajamur/bin/*.apk')
if apks:
    print(f"APK ditemukan: {apks[0]}")
    files.download(apks[0])
else:
    print("APK tidak ditemukan, cek log build di atas")
    # Cek juga:
    import os
    if os.path.exists('/content/syajamur/bin'):
        print("Isi bin/:", os.listdir('/content/syajamur/bin'))
    else:
        print("Folder bin/ tidak ada — build gagal")
```

---

## Cara Baca Crash Log (setelah APK diinstall)

Jika APK force close, sambungkan HP ke PC lalu:
```bash
# Tarik crash log
adb pull /sdcard/syajamur_crash.txt

# Atau lihat logcat langsung
adb logcat | grep -E "python|SYAJAMUR|AndroidRuntime|Force"
```

---

## Catatan Penting

- Build pertama: **30-45 menit** (download NDK/SDK)
- Jika Colab timeout saat build: jalankan ulang Sel 4 saja
- APK debug bisa langsung diinstall (aktifkan "Sumber Tidak Dikenal")
- Nama icon harus **huruf kecil** semua: `LAUNCHER_ICON.png` bukan `LAUNCHER_ICON.PNG`
