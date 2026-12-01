# Zatton App — Zabbix Monthly Traffic Report Automation

Aplikasi desktop berbasis Python untuk mengotomatisasi pemilihan _site_ secara massal (_batch_), _generate_ laporan bulanan traffic modem, dan mengunduh hasil PDF secara otomatis pada portal **Zabbix BAKTI**.

---

## Fitur Utama

- **Filter Periode Otomatis**: Mendukung pemilihan **Bulan** dan **Tahun Laporan** langsung dari antarmuka aplikasi (otomatis melewati langkah filter jika periode sama dengan bulan berjalan).
- **Pencarian Site Cerdas (60 Detik Timeout)**:
  - Mencari `site_id` dari daftar Excel dengan batas tunggu hingga 60 detik per _site_ untuk mengantisipasi respons server yang lambat.
  - Mendukung kolom opsional `site_name` untuk verifikasi kecocokan nama site pada tabel (`td[3]`), dilengkapi _fallback_ pembersihan karakter spesial yang tidak didukung Zabbix (selain `.` dan `-`) setelah 5 detik.
- **Live Checkpoint Excel**:
  - Memeriksa apakah file Excel sedang terbuka/terkunci sebelum proses dimulai.
  - Memperbarui kolom `capture_status` secara _real-time_ untuk setiap baris (`Selected`, `Site ID tidak ditemukan`, `Timeout Pencarian`, hingga `Done Capture` setelah unduhan PDF dipicu).
- **Countdown & Auto-Download PDF**:
  - Menampilkan _countdown_ estimasi waktu tunggu _batch_ (`10 detik × jumlah site terpilih`) selama menunggu status laporan berubah menjadi **Selesai** (hijau).
  - Menyimpan file PDF langsung ke folder pilihan tanpa dialog _Save As_.
- **Standalone Single-File Build**: Dilengkapi `build_exe.py` menggunakan **PyArmor** dan **PyInstaller** (`--onefile`) dengan konfigurasi `.env` dan ikon aplikasi yang sudah tertanam di dalam `.exe`.

---

## Struktur Proyek

```text
zatton_app/
├── core/
│   ├── __init__.py
│   ├── automation_core.py    # Mesin Selenium (login, filter, search, generate & download)
│   └── utils.py              # Validasi lisensi via API & sinkronisasi waktu NTP
├── ui/
│   └── zatracap.py           # Antarmuka grafis berbasis CustomTkinter
├── .env                      # Konfigurasi API_URL & APP_TOKEN (tidak di-commit ke Git)
├── .gitignore                # Daftar file/folder yang diabaikan Git
├── build_exe.py              # Script build otomatis (PyArmor + PyInstaller --onefile)
├── main.py                   # Entry point aplikasi
├── mhg-zabbix-capture.ico    # Ikon aplikasi
├── README.md                 # Dokumentasi proyek
└── traffic_capt.xlsx         # Contoh file Excel daftar site
```

---

## Instalasi & Menjalankan (Mode Development)

1. **Install seluruh dependensi:**

   ```bash
   pip install customtkinter selenium webdriver-manager pandas openpyxl requests ntplib python-dotenv pyarmor pyinstaller
   ```

2. **Siapkan file `.env` di root folder proyek:**

   ```env
   API_URL=YOUR_APP_URL
   APP_TOKEN=YOUR_APP_TOKEN
   ```

3. **Jalankan aplikasi:**
   ```bash
   python main.py
   ```

---

## Format File Excel Input

Siapkan file `.xlsx` atau `.xls` dengan struktur kolom berikut:

| Kolom            | Sifat      | Keterangan                                                                                        |
| :--------------- | :--------- | :------------------------------------------------------------------------------------------------ |
| `site_id`        | **Wajib**  | ID unik site yang akan dicari di Zabbix.                                                          |
| `site_name`      | _Opsional_ | Nama site untuk validasi tambahan pada kolom tabel Zabbix.                                        |
| `capture_status` | _Otomatis_ | Dibuat & diperbarui otomatis oleh aplikasi (`Done Capture` akan dilewati pada proses berikutnya). |

> **Catatan:** Pastikan file Excel dalam keadaan **tertutup** sebelum menekan tombol **Start Automation**.

---

## Build ke Single-File `.exe`

Pastikan file `.env` dan `mhg-zabbix-capture.ico` sudah tersedia di root folder proyek, lalu jalankan:

```bash
python build_exe.py
```

Hasil kompilasi _standalone_ siap pakai akan tersedia di **`dist/ZattonApp.exe`** (seluruh pustaka, _runtime_ PyArmor, `.env`, dan ikon sudah tergabung di dalamnya).
