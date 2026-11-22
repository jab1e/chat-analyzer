# Chat Analyzer Skill

## Tujuan

Analisis pola komunikasi chat export (WhatsApp, Signal, Telegram) untuk refleksi pribadi mengenai pola hubungan, komunikasi, dan perilaku emosional. Tools ini **bukan** diagnosis psikologis.

## Kapan Digunakan

Gunakan skill ini ketika Anda ingin:
- Menganalisis pola komunikasi dalam chat hubungan
- Menilai keseimbangan inisiasi percakapan
- Mengeksplorasi pola response time
- Mengidentifikasi pola double-text / kirim ulang
- Memahami pola pencarian validasi emosional
- Refleksi pribadi tentang dinamika hubungan

## Input yang Didukung

1. **File chat export** - Format teks (.txt)
   - WhatsApp: `[tanggal, waktu] nama: pesan`
   - WhatsApp alternatif: `tanggal, waktu - nama: pesan`
   - Generic: `ISO-timestamp nama: pesan`

2. **Argumen CLI**:
   - `--anonymize`: Ganti nama dengan inisial (A, B, C) untuk melindungi privasi
   - `--no-cleanup`: Simpan file anonim untuk debugging
   - `--restore`: Kembalikan nama asli di laporan
   - `--md`: Export ke format Markdown (default: DOCX)
   - `--json`: Output JSON sebagai format laporan (alternatif DOCX/Markdown)
   - `--lang {id,en}`: Bahasa laporan
   - `--deep-research`: Gunakan 68 sumber akademik untuk analisis mendalam

## Cara Menjalankan

```bash
# Analisis dasar (output DOCX default)
python chat_analyzer_enhanced.py chat.txt

# Dengan anonimisasi privasi
python chat_analyzer_privacy.py chat.txt --anonymize --docx -o laporan/

# Multi-file
python chat_analyzer_enhanced.py chat1.txt chat2.txt -o output/

# Output Markdown
python chat_analyzer_enhanced.py chat.txt --md

# Output JSON
python chat_analyzer_enhanced.py chat.txt --json

# Bahasa Inggris
python chat_analyzer_enhanced.py chat.txt --lang en
```

## Batasan Analisis

⚠️ **Penting - Batasan yang Perlu Diketahui**:

1. **Bukan Diagnosis**: Hasil analisis **hanya** untuk refleksi pribadi, bukan diagnosis psikologis atau penilaian akademik.

2. **Skor Confidence adalah Heuristik**: Skor confidence pada klasifikasi status hubungan merupakan perkiraan berbasis pola komunikasi, **bukan ukuran statistik yang divalidasi**. Gunakan sebagai bahan refleksi, bukan sebagai konfirmasi pasti.

3. **Anonimisasi hanya mengganti nama pengirim**: Teks pesan tetap dapat memuat informasi pribadi lain (tema, emosi, rencana). Tanggung jawab atas privasi tetapada pengguna.

4. **Butuh setidaknya 2 peserta** untuk klasifikasi status hubungan yang optimal.

5. **python-docx untuk DOCX default**: Diperlukan untuk output format Word (default). Jika tidak tersedia, tetap berjalan dengan Markdown via --md.

## Praktik Privasi

### Perlindungan Data

1. **Nama pengirim diganti dengan inisial** (A, B, C...)
2. **File anonim menggunakan nama unik** untuk mencegah overwrite file yang ada
3. **Hanya file yang dibuat oleh proses ini** yang akan dihapus di cleanup
4. **Tidak ada output nama asli ke terminal** (kecuali dengan flag --restore)

### Data yang Tidak Diproses

- Chat export yang sudah ada di folder tidak akan diubah, dipindahkan, atau dibaca
- File pribadi tidak dimasukkan ke dalam dokumentasi atau pengujian
- Hasil analisis tidak disimpan secara permanen tanpa izin

## Struktur Output

1. **DOCX Report** (`*.docx`, default):
   - Format Word yang dapat diedit
   - Butuh python-docx terinstal (default)
   - Ringkasan statistik komunikasi
   - Temuan per dimensi (inisiasi, response time, dll)
   - Rekomendasi berbasis pola
   - Referensi penelitian

2. **Markdown Report** (`*.md`, via --md):
   - Format teks markdown
   - Ringkasan statistik komunikasi
   - Temuan per dimensi (inisiasi, response time, dll)
   - Rekomendasi berbasis pola
   - Referensi penelitian

3. **JSON Data** (`*.json`, via --json):
   - Format terstruktur untuk analisis lanjutan
   - Tidak termasuk nama pengirim yang sudah dinormalisasi

## Penggunaan dengan Deep-Research Mode

```bash
python chat_analyzer_enhanced.py chat.txt --deep-research -o laporan/
```

Mode ini menggunakan 68 sumber akademik peer-reviewed untuk memberikan konteks penelitian pada setiap temuan.

## Referensi Penelitian yang Digunakan

- Christensen & Malae (2026) - Situationship & Relationship Ambiguity
- Navarro et al. (2021) - Ghosting & Breadcrumbing Behaviors
- Freedman et al. (2020) - Attachment Correlates of Ghosting
- Zhang & Zheng (2021) - Attachment Style & Communication Patterns
- Coyne et al. (2017) - Text Messaging Expectations & Attachment
- Riggs (2010) - Childhood Emotional Abuse & Attachment
- Linder et al. (2002) - Relational Aggression in Romantic Relationships

## Catatan Akhir

Gunakan hasil analisis ini untuk refleksi pribadi dan pertunjukan diri dalam komunikasi Anda. Jika Anda membutuhkan bantuan profesional, konsultasikan dengan psikolog atau terapis.