# Chat Analyzer — Jurnal Refleksi Konflik & Keakraban

Tool analisis pola komunikasi **100% lokal (local-first)** dari file ekspor WhatsApp (`.txt`) untuk refleksi pribadi, pola konflik, dan keakraban hubungan berbasis riset komunikasi.

## Pakai Langsung di Browser (Tanpa Install)
- **Web Publik (GitHub Pages):** https://jab1e.github.io/chat-analyzer/
- Semua proses berjalan sepenuhnya di browser perangkat Anda; file chat tidak pernah dikirim ke server mana pun.

## Fitur Utama
- **14 Variabel Ilmiah**: Rasio Hangat vs Tegang (*Gottman*), Sinkronisasi Gaya Bahasa (*LSM*), Responsivitas & *Capitalization*, *Dry Text & Demand-Withdraw*, *Shared Humor & Affection*, Permintaan Kepastian, hingga *Emotion Timeline*.
- **Verifikasi Peserta & Rentang Tanggal**: Memilih tepat 2 peserta utama, menyaring otomatis blok *copy-paste* yang tanggalnya melompat mundur, serta memilih rentang tanggal chat (*Semua Tanggal*, *30 Hari Terakhir*, *3 Bulan Terakhir*, atau tanggal eksak).
- **Pemetaan 3 Situasi Emosi & Bahasa Gaul Indonesia**: Membedakan Gesekan Relasional, Curhat Fisik/Kesibukan Luar, dan Ekspresi Dramatis/Bercanda (`😭`, `wkkw`, `awokawok`, singkatan chat Indonesia, serta deteksi kalimat tanya tanpa `?`).
- **Kutipan Teks & Waktu Lokal**: Tiap variabel momen dilengkapi dropdown **Lihat Kapan & Kutipan Pesan** (disensor otomatis bila mode samarkan aktif).
- **Ekspor Lengkap**: Preview grafik SVG interaktif, Julukan Gaya Obrolan, Pemantik Diskusi, plus unduh **Kartu Share PNG (`.png`)**, **HTML Interaktif (`.html`)**, dan **Dokumen Word (`.docx`)**.

## Penggunaan Lokal (Python)

```bash
# Jalankan Web UI lokal:
python -m chat_analyzer --web

# Atau lewat CLI:
python -m chat_analyzer chat_analyzer/sample_chat.txt --html --vars conflict_repair_ratio,linguistic_style_matching
```

Lihat dokumentasi teknis paket Python di [chat_analyzer/README.md](chat_analyzer/README.md).

## Menjalankan Test

```bash
python -m pytest -q
```

## Lisensi
MIT
