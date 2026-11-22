# Chat Communication Pattern Analyzer

Tool analisis pola komunikasi dari export WhatsApp (dan format lain) untuk refleksi pribadi.

## Tujuan

Mengidentifikasi pola komunikasi yang mungkin tidak sehat, sehingga kamu bisa jadi orang yang lebih baik komunikasi di masa depan.

## Fitur

- Parse WhatsApp export (.txt) otomatis
- 8+ analisis pola komunikasi
- Output laporan DOCX (Word) sebagai format default
- Output Markdown via flag --md
- Output JSON via flag --json
- Reusable untuk banyak file chat
- **Privacy-first**: Anonimisasi otomatis dengan flag --anonymize

## 8 Analisis

1. **Keseimbangan Inisiasi** - Siapa yang memulai obrolan
2. **Kecepatan Respons** - Rata-rata waktu balas
3. **Panjang Pesan** - Over-sharing vs under-sharing
4. **Pola Pertanyaan** - Pertanyaan yang diajukan vs terjawab
5. **Pola Repetisi** - Frasa berulang (maaf, ya udah, validasi, dll)
6. **Mencari Validasi Emosional** - Kebutuhan konfirmasi berulang
7. **Double/Triple Text** - Kirim lanjutan tanpa menunggu balasan
8. **Timeline Emosi** - Perubahan tono positif/negatif per bulan
9. **Klasifikasi Status Hubungan** - DINAMIK: dating, situationship, committed, dll

## Instalasi

```bash
# Python 3.8+ required
# python-docx REQUIRED for default DOCX output:
pip install python-docx
```

## Penggunaan

```bash
# Analisis single file (DOCX default)
python chat_analyzer_enhanced.py chat.txt

# Dengan anonimisasi privasi
python chat_analyzer_privacy.py chat.txt --anonymize --docx -o laporan/

# Multi-file
python chat_analyzer_enhanced.py chat1.txt chat2.txt -o hasil/

# Output Markdown
python chat_analyzer_enhanced.py chat.txt --md

# Output JSON
python chat_analyzer_enhanced.py chat.txt --json

# Bahasa Inggris
python chat_analyzer_enhanced.py chat.txt --lang en

# Deep-Research Mode (gunakan 68 sumber akademik)
python chat_analyzer_enhanced.py chat.txt --deep-research -o laporan/
```

## Cara Export WhatsApp

1. Buka chat di WhatsApp
2. ⋮ More → Export chat
3. Without media
4. Kirim ke diri sendiri / save ke file

## Output

Laporan (default DOCX) dengan:
- Temuan data (angka, persentase)
- Insight (interpretasi netral)
- Rekomendasi aksi konkret
- Ringkasan pola merah (red flags)
- Langkah praktis 1 minggu ke depan
- Referensi penelitian yang digunakan

### File JSON tambahan
- Format terstruktur untuk analisis lanjutan
- Tidak termasuk nama pengirim yang sudah dinormalisasi

## Privacy (Anonimisasi)

Gunakan `--anonymize` untuk melindungi identitas:
- Nama pengirim diganti dengan inisial (A, B, C)
- File output menggunakan nama unik untuk mencegah overwrite
- Hanya file dibuat proses yang dihapus di cleanup

```bash
# Dengan anonimisasi
python chat_analyzer_privacy.py chat.txt --anonymize -o laporan/

# Tanpa anonimisasi (nama tetap muncul di laporan)
python chat_analyzer_enhanced.py chat.txt -o laporan.md
```

## ⚠️ Penting - Batasan

1. **Bukan diagnosis psikologis** - alat refleksi pribadi saja
2. **Skor confidence adalah heuristik** - bukan ukuran statistik yang divalidasi
3. **python-docx untuk DOCX default** - diperlukan untuk output format Word (default). Jika tidak tersedia, tetap berjalan dengan Markdown via --md
4. Butuh setidaknya 2 peserta untuk klasifikasi status hubungan optimal

## Prinsip

- **Bukan diagnosis** - alat refleksi, bukan penghakiman
- **Privasi** - jalan lokal, tidak upload data
- **Actionable** - setiap insight punya rekomendasi konkret
- **Non-blaming** - fokus pada *pola yang bisa diubah*, bukan siapa yang salah

## Contoh Output

Lihat `example_output.md` (akan dibuat setelah pertama kali jalan)

## Lisensi

MIT - bebas dipakai, dimodifikasi, dibagikan.