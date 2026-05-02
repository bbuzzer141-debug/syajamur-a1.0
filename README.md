# SYAJAMUR - Sistem Penjualan Jamur 🍄

Aplikasi manajemen penjualan jamur tiram untuk petani lokal.
Dari Sariak Laweh Untuk Indonesia.

---

## 📋 Fitur

- **Splash Screen** – Logo SYAJAMUR dengan tombol MASUK
- **Kode Acak** – Sistem verifikasi 3 digit
- **Home Screen** – Input nama penjual + menu MULAI
- **Form Penjualan** – Input Transaksi ID, Harga/kg, Jumlah/kg, Catatan, Foto Bukti
- **Dashboard** – Statistik Total Pendapatan, Kg Terjual, Transaksi, Rata-rata Harga
- **History Penjualan** – Daftar semua transaksi + export nota
- **Kurva Penjualan** – Grafik per transaksi dengan pembeda warna per hari

---

## 📁 Struktur File (PENTING - Jangan Ubah)

```
syajamur/
├── main.py                      ← Kode utama aplikasi
├── buildozer.spec               ← Konfigurasi build Android
├── ICON_DALAM_APLIKASI.png      ← Icon di dalam app
├── LAUNCHER_ICON.png            ← Icon launcher (huruf kecil semua)
├── NOTA_PATTERN_ICON.png        ← Pattern untuk nota
├── res/
│   ├── AndroidManifest.xml      ← Manifest merge untuk FileProvider
│   └── xml/
│       └── provider_paths.xml   ← Path config FileProvider kamera
└── .github/
    └── workflows/
        └── build-apk.yml        ← GitHub Actions auto-build
```

---

## 🔧 Perbaikan Bug (v1.0.1)

1. **FIX: `jnius` → `pyjnius`** di requirements buildozer.spec
2. **FIX: `android.manifest` → `android.extra_manifest_xml`** (key yang benar)
3. **FIX: path provider_paths** → `res/xml/provider_paths.xml:res/xml/provider_paths.xml`
4. **FIX: `warn_on_root = 0`** agar tidak error di GitHub Actions

---

## 🖥️ Menjalankan di PC (testing)

```bash
pip install kivy[full]
python main.py
```

---

## 📱 Build APK via GitHub Actions

1. Upload semua file ke repository GitHub
2. Pastikan struktur folder **persis** seperti di atas
3. Push ke branch `main` atau `master`
4. Buka tab **Actions** di GitHub → tunggu build selesai (~30-45 menit)
5. Download APK dari **Artifacts**

---

## 📱 Build APK via Google Colab

Lihat file `README_COLAB.md` untuk panduan lengkap.

---

## 🎨 Desain

- Warna: Krem (#F5EACF), Hijau tua (#446322), Merah bata (#BD3223)
- Orientasi: Portrait
- Min Android: API 21 (Android 5.0)

---

## 📞 Dukungan

Dibuat dengan ❤️ untuk petani jamur Sariak Laweh, Sumatera Barat.
