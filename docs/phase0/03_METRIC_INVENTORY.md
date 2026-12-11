# 03 — METRIC INVENTORY

Complete inventory of every metric implemented in `chat_analyzer_enhanced.py` (and `chat_analyzer.py`), documenting current implementation, mathematical definition, denominators, edge cases, and validation status.

---

## 1. Initiation Count & Percentage (`analyze_balance`)

- **Current Implementation:** `ChatAnalyzer._compute_sender_stats` (`chat_analyzer_enhanced.py:758-768`) + `analyze_balance` (`772-800`).
  - `messages[0].sender` gets `+1` initiation.
  - For every `i >= 1`, if `messages[i].sender != messages[i-1].sender`, `messages[i].sender` gets `+1` initiation.
  - `percentage = initiations / sum(all initiations) * 100`.
- **Expected Mathematical Definition:** Count of conversation episodes/sessions started by sender `s` after an inactivity gap (e.g. `>= 4h` or `>= 6h`), divided by total episodes.
- **Denominator:** Total sender-turn switches + 1 (NOT conversation episodes).
- **Edge Cases & Bugs:**
  - Every back-and-forth turn (`A -> B -> A -> B` within 10 seconds) increments both A and B's initiation count! As a result, in a normal alternating dyad, `initiations` is ~50%/50% regardless of who actually starts conversations after silence.
  - `total_init == 0` guarded (`else 0`).
- **Validation Status:** **BROKEN (Conceptual / Definition Mismatch)**.

---

## 2. Response Time (`analyze_response_time`)

- **Current Implementation:** `ChatAnalyzer._compute_sender_stats` (`758-765`) + `analyze_response_time` (`802-843`).
  - For `i >= 1`, if `prev.sender != curr.sender`, `delta = (curr.timestamp - prev.timestamp).total_seconds() / 60`.
  - If `delta <= 1440` (24 hours), appended to `stats[curr.sender]['response_times']`.
  - `avg = sum(times) / len(times)`
  - `median = sorted(times)[len(times)//2]`
  - `std = sqrt(sum((t - avg)^2) / (n - 1))`, `ci = 1.96 * std / sqrt(n)`.
- **Expected Mathematical Definition:**
  - Median of even-length list `n`: `(sorted[n//2 - 1] + sorted[n//2]) / 2`.
  - Response time should pair turn-end to next-sender turn-start (or exclude multi-day gaps consistently) and check `delta >= 0`.
  - 95% CI on heavily right-skewed response times using symmetric `1.96 * std / sqrt(n)` is statistically misleading (bootstrap or log-normal CI preferred).
- **Denominator:** `n = len(times)` (number of cross-sender switches `<= 1440` min).
- **Edge Cases & Bugs:**
  - Even-length `n` median is off (picks upper-middle element instead of averaging two middle elements).
  - Unanswered messages (no reply within 24h) are silently excluded, creating survivorship bias.
  - Negative `delta` (if timestamps were unsorted—mitigated by `.sort()`, though `delta < 0` is not explicitly guarded).
- **Validation Status:** **PARTIAL / BIASED**.

---

## 3. Message Count & Length (`analyze_message_length`)

- **Current Implementation:** `analyze_message_length` (`845-878`).
  - `avg_words = total_words / count` where `word_count = len(content.split())`.
  - `avg_chars = total_chars / count`.
  - `ratio = findings[a]['avg_words'] / findings[b]['avg_words']` (if `b > 0` else `0`).
- **Expected Mathematical Definition:** Mean/median words and chars per message; safe ratio comparison.
- **Denominator:** `s['count']` (messages per sender).
- **Edge Cases & Bugs:**
  - **CONFIRMED BUG (`ZeroDivisionError`):** Line 865 (`elif ratio < 0.33: ... {1/ratio:.1f}x`) — if `findings[a]['avg_words'] == 0` (e.g., emoji-only or empty-after-strip) or `findings[b]['avg_words'] == 0` (`ratio = 0`), `ratio < 0.33` is `True` and `1/ratio` raises `ZeroDivisionError`!
  - Same bug exists in `chat_analyzer.py:314` and `ReportGenerator` line 1534 (guarded only if `ratio > 0`, wait: line 752 in `chat_analyzer.py` also does `1/ratio` without checking `ratio > 0`!).
- **Validation Status:** **PARTIAL (Crash bug on zero-word sender)**.

---

## 4. Question Frequency & Answer Rate (`analyze_questions`)

- **Current Implementation:** `ChatParser._is_question` (`416-426`) + `analyze_questions` (`880-927`).
  - `questions_per_message = q_count / s['count']`.
  - For each `msg` with `is_question == True`, scans `j in range(i+1, min(i+10, len(messages)))`. On the **first** `messages[j].sender != msg.sender`, if `delta <= 24h`, increments `answered[msg.sender]` and `break`s.
  - `answer_rate = ans / asked * 100`.
- **Expected Mathematical Definition:** Detect questions accurately (including mid-message `?`), and evaluate whether the other participant actually addressed the question rather than merely sending any message within 24h.
- **Denominator:** `s['count']` (questions/msg); `questions_asked` (answer rate).
- **Edge Cases & Bugs:**
  - `_is_question` only matches `\?$` at end of entire message, missing `"Kamu dimana? Aku tunggu"` or `"Apa kabar? \n Udah makan?"`.
  - Any reply from the other sender within 24h (even `"ok"` or a new topic) marks the question as "answered".
  - `min(i+10, len(messages))`: if sender sends >9 consecutive messages after a question, the reply is never reached.
- **Validation Status:** **PARTIAL (Naive heuristic)**.

---

## 5. Lexical Repetition (`analyze_repetition`)

- **Current Implementation:** `analyze_repetition` (`929-969`).
  - Joins all lowercase messages of a sender with `" "` and runs `all_text.count(kw)` for 9 hardcoded categories (`maaf`, `ya_udah`, `kamu_sibuk`, `validasi_cinta`, `nanya_kabar`, `nanya_makan`, `pergi`, `tidak_tahu`, `biasa_aja`).
- **Expected Mathematical Definition:** Token/phrase frequency normalized per 1,000 words or per message, using word boundaries (`\b`).
- **Denominator:** None (raw counts only; not normalized by message count or chat duration).
- **Edge Cases & Bugs:**
  - Substring matching (`str.count`): e.g. `'idk'` matches `'tidak'`, `'sakit'`? (no, `'bye'` matches `'goodbye'`).
  - Double-counting overlapping keywords in the same category (e.g. `'ya udah'` and `'yaudah'` are disjoint, but `'apa kabar'` and `'kabar?'` can overlap if phrased `'apa kabar?'`).
- **Validation Status:** **PARTIAL**.

---

## 6. Validation Seeking (`analyze_validation_seeking`)

- **Current Implementation:** `analyze_validation_seeking` (`971-1016`).
  - Counts messages matching any of 6 regexes.
  - Computes `confidence_interval = round(1.96 * (count / max(len(sender_msgs), 1)) ** 0.5, 3)`.
- **Expected Mathematical Definition:**
  - Binomial proportion SE is `sqrt(p * (1 - p) / n)`, NOT `sqrt(p)`!
- **Denominator:** `len(sender_msgs)`.
- **Edge Cases & Bugs:**
  - **CONFIRMED BUG (Wrong CI formula):** Line 997 computes `1.96 * sqrt(count / n)` = `1.96 * sqrt(p)`, omitting `(1 - p)` and `/ n`! For `p = 0.1`, this outputs `0.62` regardless of whether `N = 10` or `N = 10,000`!
  - **CONFIRMED BUG (Report omission):** Result `name` is `"Kecenderungan Pencarian Validasi Emosional"` (now `"Hitungan Frasa Pola Konfirmasi"`), which does not match `ReportGenerator`'s legacy `"Mencari Validasi Emosional"` check.
- **Validation Status:** **BROKEN**.

---

## 7. Double / Triple Text (`analyze_after_read`)

- **Current Implementation:** `analyze_after_read` (`1018-1078`).
  - Collects consecutive runs of `msg.sender == sender` of length `>= 2`.
  - If all consecutive intra-run gaps `< 30` minutes, increments `double_text_count`.
- **Expected Mathematical Definition:** Consecutive bursts without reply; note that exported `.txt` logs contain **no read receipts**, so naming this `"analyze_after_read"` / `"Kirim Ulang Tanpa Balasan"` is slightly misleading (rapid multi-message bursts are normal in chat).
- **Denominator:** Raw count (not normalized by total turns).
- **Edge Cases & Bugs:**
  - In `RelationshipClassifier._compute_metrics` (`521-535`), the trailing sequence after the loop ends is **NOT** checked (unlike `ChatAnalyzer.analyze_after_read` lines 1044–1055).
- **Validation Status:** **PARTIAL**.

---

## 8. Emotion Timeline (`analyze_emotion_timeline`)

- **Current Implementation:** `analyze_emotion_timeline` (`1080-1156`).
  - Counts substring occurrences of 25 positive words/emojis and 27 negative words/emojis per `YYYY-MM`.
  - Monthly `pos_ratio = monthly['pos'] / total_messages` (can exceed 1.0!).
  - Per-sender `pos_ratio = sd['pos'] / (sd['pos'] + sd['neg'])` (sums to 1.0!).
  - `trend` compares **only** `timeline[-1]` vs `timeline[0]` (`neg_change > 0.1` or `pos_change > 0.1`).
- **Expected Mathematical Definition:** Consistent ratio definition (either per-message or sentiment polarity share), trend via linear regression / Mann-Kendall across all months, and word-boundary matching.
- **Denominator:** Inconsistent! Monthly overall divides by `total_messages`; per-sender divides by `pos + neg`.
- **Edge Cases & Bugs:**
  - **CONFIRMED BUG (Denominator mismatch):** Overall `pos_ratio` and sender `pos_ratio` measure completely different quantities.
  - **CONFIRMED BUG (Naive trend):** Comparing only first and last month ignores everything in between and is distorted by partial first/last months.
  - Substring `.count()` matches `'good'` inside `'goodbye'`, `'love'` inside `'lovely'`, `'sakit'` inside `'penyakit'`, etc.
- **Validation Status:** **BROKEN**.

---

## 9. Relationship Stage Classification (`RelationshipClassifier` / `analyze_relationship_stage`)

- **Current Implementation:** `chat_analyzer_enhanced.py:429-727, 1158-1199`.
  - Additive rule-based scores across `situationship`, `dating_casual`, `dating_exclusive`, `committed`, `on_off` (`long_distance` is a comment placeholder).
  - `confidence = best_score / sum(all_scores)`.
  - `ci_95 = 1.96 * sqrt(conf * (1 - conf) / n_messages)`.
- **Expected Mathematical Definition:** Heuristic score is not a binomial proportion over `n_messages`; treating `best_score / sum(scores)` as `p` in a binomial CI over message count is statistically invalid.
- **Edge Cases & Bugs:**
  - `name` mismatch (`"Pola Komunikasi Relasional (Deskriptif, Heuristik)"` vs legacy `"Klasifikasi Status Hubungan"`) breaks `ReportGenerator`, `--no-stage`, `DeepResearcher`, and `test_chat_analyzer.py`.
  - `RelationshipClassifier._compute_metrics` hardcodes 3 validation patterns instead of 6 used in `ChatAnalyzer.analyze_validation_seeking`.
- **Validation Status:** **BROKEN**.
