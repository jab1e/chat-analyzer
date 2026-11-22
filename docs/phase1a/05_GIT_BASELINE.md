# 05 — GIT BASELINE

## 1. Git Initialization Status (**Confirmed**)

- **Repository Root:** `D:\AI Agent\Antigravity`
- **Initialized Command:** `git -C "D:\AI Agent\Antigravity" init -b main`
- **Branch:** `main`
- **Nested `.git` Check:** No nested `.git` directories exist under `chat_analyzer/` or `docs/`.

## 2. Baseline Commit (**Confirmed**)

- **Commit Hash:** `6dc2fc5df91b24ae3d9ff888aec355450b6ea241` (`6dc2fc5`)
- **Commit Message:** `chore: establish Chat Analyzer v3 baseline`
- **Files Committed:** 32 files (8,454 insertions):
  - `.gitignore` (1)
  - `chat_analyzer/*` (18 migrated source/test/doc/fixture files)
  - `docs/phase0/*` (8 Phase 0 documents)
  - `docs/phase1a/*` (5 Phase 1A documents + `source_manifest.sha256`)

## 3. Excluded Unrelated Files (**Confirmed**)

Pre-existing user files in `D:\AI Agent\Antigravity` were intentionally **not** staged or committed:
- `PROPOSAL_BAYU_COMPILED.md` (remains untracked and untouched)
- `briefings/` (remains untracked and untouched)

## 4. `.gitignore` Policy

Ignores Python bytecode/venvs, pytest/coverage caches, IDE/OS artifacts, `.env*`/keys, logs/temp files, and `private_data/`, `chat_exports/`, `personal_chats/`. Does not hide any application source, tests, or documentation.
