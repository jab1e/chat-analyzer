# 03 — MIGRATION PLAN

## 1. Target Layout in `D:\AI Agent\Antigravity`

```text
Antigravity/
├── .gitignore
├── briefings/                  (existing, untouched, not staged)
├── PROPOSAL_BAYU_COMPILED.md   (existing, untouched, not staged)
├── chat_analyzer/              (migrated approved source files, 18 files)
└── docs/
    ├── phase0/                 (existing 8 files, preserved)
    └── phase1a/                (Phase 1A deliverables + source_manifest.sha256)
```

## 2. Source-to-Destination Mapping

All 18 approved files are copied (never moved) verbatim from `C:\Users\ACER\AppData\Local\hermes\skills\chat-analyzer\<file>` to `D:\AI Agent\Antigravity\chat_analyzer\<file>` without renaming, merging, or modifying imports.

## 3. Exclusions Summary (14 root files + 2 directories)

- **7 private data/report files** (`Chat WhatsApp dengan cntya.txt`, `cntya_*.json`, `LAPORAN_CHAT_CNTYA.*`): excluded to prevent copying personal conversation data.
- **1 backup file** (`chat_analyzer_enhanced.py.backup`): excluded as non-source backup.
- **6 generated test output files** (`test_output*`, `test_report*`): excluded as reproducible generated artifacts.
- **2 subdirectories** (`output/`, `__pycache__/`): excluded as generated/private output and bytecode cache.
