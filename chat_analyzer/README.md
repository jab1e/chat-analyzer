# Chat Communication Pattern Analyzer

Tool analisis pola komunikasi lokal (local-first) dari export WhatsApp (.txt) dan format generik untuk refleksi pribadi, pola konflik, dan keakraban hubungan berbasis sumber ilmiah.

## Untuk Pengguna Umum (Tanpa Coding)

Buka langsung versi web publik di browser (HP atau laptop, tanpa install Python, 100% diproses lokal di browser Anda):
- **GitHub Pages:** `https://jab1e.github.io/chat-analyzer/`
- **Fitur Utama:**
  - **Pilih Variabel Ilmiah (14 variabel)**: termasuk Rasio Hangat vs Tegang, Sinkronisasi Gaya Bahasa (LSM), Responsivitas & *Capitalization*, *Dry Text & Demand-Withdraw*, *Shared Humor & Affection*, dan Permintaan Kepastian.
  - **Filter Akurasi Chat**: Verifikasi 2 peserta utama, saring otomatis blok *copy-paste* yang tanggalnya melompat mundur, serta **Pemilih Rentang Tanggal Chat** (*Semua*, *30 Hari Terakhir*, *3 Bulan Terakhir*, atau tanggal eksak).
  - **Pemetaan 3 Situasi Emosi**: Memisahkan Gesekan Relasional, Curhat Fisik/Kesibukan Luar, dan Ekspresi Dramatis/Bercanda (termasuk penggunaan emoji `😭` dan singkatan gaul Indonesia).
  - **Kutipan Teks & Waktu Lokal**: Tiap variabel momen menampilkan dropdown **Lihat Kapan & Kutipan Pesan** dengan jam lokal (otomatis disensor bila mode samarkan aktif).
  - **Kartu Sosial & Ekspor Lengkap**: Julukan gaya obrolan, pertanyaan pemantik diskusi, grafik SVG interaktif, serta unduh **Kartu Share PNG (`.png`)**, **HTML Interaktif (`.html`)**, dan **Dokumen Word (`.docx`)**.

## Penggunaan Lokal (Python Web UI & CLI)

```bash
# Buka Web UI lokal di browser:
python -m chat_analyzer --web

# Export HTML interaktif atau DOCX langsung dari CLI:
python -m chat_analyzer chat_analyzer/sample_chat.txt --html --vars conflict_repair_ratio,linguistic_style_matching
```

## Struktur Package (Consolidated)

```text
├── pyproject.toml
├── public_web/                   # Versi web publik 100% client-side (GitHub Pages: index.html, analyzer.js, exporters.js)
├── chat_analyzer/
│   ├── __init__.py
│   ├── __main__.py                 # `python -m chat_analyzer`
│   ├── models.py                   # Message, AnalysisKey, AnalysisResult, RelationshipStage
│   ├── parsers/                    # ChatParser (whatsapp, whatsapp_alt, whatsapp_id, generic)
│   ├── privacy.py                  # PrivacyWrapper (anonimisasi A, B, C... semua format)
│   ├── analysis/                   # ChatAnalyzer, RelationshipClassifier (terpisah dari research)
│   ├── research/                   # ResearchStack (68 sumber, 9 domain), ResearchEvidence, DeepResearcher
│   ├── reporting/                  # HtmlReportGenerator, ReportGenerator (Markdown), markdown_to_docx (opsional python-docx)
│   ├── web/                        # Server HTTP lokal (`server.py`) & UI statis (`static/index.html`)
│   ├── cli/                        # main.py, privacy_cli.py, basic_cli.py
│   ├── chat_analyzer_enhanced.py   # Legacy CLI shim (utama)
│   ├── chat_analyzer_privacy.py    # Legacy CLI shim (privasi)
│   └── chat_analyzer.py            # Legacy CLI shim (v1)
├── tests/                          # Modular pytest suite (test_models, test_parser, test_privacy, test_metrics, test_reporting, test_cli)
└── archive/                        # Skrip patch/konverter lama yang sudah diarsipkan
```

## Instalasi

```bash
# Python 3.8+ required (core analisis berjalan tanpa dependency eksternal)
# Opsional untuk output DOCX (default pada CLI utama):
pip install .[docx]
# Atau langsung:
pip install python-docx

# Untuk menjalankan test:
pip install .[dev]
```

## Penggunaan

```bash
# Via module Python (dari root repository):
python -m chat_analyzer chat_analyzer/sample_chat.txt --md

# Legacy CLI entry points (kompatibel dari root repo maupun direktori kerja lain):
python chat_analyzer/chat_analyzer_enhanced.py chat.txt              # DOCX default
python chat_analyzer/chat_analyzer_enhanced.py chat.txt --md         # Markdown
python chat_analyzer/chat_analyzer_enhanced.py chat.txt --json       # JSON
python chat_analyzer/chat_analyzer_enhanced.py chat.txt --deep-research -o laporan/

# Dengan anonimisasi privasi:
python chat_analyzer/chat_analyzer_privacy.py chat.txt --anonymize -o laporan/
python chat_analyzer/chat_analyzer_privacy.py chat.txt --anonymize --docx -o laporan/

# Legacy v1 CLI:
python chat_analyzer/chat_analyzer.py chat.txt -o laporan.md
```

## Menjalankan Test

```bash
python -m pytest -v
```

## Privasi & Batasan

1. **Local-first**: Seluruh proses berjalan lokal; tidak ada data percakapan yang dikirim ke server atau AI eksternal.
2. **Bukan diagnosis psikologis**: Hasil bersifat deskriptif/heuristik untuk refleksi, bukan penilaian klinis.
3. **Research enrichment**: `ChatAnalyzer.run_all()` menghasilkan metrik deterministik/heuristik secara independen; CLI menambahkan bukti penelitian secara eksplisit via `enrich_results_with_research()`.
4. **python-docx opsional**: Jika `python-docx` tidak terpasang, `--md` dan `--json` tetap berjalan normal.
5. **Anonimisasi**: `PrivacyWrapper` mengganti nama pengirim (`A, B, C...`) pada seluruh 4 format yang didukung. Di mode Web (publik & server lokal), kutipan `sample_evidence` juga menyensor nama peserta asli, nomor telepon, dan email serta memakai nama file ekspor anonim saat mode samarkan aktif.
6. **Bahasa laporan**: Flag `--lang en` tersedia di CLI, namun teks laporan saat ini masih berbahasa Indonesia (known limitation).

## Lisensi

MIT - bebas dipakai, dimodifikasi, dibagikan.
