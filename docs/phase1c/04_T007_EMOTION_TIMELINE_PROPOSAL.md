# T-007 Technical Design Proposal (Revision R2) — Emotion Timeline (`BUG-005`)

**Status:** T-007 DESIGN PROPOSAL — READY FOR FINAL REVIEW AND USER APPROVAL (IMPLEMENTATION NOT AUTHORIZED)  
**Baseline HEAD:** `dc80dba2749dda1d1c18261bc1c5970110dbe3b9` (`feat(analysis): integrate episode-based initiation metrics`, 125 passed)  
**Priority Reference:** `docs/phase1c/01_BACKLOG_REASSESSMENT.md` (Rank 4, P1), `docs/phase0/06_PHASE_0_BACKLOG.md:74-82`  
**Related Defect:** `BUG-005` (`docs/phase0/04_BUG_REGISTER.md:42-47`, `docs/phase0/03_METRIC_INVENTORY.md:115-128`)

### Revision R2 Summary (Final Documentation Corrections Applied)
1. **Correction 1 (MAJOR):** Replaced unsupported post-implementation verification wording in Section 13 with accurate pre-implementation baseline status at `dc80dba` (`125 tests passed before T-007 implementation`) requiring full regression testing after implementation.
2. **Correction 2 (MINOR):** Specified explicit `Ringkasan Utama` handling (`Section 7`) for both `trend_direction == "negative"` and `trend_direction == "positive"`, including both legacy `'negatif'` and `'positif'` string fallbacks when `trend_direction is None`, while emitting no trend summary claim for insufficient data or `"no_clear_linear_trend"`.
3. **Correction 3 (MINOR):** Updated Section 17 Item 1 metric-definition status to `"Independent reviewer recommendation: ACCEPTED. Pending explicit product-owner approval."` while preserving the distinction between per-message presence rates and polarity share.
4. **Correction 4 (MINOR):** Clarified that `"family-bounded"` in `M6` means restricting elongation eligibility exclusively to the two closed Indonesian laughter lexical families (`haha` and `wkwk`), rather than imposing a maximum repetition length cap on the unbounded `+` regex quantifiers (`ha(?:ha)+h?`, `wk(?:wk)+w?k?`).

### Revision R1 Summary (Independent Review Corrections Applied)
- **B1 — OLS Classification Consistency:** Removed secondary per-polarity trend overrides; trend direction now derives solely from `net_fitted_change` against `±0.10`, using neutral net-lexical-balance labels and report interpretations that never claim negative message frequency rose when only net balance fell.
- **B2 — Calendar-Based OLS Time Axis:** Replaced sequential qualifying indices ($0 \dots k-1$) with actual calendar-month ordinals $x_i = (\text{year}_i - \text{first\_year}) \times 12 + (\text{month}_i - \text{first\_month})$, measuring `*_slope_per_month` per calendar month and `*_fitted_change` over `qualifying_span_months = x[-1] - x[0]`.
- **M1 — Unicode Whitespace Handling:** Separated invisible formatting mark removal (`U+200B..U+200F, U+FEFF`, preserving emoji variation selector `U+FE0F`) from Unicode whitespace normalization (`U+202F`, `U+00A0`, etc. $\rightarrow$ ASCII `" "`).
- **M2 — Timezone Policy:** Specified wall-clock month bucketing (`msg.timestamp.strftime('%Y-%m')`) for backward compatibility without silent UTC conversion, documented month-boundary caveats, and retained mixed-awareness detection via `_is_actually_aware()`.
- **M3 — Emoji Negation Policy:** Explicitly scoped local same-clause negation suppression to lexical word/phrase tokens only, never inferring negation onto emojis.
- **M4 — Minimum Sample Semantics:** Consolidated on `MIN_MONTHLY_MESSAGES = 5` as a provisional operational minimum to filter sparse partial boundary months, explicitly not a statistical reliability/validity threshold.
- **M5 — Linear Trend Interpretation:** Replaced `"Relatif stabil"` with `"Tidak ada tren linear yang jelas"`, documenting that OLS detects first-order linear drift only and does not detect U-shaped or other nonlinear trajectories.
- **M6 — Lexical Elongation:** Restricted elongation eligibility exclusively to the closed lexical family pair of Indonesian laughter patterns (`haha` and `wkwk` via word-boundary-anchored regexes with unbounded `+` syllable repetition), keeping all other 38 lexicon tokens exact and word-bounded.
- **M7 — Report Integration Verification:** Verified exact `r_key = self._resolve_key(r)` dispatch lines (`markdown.py:99, 161, 422`) and inspected `markdown.py:595` (confirmed to target `Emotion timeline` specifically, scoped for replacement).
- **M8 — Rollback Safety:** Replaced destructive `git checkout --` with a non-destructive, diff-inspected, patch-backed rollback procedure.

---

## 1. Executive Summary

`ChatAnalyzer.analyze_emotion_timeline()` (`chat_analyzer/analysis/analyzer.py:467-543`) is verified **`BROKEN`** by `BUG-005` and currently has **zero dedicated unit tests**. Four compounding defects distort its monthly outputs and downstream report text:

1. **Incompatible Denominators:** Monthly overall ratios (`pos_ratio = data['pos'] / total_messages`) count raw dictionary-match occurrences divided by total messages (which can exceed `1.0`, rendering as `>100%`), whereas per-sender ratios (`pos_ratio = sd['pos'] / (sd['pos'] + sd['neg'])`) measure polarity share summing to `1.0` and silently drop senders who wrote messages without lexicon hits (`analyzer.py:492-502`).
2. **Naive Endpoint Trend:** Trend classification compares only `timeline[0]` and `timeline[-1]` (`analyzer.py:512-525`), ignoring intermediate months, allowing 1-message boundary months to dictate the multi-month trend, and letting `neg_change > 0.1` override a larger `pos_change`.
3. **Substring `.count(w)` False Positives & Negation Blindness:** `content_lower.count(w)` (`analyzer.py:477-478`) triggers false hits inside unrelated words (`"goodbye"` matches `"good"`, `"lovely"` matches `"love"`, `"penyakit"` matches `"sakit"`) and counts negated lexical phrases (`"tidak senang"`, `"not happy"`) at face value.
4. **Misleading Psychological Framing & Insufficient-Data Fallback Bug:** When `< 2` months exist, `analyze_emotion_timeline()` emits `trend = "Data tidak cukup untuk tren bulanan"`, yet `ReportGenerator` (`chat_analyzer/reporting/markdown.py:394-399`) falls into its `else` branch and prints `"- Tren emosi stabil/positif → dinamika hubungan relatif sehat."`

This revised design resolves `BUG-005` within a **minimal 3-file scope** (`chat_analyzer/analysis/analyzer.py`, `chat_analyzer/reporting/markdown.py`, and a new `tests/test_emotion_timeline.py`), introducing:
- Strict `MessageType.TEXT` filtering with wall-clock month bucketing and mixed-timezone detection.
- Category-separated Unicode normalization (stripping zero-width formatting marks while normalizing `U+202F` and other Unicode spaces to ASCII `" "`, and preserving `U+FE0F`), Unicode word-boundary lexical matching with family-bounded Indonesian laughter elongation (`haha`/`wkwk` families only, unbounded `+` syllable repetition), separate emoji matching, and a lexical-only same-clause negation guard.
- Unified **per-message lexical presence rates** (`[0.0, 1.0]`) at both overall monthly and per-sender levels.
- Provisional operational minimum sample gating (`MIN_MONTHLY_MESSAGES = 5`) and **calendar-month OLS linear regression on `net_ratio`** across all qualifying months.
- Neutral, non-clinical framing (`Observed text signals ≠ verified emotional state`) and an explicit insufficient-data / nonlinear caveat guard in `ReportGenerator`.

---

## 2. Backlog Requirements & Acceptance Baseline

| Source | Lines | Requirement / Defect Summary |
|---|---|---|
| `docs/phase0/06_PHASE_0_BACKLOG.md` | `74-82` | **T-007 (P1, Complexity M, Dep: T-005):** Fix incompatible overall vs per-sender denominators, substring `.count()` false positives, and first-vs-last month trend. Use word-boundary regexes, consistent per-message sentiment rates, minimum monthly sample thresholds, and linear trend / Mann-Kendall across all qualifying months. |
| `docs/phase0/06_PHASE_0_BACKLOG.md` | `80-81` | **Backlog Acceptance Criteria:** (1) Overall and per-sender ratios share identical definitions; (2) `"goodbye"` does not match `"good"`; (3) Trend reflects full series; (4) Test multi-month fixture with partial boundary months and substring traps (`goodbye`, `lovely`, `tidak`). |
| `docs/phase0/04_BUG_REGISTER.md` | `42-47` | **BUG-005 (P1):** Standardize denominator, apply word-boundary matching, compute trend across all months. |
| `docs/phase0/03_METRIC_INVENTORY.md` | `115-128` | **Section 8 (`BROKEN`):** Documents `pos_ratio = monthly['pos'] / total_messages` (>1.0 possible) vs `sd['pos'] / (sd['pos'] + sd['neg'])` (=1.0 sum), first/last month trend distortion, and substring `.count()` traps (`goodbye`, `lovely`, `penyakit`). |
| `docs/phase0/08_ARCHITECTURE_BASELINE.md` | `78-80, 103` | Local NLP Analysis Layer requires word-boundary lexicons and negation-aware sentiment with zero external ML/AI dependencies. |
| `docs/phase1c/01_BACKLOG_REASSESSMENT.md` | `50, 66, 81, 92, 105` | Confirms T-007 is Rank 4 (P1), independent of T-006, cleaner after T-005 (already committed at `f100627`), and notes `analyze_emotion_timeline` lacks dedicated unit tests. |
| `docs/phase1b/05_T001_POST_IMPLEMENTATION_AUDIT.md` | `76-77, 103` | Flags missing unit tests for `ReportGenerator` key dispatch on `EMOTION_TIMELINE` and CLI `--no-timeline` filtering. |

---

## 3. Current Implementation Analysis (Source-Grounded at `dc80dba`)

### 3.1 `ChatAnalyzer.analyze_emotion_timeline()` (`chat_analyzer/analysis/analyzer.py:467-543`)
1. **Static Lexicons (`lines 468-469`):**
   - `positive_words` (25 entries): 20 Indonesian/English tokens (`senang`, `bahagia`, `syukur`, `cinta`, `sayang`, `love`, `happy`, `great`, `good`, `mantap`, `keren`, `bagus`, `hebat`, `terima kasih`, `makasih`, `thanks`, `senyum`, `tawa`, `haha`, `wkwk`) + 5 emojis (`😊`, `😍`, `❤️`, `🥰`, `😘`).
   - `negative_words` (27 entries): 20 Indonesian/English tokens (`sedih`, `kecewa`, `marah`, `sakit`, `pusing`, `stress`, `capek`, `lelah`, `bosan`, `jenuh`, `benci`, `munyak`, `tolol`, `bodoh`, `goblok`, `anjing`, `bangsat`, `fuck`, `shit`, `damn`) + 7 emojis (`😭`, `😢`, `😡`, `😤`, `💔`, `😞`, `😔`).
   - Language assumptions: Informal Indonesian mixed with common English tokens; ignores elongated laughter variants (`hahaha`, `wkwkwk`), regional/slang terms outside the fixed list, and sarcasm.
2. **Accumulation Loop (`lines 471-485`):**
   - Iterates `for msg in self.messages:` **without** checking `msg.message_type == MessageType.TEXT`. If a caller constructs `ChatAnalyzer(parser.all_messages, ...)` directly, `MEDIA`/`DELETED`/`SYSTEM` placeholders dilute denominators and undergo substring scanning.
   - Groups by `msg.timestamp.strftime('%Y-%m')` (recorded timestamp's wall-clock month) without inspecting mixed-timezone awareness (`_is_actually_aware` in `segmentation.py:143-145`).
   - Uses `content_lower.count(w)`: matches substrings (`goodbye` $\rightarrow$ `good`, `lovely` $\rightarrow$ `love`, `penyakit` $\rightarrow$ `sakit`, `tidak`/`merawat` $\rightarrow$ `tawa`), has no negation check (`tidak senang`), does not normalize Unicode whitespace (`U+202F`), and fails to match `'❤'` (`\u2764`) vs `'❤️'` (`\u2764\ufe0f`).
3. **Incompatible Monthly vs. Per-Sender Ratios (`lines 486-510`):**
   - Overall monthly (`lines 492-493`): `pos_ratio = data['pos'] / total`, `neg_ratio = data['neg'] / total`. Because one message containing 4 matches adds `+4` to `data['pos']` and only `+1` to `total`, `pos_ratio` can be `4.0` (`400%` in `markdown.py:333`).
   - Per-sender (`lines 495-502`): `s_total = sd['pos'] + sd['neg']`; omits any sender with `s_total == 0`; computes `round(sd['pos'] / s_total, 2)`. Thus overall monthly and per-sender objects under identical keys (`pos_ratio`, `neg_ratio`) use incompatible denominators.
4. **First-vs-Last Month Trend (`lines 512-525`):**
   - Compares only `timeline[0]` and `timeline[-1]` using fixed `0.1` cutoff, ignoring intermediate trajectory, calendar spacing, and sample size per month.
   - Precedence flaw: checks `if neg_change > 0.1:` before `elif pos_change > 0.1:`, allowing negative change to override a larger positive change.
5. **Insight & Recommendation (`lines 529-543`):**
   - Empty `self.messages` yields `"Tren emosi: Data tidak cukup untuk tren bulanan. "` (trailing space after `.`).
   - `recommendation` (`line 542`) asserts causality: `"Jika tren negatif naik tajam di bulan tertentu, itu biasanya titik balik hubungan..."`.

### 3.2 Downstream Consumers (Line-Verified on `dc80dba`)
1. **`ReportGenerator` (`chat_analyzer/reporting/markdown.py`):**
   - **Key Resolution Variable (`r_key = self._resolve_key(r)`):** Explicitly verified at **line 99** (*Ringkasan Utama* loop), **line 161** (*Hasil Analisis Per Bagian* loop), and **line 422** (*Temuan Terukur* loop).
   - **Lines 31, 39-43:** Dispatches by `AnalysisKey.EMOTION_TIMELINE` (with `"Timeline Emosi"` legacy name fallback).
   - **Lines 147-150 (*Ringkasan Utama*):** Inside `for r in self.results:` (`line 98`, `r_key = self._resolve_key(r)` at `line 99`), `elif r_key == AnalysisKey.EMOTION_TIMELINE:` reads `trend = r.findings.get('trend', '')` and emits a summary line only if `'negatif' in trend.lower()`.
   - **Lines 329-336 (*Metrik Utama*):** Inside `for i, r in enumerate(self.results, 1):` (`line 160`, `r_key = self._resolve_key(r)` at `line 161`), renders a Markdown table from `r.findings['timeline'][:12]`, formatting `pos_ratio:.0%` and `neg_ratio:.0%`. Emits an empty header if `timeline == []`.
   - **Lines 394-399 (*Kemungkinan Interpretasi*):** Using the same `r_key` from `line 161`:
     ```python
     elif r_key == AnalysisKey.EMOTION_TIMELINE:
         trend = r.findings.get('trend', '')
         if 'negatif' in trend.lower():
             lines.append("- Tren emosi menurun → biasanya titik balik hubungan. Identifikasi bulan transisi untuk memahami pemicu.")
         else:
             lines.append("- Tren emosi stabil/positif → dinamika hubungan relatif sehat.")
     ```
     **Verified bug:** `"Data tidak cukup untuk tren bulanan"` and nonlinear U-shaped trajectories fall into `else:` and falsely print `"- Tren emosi stabil/positif → dinamika hubungan relatif sehat."`
   - **Lines 484-486 (*Temuan Terukur*):** Inside `for r in self.results:` (`line 421`, `r_key = self._resolve_key(r)` at `line 422`), renders `| Emosi | Tren | {trend} |`.
   - **Lines 520 & 595 (*Metode Analisis* & *Caveat Interpretasi Spesifik*):**
     - `line 520` describes the feature neutrally as `analisis emosi bulanan (kamus kata positif/negatif + emoji)`.
     - `line 595` (verified surrounding lines `592-597` under `### 3. Caveat Interpretasi Spesifik`) reads verbatim:
       `"- **Emotion timeline = analisis sentimen kata/emoji, BUKAN pengukuran affek nyata**. Akurasi ~60-70% untuk bahasa Indonesia."`
       This unsupported `"Akurasi ~60-70%"` claim applies specifically to `Emotion timeline` and therefore must be replaced within T-007 scope.
2. **Duplicated Lexicon Logic (`chat_analyzer/analysis/classifier.py:209-221, 272-273, 284-338` and `chat_analyzer/cli/basic_cli.py:530-610`):**
   - `RelationshipClassifier._compute_metrics()` duplicates `pos_words`/`neg_words` with polarity share `pos / (pos + neg)` (`default 0.5`), feeding calibrated thresholds in `_score_stages()`. Changing `classifier.py`'s denominator to per-message rates without recalibrating `_score_stages()` would break relationship-stage scoring. Both `classifier.py` and retired `basic_cli.py` (excluded per Stage 2 precedent `03_T006_STAGE2_INTEGRATION_PROPOSAL.md:34`) remain out of scope for T-007.
3. **CLI & Research Layer (`chat_analyzer/cli/main.py:41, 94-95`; `privacy_cli.py:35, 105-106`; `research/evidence.py:19, 178`):**
   - `--no-timeline` filters `r.key != AnalysisKey.EMOTION_TIMELINE` after `run_all()`.
   - `--json` (`main.py:179-193`) calls `asdict(r)` requiring strictly JSON-serializable primitives in `findings`.

---

## 4. Functional Requirements

- **FR-1 (`MessageType.TEXT` Filtering & Wall-Clock Timezone Policy):**
  - Filter `self.messages` to `getattr(msg, "message_type", MessageType.TEXT) == MessageType.TEXT`. Non-text records (`MEDIA`, `DELETED`, `SYSTEM`) must neither increment `total_messages` nor trigger lexical matching.
  - **Wall-Clock Month-Bucketing Policy (M2):** Group messages using each supplied `msg.timestamp`'s recorded wall-clock month (`msg.timestamp.strftime('%Y-%m')`) for full backward compatibility. Do **not** silently convert timezone-aware timestamps to UTC or another timezone, and never execute naive-vs-aware `datetime` ordering or subtraction that could raise `TypeError`. Detect mixed naive/aware timestamps using `_is_actually_aware(msg.timestamp)` (`chat_analyzer/analysis/segmentation.py:143-145`) and expose `'mixed_timezone_timestamps': bool` in `findings` (plus a wall-clock limitation note in `insight` when `True`).

- **FR-2 (Unicode Normalization, Word Boundaries, Family-Bounded Laughter Elongation & Emoji Matching):**
  - **Two-Category Unicode Pre-Normalization (M1):** Before scanning `msg.content`, normalize in two separate steps:
    1. Strip zero-width invisible formatting marks (`_ZERO_WIDTH_FORMAT_RE = r"[\u200b\u200c\u200d\u200e\u200f\ufeff]"`) to `""`. **Preserve** emoji variation selectors such as `U+FE0F` (`\ufe0f`). **Do NOT** strip Unicode whitespace separators (`\u202f`, `\u00a0`, etc.) into `""`.
    2. Normalize Unicode whitespace separators (`_UNICODE_SPACE_RE = r"[\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]"`) to ordinary ASCII space `" "` so `"tidak\u202fsenang"` becomes `"tidak senang"` and `"good\u202fbye"` becomes `"good bye"` instead of collapsing tokens together.
  - **Word-Boundary Lexical Matching & Family-Bounded Indonesian Laughter Elongation (M6):**
    - Standard lexicon words/phrases (18 positive + 20 negative exact entries, e.g., `good`, `love`, `senang`, `terima kasih`, `sakit`) match case-insensitively using Unicode word boundaries `(?<!\w)<token>(?!\w)` (no generic elongation on any other lexicon word: `"goodd"`, `"senangg"`, `"bahagiaa"` must NOT match).
    - **Clarification on "family-bounded":** Here, "bounded" restricts which **lexical families** may elongate (only the two closed laughter tokens `haha` and `wkwk` below), **not** a finite maximum repetition count on their syllable repetition quantifiers (`+`):
      - `haha`: `(?<!\w)ha(?:ha)+h?(?!\w)` (unbounded syllable repetition via `+`, matching `haha`, `hahah`, `hahaha`, `hahahaha`, etc.; rejects `bahagia`, `usaha`, `ahaha`, `haha123`).
      - `wkwk`: `(?<!\w)wk(?:wk)+w?k?(?!\w)` (unbounded syllable repetition via `+`, matching `wkwk`, `wkwkw`, `wkwkwk`, `wkwkwkwk`, etc.; rejects `awkwk`, `wkwk123`).
  - **Emoji Matching:** Match positive (`😊`, `😍`, `❤️`, `🥰`, `😘`) and negative (`😭`, `😢`, `😡`, `😤`, `💔`, `😞`, `😔`) emojis using a dedicated non-`\b` regex pattern with optional `\ufe0f` (`❤️?`), ensuring both `"❤️"` (`U+2764 U+FE0F`) and `"❤"` (`U+2764`) match cleanly even when adjacent to text (`"makasih😊❤️"`).

- **FR-3 (Local Lexical-Only Negation Guard):**
  - **Scope Rule (M3):** The local negation guard applies **exclusively** to lexical word and phrase tokens (`_POSITIVE_LEXICAL_TOKENS` / `_NEGATIVE_LEXICAL_TOKENS` and the family-bounded laughter patterns) and **does NOT apply to emoji tokens** (`_POSITIVE_EMOJIS` / `_NEGATIVE_EMOJIS`). Do not infer semantic negation of emojis beyond this lexical heuristic.
  - When a lexical word/phrase match occurs within 1–2 whitespace-separated tokens after an Indonesian/English negator (`tidak`, `tak`, `ga`, `gak`, `nggak`, `enggak`, `tdk`, `bukan`, `jangan`, `kurang`, `belum`, `not`, `no`, `never`, `don't`, `dont`, `didn't`, `didnt`, `isn't`, `isnt`, `wasn't`, `wasnt`, `won't`, `wont`) inside the same clause (not crossing `[.!?,;:\n]`), **suppress (neutralize)** that lexical match without flipping it to the opposite polarity. Emojis in the same message (e.g., `"tidak 😊"` or `"tidak senang 😊"`) remain counted.

- **FR-4 (Unified Per-Message Rate Denominator):**
  - For every monthly overall bucket and every per-sender monthly bucket:
    - `total_messages`: count of `TEXT` messages in that bucket.
    - `pos_messages`: count of `TEXT` messages with $\ge 1$ unnegated positive lexicon/emoji signal.
    - `neg_messages`: count of `TEXT` messages with $\ge 1$ unnegated negative lexicon/emoji signal.
    - `pos_ratio = round(pos_messages / total_messages, 2)` (strictly bounded in `[0.0, 1.0]`).
    - `neg_ratio = round(neg_messages / total_messages, 2)` (strictly bounded in `[0.0, 1.0]`).
    - `net_ratio = round((pos_messages - neg_messages) / total_messages, 2)` (bounded in `[-1.0, 1.0]`).
  - Per-sender dictionary `senders[sender]` applies the **identical formula** over that sender's monthly `TEXT` messages and retains senders with `pos_messages == 0, neg_messages == 0` when they sent $\ge 1$ `TEXT` message in that month, along with `pos_hits`, `neg_hits`, `pos_messages`, `neg_messages`, `total_messages`, and `net_ratio`.

- **FR-5 (Provisional Operational Minimum Monthly Sample Threshold):**
  - Single consistently named constant: `MIN_MONTHLY_MESSAGES: int = 5` (defined as module constant and aliased on `ChatAnalyzer.MIN_MONTHLY_MESSAGES`).
  - **Semantic Constraint (M4):** `MIN_MONTHLY_MESSAGES = 5` is a **provisional operational minimum** used to prevent 1–4 message partial boundary months from distorting the linear trend fit; it is **not a statistically validated sample-size threshold**, and qualifying months must **never** be described as "statistically reliable" or "statistically valid".
  - All active months remain in `findings['timeline']` sorted chronologically by `'YYYY-MM'`, annotated with `qualifying: bool` (`total_messages >= MIN_MONTHLY_MESSAGES`) and `low_sample: bool` (`total_messages < MIN_MONTHLY_MESSAGES`). Only qualifying months participate in OLS trend estimation.

- **FR-6 (Full-Series Calendar-Month OLS Linear Trend Based Solely on `net_fitted_change`):**
  - Let the chronologically ordered qualifying months be $m_0, m_1, \dots, m_{k-1}$ with integer year/month `(y_i, mo_i)`, exact unrounded rates $p_i = \text{pos\_messages}_i / \text{total\_messages}_i$, $n_i = \text{neg\_messages}_i / \text{total\_messages}_i$, and net lexical balance $\text{net}_i = p_i - n_i$.
  - If $k < 2$:
    - `trend = "Data tidak cukup untuk tren bulanan"`
    - `trend_direction = None`
    - `trend_available = False`
    - `trend_unavailable_reason = "insufficient_qualifying_months"`
    - `qualifying_span_months = 0`
    - `pos_slope_per_month = 0.0`, `neg_slope_per_month = 0.0`, `net_slope_per_month = 0.0`, `pos_fitted_change = 0.0`, `neg_fitted_change = 0.0`, `net_fitted_change = 0.0`.
  - **Calendar-Month Time Axis (B2):** If $k \ge 2$, compute ordinal calendar months relative to the first qualifying month $m_0 = (y_0, mo_0)$:
    $$x_i = (y_i - y_0) \times 12 + (mo_i - mo_0)$$
    Preserving all calendar gaps (e.g., Jan and Apr with Feb/Mar excluded or missing gives $x = [0, 3]$, $\text{qualifying\_span\_months} = 3$).
    Compute OLS slope $\beta_y$ (**change per calendar month**) and fitted change across the observed qualifying span $\Delta_{\text{fit}}(y)$:
    $$\bar{x} = \frac{1}{k}\sum_{i=0}^{k-1} x_i, \qquad \beta_y = \frac{\sum_{i=0}^{k-1}(x_i - \bar{x})(y_i - \bar{y})}{\sum_{i=0}^{k-1}(x_i - \bar{x})^2}, \qquad \Delta_{\text{fit}}(y) = \beta_y \cdot (x_{k-1} - x_0)$$
  - **Single-Metric Classification Basis on `net_fitted_change` (B1 & M5):**
    - Using cutoff `TREND_NET_CHANGE_THRESHOLD = 0.10` solely on $\Delta_{\text{fit}}(\text{net})$ (no secondary `pos_change`/`neg_change` overrides):
      - If $\Delta_{\text{fit}}(\text{net}) \le -0.10$:  
        `trend = "Keseimbangan leksikal bersih bergeser ke arah sinyal negatif seiring waktu"`  
        `trend_direction = "negative"`
      - Else if $\Delta_{\text{fit}}(\text{net}) \ge +0.10$:  
        `trend = "Keseimbangan leksikal bersih bergeser ke arah sinyal positif seiring waktu"`  
        `trend_direction = "positive"`
      - Else ($|\Delta_{\text{fit}}(\text{net})| < 0.10$):  
        `trend = "Tidak ada tren linear yang jelas"`  
        `trend_direction = "no_clear_linear_trend"`
    - When both `pos` and `neg` increase equally ($\text{net}_i = 0$ across months), $\Delta_{\text{fit}}(\text{net}) = 0.0 \rightarrow$ `"Tidak ada tren linear yang jelas"`.

- **FR-7 (Neutral Descriptive Framing & ReportGuard Fix):**
  - Frame all outputs as lexical presence frequencies over a limited dictionary (`Observed text signals ≠ verified emotional state`).
  - Fix `ReportGenerator` (`markdown.py:394-399`, `147-150`, `595`):
    - Use `trend_direction` / `trend_available` (with legacy string fallback) to distinguish `insufficient_data`, `negative`, `positive`, and `no_clear_linear_trend`.
    - When `trend_direction == "negative"`, describe the shift accurately as a decrease in **net lexical balance** (`pos_ratio - neg_ratio`), explicitly noting it can reflect fewer positive messages, more negative messages, or both — **never claiming negative message frequency increased when only net balance decreased** (B1).
    - When `trend_direction == "no_clear_linear_trend"`, explicitly state that OLS measures only linear tendency and cannot detect nonlinear trajectories such as U-shaped or cyclical shifts, and never claim the communication is stable or healthy (M5).
    - Replace `markdown.py:595`'s unsupported `"Akurasi ~60-70% untuk bahasa Indonesia"` claim with an explicit caveat noting no accuracy validation exists on this dictionary (M7).

- **FR-8 (API & Downstream Compatibility):**
  - Preserve `ChatAnalyzer.analyze_emotion_timeline(self) -> AnalysisResult`, `AnalysisKey.EMOTION_TIMELINE`, `name="Timeline Emosi"`, `findings['timeline']`, `findings['trend']`, and strictly JSON-serializable primitive outputs.

---

## 5. Proposed Design

### 5.1 Design Architecture (`Minimal Stdlib Implementation`)
All new logic resides inside `chat_analyzer/analysis/analyzer.py` using focused, single-purpose module-level constants and helpers (zero new external dependencies; `pyproject.toml` unchanged):

1. **Constants:**
   - `MIN_MONTHLY_MESSAGES: int = 5` (exposed as `ChatAnalyzer.MIN_MONTHLY_MESSAGES = MIN_MONTHLY_MESSAGES`)
   - `_TREND_NET_CHANGE_THRESHOLD: float = 0.10`
   - `_ZERO_WIDTH_FORMAT_RE = re.compile(r"[\u200b\u200c\u200d\u200e\u200f\ufeff]")` (strips zero-width marks only; preserves `\ufe0f`)
   - `_UNICODE_SPACE_RE = re.compile(r"[\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]")` (normalizes Unicode whitespace separators including `U+202F` to ASCII `" "`)
   - `_NEGATION_WORDS`: `frozenset` (`tidak`, `tak`, `ga`, `gak`, `nggak`, `enggak`, `tdk`, `bukan`, `jangan`, `kurang`, `belum`, `not`, `no`, `never`, `don't`, `dont`, `didn't`, `didnt`, `isn't`, `isnt`, `wasn't`, `wasnt`, `won't`, `wont`)
   - **Lexical Regex Patterns (Word-Boundary Anchored + Family-Bounded Laughter Elongation Only):**
     - Positive exact tokens (18): `senang`, `bahagia`, `syukur`, `cinta`, `sayang`, `love`, `happy`, `great`, `good`, `mantap`, `keren`, `bagus`, `hebat`, `terima kasih` (compiled as `terima\s+kasih`), `makasih`, `thanks`, `senyum`, `tawa`
     - Positive family-bounded laughter patterns (2; limited to the `haha`/`wkwk` lexical families with unbounded `+` syllable repetition): `ha(?:ha)+h?`, `wk(?:wk)+w?k?`
     - Combined `_POS_LEXICAL_RE = re.compile(rf"(?<!\w)(?:{alt_pos})(?!\w)", re.IGNORECASE)`
     - Negative exact tokens (20): `sedih`, `kecewa`, `marah`, `sakit`, `pusing`, `stress`, `capek`, `lelah`, `bosan`, `jenuh`, `benci`, `munyak`, `tolol`, `bodoh`, `goblok`, `anjing`, `bangsat`, `fuck`, `shit`, `damn`
     - Combined `_NEG_LEXICAL_RE = re.compile(rf"(?<!\w)(?:{alt_neg})(?!\w)", re.IGNORECASE)`
   - **Emoji Regex Patterns (No `\b`, No Negation Suppression, `U+FE0F` Preserved Optional):**
     - `_POS_EMOJI_RE = re.compile(r"(?:❤️?|😊|😍|🥰|😘)")`
     - `_NEG_EMOJI_RE = re.compile(r"(?:😭|😢|😡|😤|💔|😞|😔)")`

2. **Helper 1: `_normalize_text_for_lexicon(text: str) -> str`:**
   - Applies `_ZERO_WIDTH_FORMAT_RE.sub("", text)` followed by `_UNICODE_SPACE_RE.sub(" ", ...)`. Preserves variation selector `U+FE0F`.

3. **Helper 2: `_count_unnegated_lexical_matches(normalized_text: str, pattern: re.Pattern) -> int`:**
   - Iterates `pattern.finditer(normalized_text)`. For each match starting at index `match.start()`:
     - Extracts `clause = re.split(r"[.!?,;:\n]+", normalized_text[:match.start()])[-1]`.
     - Extracts left tokens `tokens = re.findall(r"[\w']+", clause.lower())`.
     - If `any(tok in _NEGATION_WORDS for tok in tokens[-2:])`, suppresses the match; otherwise increments count.

4. **Helper 3: `_extract_lexical_signals(text: str) -> Tuple[int, int]`:**
   - Normalizes `text` via `_normalize_text_for_lexicon(text)`.
   - Counts unnegated positive lexical matches + raw `_POS_EMOJI_RE` matches -> `pos_hits`.
   - Counts unnegated negative lexical matches + raw `_NEG_EMOJI_RE` matches -> `neg_hits`.
   - Emojis are intentionally **not** passed through `_count_unnegated_lexical_matches` (M3 deterministic policy).
   - Returns `(pos_hits, neg_hits)`.

5. **Helper 4: `_parse_month_ordinal(month_key: str) -> int` & `_compute_calendar_ols(ordinals: Sequence[int], values: Sequence[float]) -> Tuple[float, float]`:**
   - Parses `'YYYY-MM'` into `year * 12 + (month - 1)`. Shifting by `ordinals[0]` gives `x_i = (year_i - first_year) * 12 + (month_i - first_month)`.
   - When `len(x) < 2` or `sum((xi - x_mean)**2) == 0`, returns `(0.0, 0.0)`.
   - Otherwise computes exact `slope_per_month` ($\beta$) and `fitted_change = slope_per_month * (x[-1] - x[0])`.

6. **Returned `findings` Structure:**
   ```python
   findings = {
       'timeline': timeline,
       'trend': trend,
       'trend_direction': trend_direction,  # None | 'negative' | 'positive' | 'no_clear_linear_trend'
       'trend_available': trend_available,
       'trend_unavailable_reason': trend_unavailable_reason,  # None | 'insufficient_qualifying_months'
       'min_monthly_messages': MIN_MONTHLY_MESSAGES,
       'total_months': len(timeline),
       'qualifying_months': len(qualifying),
       'low_sample_months': len(timeline) - len(qualifying),
       'qualifying_span_months': qualifying_span_months,
       'metric_definition': 'per_message_presence_rate',
       'pos_slope_per_month': round(pos_slope, 4),
       'neg_slope_per_month': round(neg_slope, 4),
       'net_slope_per_month': round(net_slope, 4),
       'pos_fitted_change': round(pos_change, 4),
       'neg_fitted_change': round(neg_change, 4),
       'net_fitted_change': round(net_change, 4),
       'mixed_timezone_timestamps': mixed_tz,
       'timestamp_bucketing_policy': 'wall_clock_month',
   }
   ```
   Each `timeline` entry:
   ```python
   {
       'month': month,
       'total_messages': total,
       'pos_messages': pos_msgs,
       'neg_messages': neg_msgs,
       'pos_hits': data['pos_hits'],
       'neg_hits': data['neg_hits'],
       'pos_ratio': round(pos_ratio_exact, 2),
       'neg_ratio': round(neg_ratio_exact, 2),
       'net_ratio': round(net_ratio_exact, 2),
       'qualifying': qualifying_flag,   # total >= MIN_MONTHLY_MESSAGES
       'low_sample': not qualifying_flag,
       'senders': sender_detail,        # identical per-message rate definition for each TEXT sender in month
   }
   ```

---

## 6. Data Flow

```text
Caller messages
   │
   ▼ Filter: getattr(m, "message_type", MessageType.TEXT) == MessageType.TEXT
   │         Inspect awareness mix via _is_actually_aware() (no silent TZ conversion)
   ▼ Bucket by wall-clock month: msg.timestamp.strftime('%Y-%m')
   │
   ├──► Per message: _extract_lexical_signals(msg.content) -> (pos_hits, neg_hits)
   │      1. Strip zero-width marks [\u200b..\u200f\ufeff] (keep \ufe0f)
   │      2. Normalize Unicode spaces [\u00a0..\u202f..\u3000] -> " "
   │      3. Word-boundary lexical + family-bounded laughter regexes with 2-token clause negation guard
   │      4. Dedicated emoji regex (no \b, no negation guard, U+FE0F optional)
   │    Accumulate overall monthly & per-sender counts (same presence-rate definition)
   │
   ▼ Sort months ascending ('YYYY-MM') -> compute pos_ratio, neg_ratio, net_ratio in [0,1] / [-1,1]
   │    Tag qualifying = (total_messages >= MIN_MONTHLY_MESSAGES)  [provisional operational minimum]
   │
   ▼ Filter qualifying months -> compute calendar ordinals x_i = (year_i - y0)*12 + (month_i - m0)
   │    len(qualifying) < 2  ──► trend_available=False, trend_direction=None
   │    len(qualifying) >= 2 ──► Calendar OLS across qualifying months; classify ONLY via net_fitted_change (±0.10)
   │
   ▼ AnalysisResult(key=AnalysisKey.EMOTION_TIMELINE, findings=..., insight=..., recommendation=...)
   │
   ├──► CLI --no-timeline filter / --json serialization
   └──► ReportGenerator.generate() (Net-balance summary, low-sample table, guarded nonlinear/insufficient interpretation)
```

---

## 7. Component & Interface Changes

1. **`ChatAnalyzer.analyze_emotion_timeline(self)` (`chat_analyzer/analysis/analyzer.py`):**
   - Preserves signature `(self) -> AnalysisResult` and adds `MIN_MONTHLY_MESSAGES = MIN_MONTHLY_MESSAGES` (`5`) on `ChatAnalyzer`.
   - Emits accurate net-balance insight framing (including wall-clock timezone caveat when `mixed_timezone_timestamps` is `True`, and clean formatting on empty `timeline`).
   - Replaces causal recommendation (`line 542`: `"biasanya titik balik hubungan"`) with neutral reflection guidance explaining that shifts in dictionary-based lexical balance may stem from topic changes, external stress, humor/sarcasm, or sample variations rather than relationship turning points.

2. **`ReportGenerator.generate()` (`chat_analyzer/reporting/markdown.py`):**
   - **Ringkasan Utama (`lines 99, 147-150`):** Inside `for r in self.results:` where `r_key = self._resolve_key(r)`, explicitly handle both `trend_direction == "negative"` and `trend_direction == "positive"`, and fall back to both `'negatif' in trend.lower()` and `'positif' in trend.lower()` for legacy `AnalysisResult` objects lacking `trend_direction`. Do **not** emit any trend summary claim when `trend_available` is `False`, `'tidak cukup' in trend.lower()`, or `trend_direction == "no_clear_linear_trend"`:
     ```python
     elif r_key == AnalysisKey.EMOTION_TIMELINE:
         trend = r.findings.get('trend', '')
         trend_dir = r.findings.get('trend_direction')
         trend_avail = r.findings.get('trend_available', 'tidak cukup' not in trend.lower())
         if trend_avail and 'tidak cukup' not in trend.lower():
             if trend_dir == 'negative':
                 summary_points.append(f"Keseimbangan leksikal bersih (timeline): {trend}")
             elif trend_dir == 'positive':
                 summary_points.append(f"Keseimbangan leksikal bersih (timeline): {trend}")
             elif trend_dir is None and ('negatif' in trend.lower() or 'positif' in trend.lower()):
                 summary_points.append(f"Keseimbangan leksikal bersih (timeline): {trend}")
     ```
   - **Metrik Utama (`lines 161, 329-336`):** When `r.findings.get('timeline')` is empty, emit `"Belum ada pesan teks yang tersedia untuk timeline bulanan."`. Otherwise render the table with low-sample annotation in `Definisi`/`Data (N)` (e.g., `"{t['total_messages']} (<{min_m}; di bawah ambang operasional)"`) without ever labeling qualifying months "statistically reliable".
   - **Kemungkinan Interpretasi (`lines 161, 394-399`):**
     ```python
     elif r_key == AnalysisKey.EMOTION_TIMELINE:
         trend = r.findings.get('trend', '')
         trend_dir = r.findings.get('trend_direction')
         trend_avail = r.findings.get('trend_available', 'tidak cukup' not in trend.lower())
         if not trend_avail or 'tidak cukup' in trend.lower():
             lines.append(
                 "- Data bulanan belum memenuhi jumlah atau ambang sampel operasional minimal untuk menilai tren linear keseimbangan leksikal."
             )
         elif trend_dir == 'negative' or (trend_dir is None and 'negatif' in trend.lower()):
             lines.append(
                 "- Keseimbangan leksikal bersih (proporsi pesan bertanda positif dikurangi proporsi bertanda negatif) bergeser ke arah sinyal negatif sepanjang rentang bulan berkualifikasi. "
                 "Penurunan saldo bersih ini dapat berasal dari berkurangnya sinyal positif, meningkatnya sinyal negatif, atau keduanya, serta sensitif terhadap topik eksternal, sarkasme, dan keterbatasan kamus."
             )
         elif trend_dir == 'positive' or (trend_dir is None and 'positif' in trend.lower()):
             lines.append(
                 "- Keseimbangan leksikal bersih (proporsi pesan bertanda positif dikurangi negatif) bergeser ke arah sinyal positif sepanjang rentang bulan berkualifikasi; tetap interpretasikan bersama konteks percakapan nyata."
             )
         else:
             lines.append(
                 "- Tidak ada tren linear yang jelas pada keseimbangan leksikal bersih (perubahan terpasang di dalam ambang ±10 poin persentase). "
                 "Analisis linear ini tidak mendeteksi pola non-linear (misalnya pola berbentuk U atau fluktuasi siklik) dan bukan bukti komunikasi yang stabil atau sehat."
             )
     ```
   - **Temuan Terukur (`lines 422, 484-486`):** Retains `| Emosi | Tren | {trend} |` via `r_key = self._resolve_key(r)` at `line 422`.
   - **Caveat Interpretasi Spesifik (`line 595`):** Confirmed at lines `592-597` to specifically govern `Emotion timeline`; replace `"Akurasi ~60-70% untuk bahasa Indonesia."` with `"Belum ada studi validasi akurasi pada kamus leksikal ini; skor sangat sensitif terhadap sarkasme, slang, topik percakapan, dan pola non-linear."`.

---

## 8. Proposed File-Level Scope

**Proposed Modification Scope (Strictly 3 Files):**
1. **`chat_analyzer/analysis/analyzer.py`**
2. **`chat_analyzer/reporting/markdown.py`**
3. **`tests/test_emotion_timeline.py`** *(new)*

**Explicitly Excluded Files:** `classifier.py`, `basic_cli.py`, `main.py`, `privacy_cli.py`, `models.py`, `parsers/*`, `segmentation.py`, `research/evidence.py`, `reporting/docx.py` (`T-009`).

---

## 9. Backward Compatibility

- Constructor `ChatAnalyzer(messages, participants, ...)` and `analyze_emotion_timeline() -> AnalysisResult` preserve exact signatures.
- `AnalysisResult.key == AnalysisKey.EMOTION_TIMELINE`, `AnalysisResult.name == "Timeline Emosi"` remain unchanged (preserving `_LEGACY_NAME_TO_KEY` in `markdown.py:31` and `DeepResearcher` in `evidence.py:19, 178, 189`).
- Required keys `findings['timeline']`, `findings['trend']`, per-month `month`, `total_messages`, `pos_ratio`, `neg_ratio`, `senders`, and per-sender `pos_ratio`, `neg_ratio` remain JSON-serializable primitives, with ratios normalized onto `[0.0, 1.0]`.
- `'negatif'` substring remains inside `"Keseimbangan leksikal bersih bergeser ke arah sinyal negatif seiring waktu"` for backward compatibility with legacy `'negatif' in trend.lower()` callers.

---

## 10. Edge Cases & Error Handling

| Edge Case | Handling Strategy |
|---|---|
| Empty input (`messages = []`) | `timeline = []`, `trend_available = False`, `trend_direction = None`, `qualifying_span_months = 0`, zero division avoided, clean insight, guarded report message. |
| All months below `MIN_MONTHLY_MESSAGES` (`< 5`) | All kept in `timeline` with `low_sample=True, qualifying=False`; `qualifying_months < 2` $\rightarrow$ `trend_available = False`. |
| Non-contiguous qualifying months (e.g. Jan & Apr with Feb/Mar omitted or below threshold) | Ordinals use $x = [0, 3]$, `qualifying_span_months = 3`; OLS divides over span $3$ so per-month slope equals `fitted_change / 3`, not `/ 1`. |
| U-shaped / nonlinear trajectory (`[0.50, 0.10, 0.10, 0.50]`) | `net_fitted_change = 0.0` $\rightarrow$ `trend = "Tidak ada tren linear yang jelas"`; `ReportGenerator` explicitly warns linear fit does not capture nonlinear curves and does not claim stable communication. |
| Negative net shift driven by drop in `pos_ratio` alone (while `neg_ratio` stays flat at `0.0`) | `net_fitted_change <= -0.10` $\rightarrow$ `"Keseimbangan leksikal bersih bergeser ke arah sinyal negatif seiring waktu"`; report explains shift may reflect decreased positive messages, not necessarily increased negative frequency. |
| Unicode whitespace & invisible marks (`"tidak\u202fsenang"`, `"good\u202fbye"`, `"\u200esenang\u200f"`, `"❤️"`, `"❤"`) | Zero-width formatting marks stripped (keeping `U+FE0F`); `U+202F` normalized to `" "`; `"tidak\u202fsenang"` becomes `"tidak senang"` (suppressed, `0` hits), `"good\u202fbye"` becomes `"good bye"` (`good` matches), `"goodbye"` rejected (`0` hits), both hearts match (`1` hit each). |
| Emoji negation combinations (`"tidak senang"`, `"tidak 😊"`, `"tidak senang 😊"`, `"makasih😊❤️"`) | `"tidak senang"` $\rightarrow$ `(0, 0)`; `"tidak 😊"` $\rightarrow$ `(1, 0)`; `"tidak senang 😊"` $\rightarrow$ `(1, 0)` (only `"senang"` suppressed, `"😊"` counted); `"makasih😊❤️"` $\rightarrow$ `(3, 0)` with `pos_messages = 1`. |
| Family-bounded laughter vs non-elongated tokens (`"haha"`, `"hahaha"`, `"wkwk"`, `"wkwkwk"` vs `"bahagia"`, `"usaha"`, `"ahaha"`, `"goodd"`, `"senangg"`, `"wkwk123"`) | Only the two word-anchored Indonesian laughter lexical families (`haha`, `wkwk`, using unbounded `+` repetition) match elongation; `"bahagia"`, `"usaha"`, `"ahaha"`, `"goodd"`, `"senangg"`, `"wkwk123"` return `0` hits. |
| Mixed naive + timezone-aware timestamps | Never raises `TypeError`; buckets strictly by supplied timestamp's wall-clock month (`strftime('%Y-%m')`); sets `'mixed_timezone_timestamps': True` in `findings` and notes wall-clock limitation in `insight`. |
| `MEDIA` / `DELETED` / `SYSTEM` records | Excluded prior to bucketing via `MessageType.TEXT` check (legacy 7-arg `Message` defaults to `TEXT`). |

---

## 11. Test Strategy

Create **`tests/test_emotion_timeline.py`** covering:
1. **Core Denominator & Empty/Small-Sample Cases:** empty `[]`, single message/month, unified monthly vs per-sender rates `[0.0, 1.0]` including 0-hit senders, multi-hit messages capped at per-message rate `<= 1.0`, all months `< MIN_MONTHLY_MESSAGES` (`5`).
2. **B1 — Single-Metric Net Classification & Accurate Framing:** verifies trend classification relies solely on `net_fitted_change` (`±0.10`), tests scenario where `pos_ratio` drops (`0.50 -> 0.10`) while `neg_ratio` stays `0.0` (classifies net negative shift AND report does NOT claim negative message frequency increased), and scenario where both `pos` and `neg` increase equally (`+0.30` each $\rightarrow$ `net_fitted_change == 0.0` $\rightarrow$ `"Tidak ada tren linear yang jelas"`).
3. **B2 — Calendar-Month OLS & Non-Contiguous Months:** tests `2026-01` and `2026-04` (both when Feb/Mar have zero messages and when Feb/Mar exist with `< 5` messages), verifying `x = [0, 3]`, `qualifying_span_months == 3`, and `slope_per_month == fitted_change / 3`.
4. **M1 — Unicode Normalization & Heart Variants:** tests `"tidak\u202fsenang"` (`0` hits), `"good\u202fbye"` (`good` matches) vs `"goodbye"` (`0` hits), zero-width marks `"\u200esenang\u200f"` (`1` hit), `"❤️"` and `"❤"` (each `1` hit, `\ufe0f` preserved).
5. **M2 — Timezone Policy:** tests mixed naive (`2026-01-15 10:00`) and aware (`2026-01-31T23:30:00-05:00`, `2026-02-01T01:00:00+07:00`) messages, verifying deterministic wall-clock month buckets (`2026-01`, `2026-02`), zero `TypeError`, and `mixed_timezone_timestamps == True`.
6. **M3 — Emoji Negation Deterministic Policy:** explicitly tests `"tidak senang"` (`pos_hits=0`), `"tidak 😊"` (`pos_hits=1`), `"tidak senang 😊"` (`pos_hits=1`), and adjacent emojis `"makasih😊❤️"` (`pos_hits=3, pos_messages=1`).
7. **M5 — U-Shaped Nonlinear & Threshold Handling:** tests `[0.50, 0.10, 0.10, 0.50]` verifying `trend == "Tidak ada tren linear yang jelas"` and asserting `ReportGenerator` does NOT output `"dinamika hubungan relatif sehat"` or claim communication is stable/healthy.
8. **M6 — Family-Bounded Laughter Elongation & Negative Boundaries:** tests `"haha"`, `"hahaha"`, `"hahahaha"`, `"wkwk"`, `"wkwkwk"` (match) and `"bahagia"`, `"usaha"`, `"ahaha"`, `"goodd"`, `"senangg"`, `"wkwk123"` (no match).
9. **M7 & Integration Tests:** verifies `MessageType.TEXT` filtering (`MEDIA`, `DELETED`, `SYSTEM` excluded), `ReportGenerator` insufficient-data guard, `markdown.py:595` caveat update, JSON `asdict` serializability, and CLI `--no-timeline` filtering on `main.py` and `privacy_cli.py`.

---

## 12. Explicit Acceptance Criteria

| ID | Criterion | Verification Method |
|---|---|---|
| AC-1 | Overall monthly and per-sender ratios share identical per-message rate formulas in `[0.0, 1.0]`, and active zero-hit `TEXT` senders remain visible in `senders`. | Denominator & multi-hit tests pass. |
| AC-2 | Category-separated Unicode normalization preserves `\ufe0f`, normalizes `\u202f` to `" "`, strips zero-width marks, rejects substring traps, allows family-bounded laughter only (unbounded `+` within `haha`/`wkwk` families), and enforces lexical-only negation suppression. | Unicode, substring, laughter boundary, and emoji negation tests pass. |
| AC-3 | Wall-clock month bucketing works deterministically on out-of-order and mixed naive/aware timestamps without raising `TypeError` and flags `mixed_timezone_timestamps`. | Out-of-order & mixed-timezone tests pass. |
| AC-4 | Provisional operational constant `MIN_MONTHLY_MESSAGES = 5` excludes partial boundary months from OLS without calling qualifying months statistically reliable. | Partial-boundary & threshold tests pass. |
| AC-5 | Calendar-month OLS computes slopes per calendar month over `(year - y0)*12 + (month - m0)` preserving gaps, classifies strictly via `net_fitted_change` (`±0.10`), and outputs `"Tidak ada tren linear yang jelas"` on U-shaped/flat series. | Jan+Apr gap test, U-shaped test, and `net_fitted_change` classification tests pass. |
| AC-6 | `ReportGenerator` accurately describes net lexical balance without false negative-frequency or stable/healthy-relationship claims on insufficient or nonlinear trajectories, and replaces the unverified `60-70%` caveat. | Markdown report inspection tests pass. |
| AC-7 | All existing `125` tests + all new `tests/test_emotion_timeline.py` tests pass with `--no-timeline` CLI verification. | Full `pytest -v` passes with `0` regressions. |

---

## 13. Regression Risks

1. **Intentional `BUG-005` Scale Normalization:** Multi-hit messages no longer push `pos_ratio > 1.0`, and `"Relatif stabil"` changes to `"Tidak ada tren linear yang jelas"`. Baseline at `dc80dba`: 125 tests passed before T-007 implementation. Full regression testing is required after implementation.
2. **Word Boundaries vs. Non-Laughter Inflections:** Exact boundaries prevent `"goodbye"` $\rightarrow$ `"good"`, while intentionally excluding unenumerated morphological forms like `"menyenangkan"` or typo elongations like `"goodd"`.
3. **Cross-Section Difference with `RelationshipClassifier`:** `classifier.py:209-221, 272-273` retains `pos / (pos + neg)` polarity share calibrated for `_score_stages()` until a separate classifier task recalibrates those stage heuristics.
4. **DOCX Table Limitation (`BUG-011`):** Markdown table updates in `markdown.py` remain subject to `T-009` DOCX table parsing.

---

## 14. Privacy & Ethical Limitations

- **Local Deterministic Processing:** Pure Python stdlib; zero external AI APIs, network requests, or telemetry.
- **No Message Content Exposure:** Outputs store aggregate monthly/sender metrics only, never leaking chat snippets.
- **Descriptive Signal Boundaries (`Observed text signals ≠ verified emotional state`):** Dictionary counts reflect finite lexical occurrence rates over a small casual ID/EN list; they cannot measure clinical mood, emotional regulation, sarcasm, nonlinear dynamics via OLS alone, or cross-timezone UTC boundaries under wall-clock bucketing.

---

## 15. Implementation Sequence (Upon Approval)

1. Implement lexical normalization, word/laughter/emoji matchers, lexical-only negation guard, `MessageType.TEXT` + wall-clock bucketing, `MIN_MONTHLY_MESSAGES = 5` gating, and calendar-month `net_fitted_change` OLS in `chat_analyzer/analysis/analyzer.py`.
2. Update `chat_analyzer/reporting/markdown.py` (using verified `r_key` dispatch blocks and `line 595` caveat replacement).
3. Implement `tests/test_emotion_timeline.py` covering every requirement and correction (`B1`, `B2`, `M1`–`M8`).
4. Run full `python -m pytest -v` and `git diff --check`, then submit for Stage 6 independent implementation review.

---

## 16. Rollback Plan (Non-Destructive, Diff-Inspected — M8)

If any defect or regression is identified during or after Stage 4 implementation, execute a scoped, non-destructive rollback that never discards uninspected work:

1. **Inspect Working Tree & Exact Diffs First:**
   Run `git status --short` and `git diff -- chat_analyzer/analysis/analyzer.py chat_analyzer/reporting/markdown.py` to verify every modified hunk and confirm no unrelated user modifications are intermingled.
2. **Preserve Safety Backup Outside Repo:**
   Save a complete backup patch of current modifications to the system temporary directory (`git diff --output="$env:TEMP\t007_rollback_backup.patch" -- chat_analyzer/analysis/analyzer.py chat_analyzer/reporting/markdown.py`) before reverting anything.
3. **Scoped Hunk / File Restoration:**
   - If the diff contains **only** T-007 changes, revert exclusively those verified T-007 hunks (or restore each inspected file from the saved baseline commit while keeping the backup patch).
   - If unrelated user modifications are present alongside T-007 hunks, apply reverse patches selectively (`git apply -R` on a filtered T-007-only patch or targeted edits) so unrelated changes stay intact.
   - Remove untracked `tests/test_emotion_timeline.py` only after confirming it was newly created solely for T-007 and contains no unrelated additions.
   - Never run broad uninspected cleanup commands (`git clean`, `git reset --hard`, or blind whole-file checkout without prior diff inspection). All existing commits (`dc80dba`, `3702d6b`, `f100627`) and untracked docs (`PROPOSAL_BAYU_COMPILED.md`, `briefings/`, `docs/`) remain untouched.

---

## 17. Assumptions & Review Resolutions

1. **Per-Message Presence Rate vs. Polarity Share (`AC-1`):**
   - **Status:** `Independent reviewer recommendation: ACCEPTED. Pending explicit product-owner approval.`
   - **Definition Choice:** Proposal adopts unified **per-message lexical presence rates** (`pos_messages / total_messages` and `neg_messages / total_messages` in `[0.0, 1.0]`, measuring the proportion of all `TEXT` messages containing at least one unnegated signal) identically at both monthly overall and per-sender levels, alongside raw `pos_hits`/`neg_hits`.
   - **Distinction vs. Polarity Share:** Unlike polarity share (`pos / (pos + neg)`), which conditions only on signal-bearing hits, hides neutral-message volume, and collapses to `0/0` in quiet months, per-message presence rates retain full message-volume context (`total_messages`) across both overall and per-sender series; `B1` aligns trend classification consistently onto `net_ratio = pos_ratio - neg_ratio`.
2. **Resolved in R1/R2 Reviews (`B1`, `B2`, `M1`–`M8`):**
   - `B1`: Single classification basis on `net_fitted_change` (`±0.10`), neutral net-balance wording, explicit positive & negative `Ringkasan Utama` summary dispatch/fallbacks.
   - `B2`: Calendar-month ordinal OLS time axis preserving gaps.
   - `M1`/`M2`/`M3`: Category-separated Unicode normalization (`U+202F` $\rightarrow$ `" "`), wall-clock month bucketing, lexical-only negation guard (excluding emojis).
   - `M4`/`M5`/`M6`: Provisional operational minimum `MIN_MONTHLY_MESSAGES = 5`, `"Tidak ada tren linear yang jelas"` for $|\Delta_{\text{fit}}(\text{net})| < 0.10$, and family-bounded elongation (`haha` and `wkwk` lexical families only, using unbounded `+` syllable repetition rather than a character-length cap).

---

## 18. Requirement-to-Test Traceability Matrix

| Req / Correction | Specific Source-File Change | Planned Test(s) in `tests/test_emotion_timeline.py` | Objective Expected Result |
|---|---|---|---|
| **BUG-005 / FR-4** Unified per-message rates | `analyzer.py`: identical `pos_messages / total_messages` formula for monthly overall & `senders[s]` (including 0-hit senders) | `test_denominator_consistency_overall_and_senders`, `test_multiple_hits_single_message_bounded_to_one` | `pos_ratio` & `neg_ratio` match identically across monthly & `senders`, bounded in `[0.0, 1.0]`; 0-hit `TEXT` sender retained with `0.0`. |
| **B1** Single `net_fitted_change` basis & framing | `analyzer.py`: classify solely via `net_fitted_change` (`±0.10`); `markdown.py`: explain net balance without claiming `neg` rose | `test_b1_net_balance_single_basis_pos_drop_only`, `test_b1_equal_pos_and_neg_rise_no_clear_trend`, `test_b1_report_never_claims_neg_frequency_rose_when_only_net_fell` | `pos` dropping `0.50 -> 0.10` with `neg = 0.0` produces net-negative shift and report does not claim negative message frequency increased; equal `+0.30` rise yields `"Tidak ada tren linear yang jelas"`. |
| **B2** Calendar-based OLS time axis | `analyzer.py`: `x_i = (year - y0)*12 + (month - m0)`, `fitted_change = slope * (x[-1] - x[0])`, expose `qualifying_span_months` | `test_b2_non_contiguous_jan_april_calendar_ols`, `test_b2_excluded_low_sample_feb_mar_preserves_calendar_gap` | For Jan (`net=0.0`) & Apr (`net=0.30`) with Feb/Mar omitted or `< 5` msgs: `x=[0, 3]`, `qualifying_span_months == 3`, `net_slope_per_month == 0.1`, `net_fitted_change == 0.3`. |
| **M1** Unicode whitespace vs formatting marks | `analyzer.py`: strip `_ZERO_WIDTH_FORMAT_RE` (keep `\ufe0f`), normalize `_UNICODE_SPACE_RE` (`\u202f` $\rightarrow$ `" "`) | `test_m1_unicode_nbsp_tidak_senang_and_good_bye`, `test_m1_zero_width_marks_and_heart_variation_selector` | `"tidak\u202fsenang"` $\rightarrow$ `0` hits; `"good\u202fbye"` $\rightarrow$ `1` pos hit vs `"goodbye"` $\rightarrow$ `0`; `"\u200esenang\u200f"` $\rightarrow$ `1` hit; `"❤️"` & `"❤"` $\rightarrow$ `1` hit each. |
| **M2** Wall-clock timezone policy | `analyzer.py`: group by `msg.timestamp.strftime('%Y-%m')` without UTC conversion; set `mixed_timezone_timestamps` via `_is_actually_aware` | `test_m2_mixed_naive_and_aware_wall_clock_month_buckets` | Mixed naive/aware messages bucket deterministically by wall-clock month with zero `TypeError` and `mixed_timezone_timestamps is True`. |
| **M3** Emoji negation deterministic policy | `analyzer.py`: negation guard applied only to lexical patterns, bypassed for emoji patterns | `test_m3_lexical_only_negation_and_adjacent_emojis` | `"tidak senang"` $\rightarrow$ `0`; `"tidak 😊"` $\rightarrow$ `1` pos hit; `"tidak senang 😊"` $\rightarrow$ `1` pos hit (`"😊"`); `"makasih😊❤️"` $\rightarrow$ `3` pos hits (`pos_messages=1`). |
| **M4** Provisional min sample semantics | `analyzer.py`: single `MIN_MONTHLY_MESSAGES = 5` constant; `markdown.py`: non-statistical low-sample note | `test_m4_partial_boundary_months_and_all_below_threshold`, `test_m4_no_statistical_reliability_claims_in_output` | Boundary months `< 5` excluded from OLS; `qualifying < 2` $\rightarrow$ `trend_available=False`; text never claims `"secara statistik andal"`. |
| **M5** Linear trend & nonlinear limits | `analyzer.py`: `"Tidak ada tren linear yang jelas"` for $|\Delta_{\text{fit}}(\text{net})| < 0.10$; `markdown.py`: nonlinear caveat | `test_m5_u_shaped_series_no_clear_linear_trend_and_report_caveat` | U-shaped `[0.50, 0.10, 0.10, 0.50]` returns `trend == "Tidak ada tren linear yang jelas"`; report states nonlinear limitation and omits `"Tren emosi stabil/positif"` and `"relatif sehat"`. |
| **M6** Family-bounded laughter elongation | `analyzer.py`: `ha(?:ha)+h?` and `wk(?:wk)+w?k?` (unbounded `+`, limited to `haha`/`wkwk` families) anchored with `(?<!\w)...(?!\w)`; exact boundaries elsewhere | `test_m6_family_bounded_laughter_and_negative_boundaries` | `"haha"`, `"hahaha"`, `"wkwk"`, `"wkwkwk"` match; `"bahagia"`, `"usaha"`, `"ahaha"`, `"goodd"`, `"senangg"`, `"wkwk123"` return `0` hits. |
| **M7 / FR-1 / FR-7 / FR-8** Scope, report guards, CLI `--no-timeline` | `analyzer.py`: `MessageType.TEXT` filter; `markdown.py`: `r_key` blocks (`lines 99, 161, 422`), `line 595` caveat | `test_m7_media_deleted_system_excluded`, `test_m7_report_empty_and_caveat_line_595`, `test_cli_no_timeline_and_json` | Non-TEXT records excluded; insufficient data never outputs `"relatif sehat"`; `"Akurasi ~60-70%"` removed; JSON clean; `--no-timeline` filters key. |
