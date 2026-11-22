# 02 — SOURCE INVENTORY

Complete inventory of `C:\Users\ACER\AppData\Local\hermes\skills\chat-analyzer` prior to migration.

---

## 1. Root Files (32 Total)

| Relative Path | Ext | Size (bytes) | Category | Migration Status | Rationale |
|---|---:|---:|---|---|---|
| `chat_analyzer.py` | `.py` | 40,634 | Application source (v1) | **Approved** | Core legacy source |
| `chat_analyzer_enhanced.py` | `.py` | 106,513 | Application source (v2) | **Approved** | Primary application source |
| `chat_analyzer_privacy.py` | `.py` | 11,776 | Application source (privacy CLI) | **Approved** | Privacy wrapper source |
| `research_stack.py` | `.py` | 116,993 | Supporting module | **Approved** | 68 curated academic references |
| `test_chat_analyzer.py` | `.py` | 8,971 | Tests | **Approved** | Existing unit test suite |
| `fix_crlf.py` | `.py` | 598 | Utility script | **Approved** | Preserved per no-deletion rule |
| `fix_output.py` | `.py` | 4,138 | Utility script | **Approved** | Preserved per no-deletion rule |
| `fix_strings2.py` | `.py` | 423 | Utility script | **Approved** | Preserved per no-deletion rule |
| `markdown_to_docx.py` | `.py` | 3,003 | Utility script | **Approved** | Preserved per no-deletion rule |
| `markdown_to_docx_v2.py` | `.py` | 3,041 | Utility script | **Approved** | Preserved per no-deletion rule |
| `README.md` | `.md` | 3,752 | Documentation | **Approved** | Project README |
| `SKILL.md` | `.md` | 4,724 | Documentation | **Approved** | Skill definition |
| `TOOL_DOCUMENTATION.txt` | `.txt` | 14,770 | Documentation | **Approved** | Historical/aspirational docs |
| `TOOL_DOCUMENTATION_paper.tex` | `.tex` | 16,645 | Documentation | **Approved** | LaTeX documentation |
| `research_references.json` | `.json` | 4,086 | Reference data | **Approved** | Static reference metadata |
| `research_stack.json` | `.json` | 108,155 | Reference data | **Approved** | Static research stack JSON |
| `sample_chat.txt` | `.txt` | 1,782 | Test fixture | **Approved** | Verified synthetic sample (`Aku`/`Dia`) |
| `test_input.txt` | `.txt` | 1,716 | Test fixture | **Approved** | Verified synthetic sample (`Ani`/`Budi`) |
| `chat_analyzer_enhanced.py.backup` | `.backup` | 83,970 | Backup | **Excluded** | Non-source backup artifact |
| `Chat WhatsApp dengan cntya.txt` | `.txt` | 4,898,060 | Private chat export | **Excluded** | Personal conversation data |
| `cntya_analysis_complete.json` | `.json` | 37,998 | Private generated output | **Excluded** | Derived from private chat |
| `cntya_analysis_final.json` | `.json` | 1,511 | Private generated output | **Excluded** | Derived from private chat |
| `cntya_analysis_result.json` | `.json` | 37,074 | Private generated output | **Excluded** | Derived from private chat |
| `cntya_analysis_result_enhanced.json` | `.json` | 678 | Private generated output | **Excluded** | Derived from private chat |
| `LAPORAN_CHAT_CNTYA.html` | `.html` | 13,949 | Private generated output | **Excluded** | Derived from private chat |
| `LAPORAN_CHAT_CNTYA.md` | `.md` | 7,244 | Private generated output | **Excluded** | Derived from private chat |
| `test_output.json` | `.json` | 21,018 | Generated test artifact | **Excluded** | Ephemeral test output |
| `test_output_cli.json` | `.json` | 22,255 | Generated test artifact | **Excluded** | Ephemeral test output |
| `test_output_cli.md` | `.md` | 30,104 | Generated test artifact | **Excluded** | Ephemeral test output |
| `test_output_final.json` | `.json` | 22,056 | Generated test artifact | **Excluded** | Ephemeral test output |
| `test_report.md` | `.md` | 17,789 | Generated test artifact | **Excluded** | Ephemeral test output |
| `test_report_restored.md` | `.md` | 17,763 | Generated test artifact | **Excluded** | Ephemeral test output |

## 2. Subdirectories (2 Total — Excluded)

| Directory | Item Count | Category | Migration Status | Rationale |
|---|---:|---|---|---|
| `output/` | 12 | Generated reports (includes `cntya_*`) | **Excluded** | Contains private & ephemeral generated outputs |
| `__pycache__/` | 7 | Python bytecode cache | **Excluded** | Compiled cache artifacts |
