# T-006 Stage 2 — Integration Audit & Design Proposal (Revision R1.4 — BUG-004)

**Status:** T-006 STAGE 2 DESIGN R1.4 CORRECTIONS COMPLETE — AWAITING FINAL INDEPENDENT APPROVAL (IMPLEMENTATION NOT AUTHORIZED)  
**Baseline HEAD:** `3702d6bfc23b169ec2c5e092f172e89ebea77d8f` (T-005 `f100627` + T-006 Stage 1 `3702d6b`, 89 passed)  
**Scope:** Integration of `chat_analyzer/analysis/segmentation.py` into `ChatAnalyzer`, `RelationshipClassifier`, production CLI paths (`main.py`, `privacy_cli.py`), and `ReportGenerator` (`markdown.py`) to resolve `BUG-004`.

### Revision Summary (R1.3 → R1.4)
1. **End-to-End Cardinality Safety Scope (R1.4):** Extended non-dyad safety beyond `initiation_ratio` across all constructor, `_compute_metrics()`, `classify()`, `_score_stages()`, and `run_all()` paths for 0, 1, and $\ge 3$ unique participants (preventing `IndexError` or silently slicing the first two participants of a group, while returning structured non-dyad `evidence` with `stage="undefined"` and leaving unrelated metrics unrefactored).
2. **Expanded Test #35 Scenarios A–E (R1.4):** Structured Test #35 into five explicit scenarios (A: 0 participants, B: 1 participant with messages, C: 3 participants with messages, D: duplicate participant names normalized via `sorted(set(participants))`, E: asymmetric dyad `Alice = 2, Bob = 1` -> `2.00`), keeping the matrix total at **35** conceptual test cases.
3. **R1–R1.3 Baselines Preserved:** `ChatAnalyzer(participants: set)` and `RelationshipClassifier(participants: List[str])` contracts, CLI wiring (`main.py`, `privacy_cli.py`), dynamic neutral report labels without `(A/B)` on non-dyad (`markdown.py`), dedicated `tests/test_stage2_integration.py`, strict `messages`/`all_messages` projection validation, and explicit tuple length validation before `zip()`.

---

## 1. Executive Summary

T-006 Stage 1 (`3702d6b`) delivered the standalone, deeply immutable conversation segmentation engine (`chat_analyzer/analysis/segmentation.py`) with 31 passing tests (89 total). However, `ChatAnalyzer` and `RelationshipClassifier` still compute initiation metrics from flat cross-sender message switches (`BUG-004`), counting every reply in an alternating conversation as an initiation and treating the left-censored first message as a confirmed initiation.

This finalized R1 design specifies **T-006 Stage 2**: computing one shared `SegmentationResult` in `ChatAnalyzer` and injecting it into `RelationshipClassifier`, wiring `parser.all_messages` through both production CLI entrypoints, and updating `ReportGenerator` labels to neutral, threshold-parameterized episode-opening terminology — while preserving API and structural compatibility with all existing 2-argument callers and all 89 tests, and explicitly documenting the intentional semantic change in initiation counts (`BUG-004` fix).

---

## 2. Current-State Architecture & Call Flow (Source-Grounded)

Direct inspection at HEAD `3702d6bfc23b169ec2c5e092f172e89ebea77d8f` confirms:

| Component | File & Line References | Actual Behavior Observed |
| :--- | :--- | :--- |
| **`ChatAnalyzer.__init__`** | `chat_analyzer/analysis/analyzer.py:14-18` | Accepts `(messages: List[Message], participants: set)`, stores `self.participants = list(participants)`, computes `self.sender_stats = self._compute_sender_stats()`, and instantiates `self.relationship_classifier = RelationshipClassifier(messages, self.participants)`. |
| **`ChatAnalyzer._compute_sender_stats`** | `chat_analyzer/analysis/analyzer.py:20-51` | Loops `i in range(1, len(self.messages))`; whenever `prev.sender != curr.sender`, increments `stats[curr.sender]['initiations'] += 1` (line 46). Also credits `self.messages[0].sender` (lines 48–49). |
| **`ChatAnalyzer.analyze_balance`** | `chat_analyzer/analysis/analyzer.py:53-81` | Sums `s['initiations']`, computes `percentage`, returns `AnalysisResult(key=AnalysisKey.INITIATION_BALANCE, findings={sender: {'initiations': ..., 'percentage': ...}})`. |
| **`RelationshipClassifier._compute_metrics`** | `chat_analyzer/analysis/classifier.py:48-162` | Independently duplicates `init_a`/`init_b` (lines 59–63, 76–88). Computes `initiation_ratio` (line 150); not used in `_score_stages()` (`164-231`), exposed in `evidence`. |
| **`ReportGenerator`** | `chat_analyzer/reporting/markdown.py:97-102, 165, 169-177, 274-282, 337-342` | All 4 `INITIATION_BALANCE` blocks assume `list(r.findings.keys())` contains **only** sender names (`len == 2`) with `'initiations'` and `'percentage'`. Line 165 formats `evidence['initiation_ratio']` with `:.2f`. |
| **Production CLI paths** | `chat_analyzer/cli/main.py:79, 86`; `chat_analyzer/cli/privacy_cli.py:88, 97` | Both currently pass only `messages` (`TEXT` only) to `ChatAnalyzer(messages, chat_parser.participants)`. |
| **Legacy v1 CLI (`basic_cli.py`)** | `chat_analyzer/cli/basic_cli.py:172-230, 850` | Self-contained legacy v1 monolith; **explicitly excluded** from Stage 2. |
| **Direct test callers** | `tests/test_metrics.py`, `test_models.py`, `test_parser.py`, `test_reporting.py` | Construct `ChatAnalyzer(msgs, participants)` directly with 2 positional arguments, including `ChatAnalyzer([], set())`. |

---

## 3. Source-Grounded BUG-004 Root Cause

1. **Turn-Switch Conflation:** `analyzer.py:42-49` and `classifier.py:59-88` increment initiation counts on every cross-sender switch regardless of elapsed time.
2. **Left-Censored First Message Credited:** Both classes unconditionally credit `messages[0].sender` (+1) despite unknown pre-export history.
3. **Duplicate Computation:** Both classes scan the message list independently without sharing segmentation state.

---

## 4. Metric Definitions & Formulas (Neutral Terminology — R1)

### 4.1 Per-Sender Metrics (`analyze_balance().findings[sender]`)
Top-level keys of `analyze_balance().findings` remain **strictly sender names** (preserving `ReportGenerator` compatibility). Each sender dictionary contains:

| Field | Formula / Source from `SegmentationResult` | Notes |
| :--- | :--- | :--- |
| `gap_observed_episode_opening_count` | `dict(seg.gap_observed_episode_openings_by_sender).get(sender, 0)` | Count of Episodes opened by `sender` after an observable inactivity gap $\Delta t \ge \tau$ (excludes left-censored first Episode). |
| `initiations` | Alias equal to `gap_observed_episode_opening_count` | Preserves backward compatibility with legacy consumers and `ReportGenerator`. |
| `percentage` | `round(count / total_gap_observed * 100, 1)` if `total_gap_observed > 0` else `0.0` | Zero-denominator safe. |
| `activity_opening_count` | `dict(seg.activity_openings_by_sender).get(sender, 0)` | All observed Episode activity openings (includes left-censored first Episode). |
| `turn_count` | `dict(seg.turn_counts_by_sender).get(sender, 0)` | Participant Turns in which `sender` spoke. |
| `transitions_sent_count` | `dict(seg.transitions_sent_by_sender).get(sender, 0)` | Speaker transitions leaving `sender`'s Turn (`from_sender`). |
| `transitions_received_count` | `dict(seg.transitions_received_by_sender).get(sender, 0)` | Speaker transitions entering `sender`'s Turn (`to_sender`). Never labeled as total speaker transition count. |
| `episode_count` | `len(seg.episodes)` | Total observed Episodes in segmented input. |
| `left_censored_episode_count` | `seg.left_censored_episode_count` | `1` if `episode_count >= 1` else `0`. |
| `total_speaker_transition_count` | `len(seg.transitions)` | Global speaker transition count across all Episodes. |
| `episode_gap_minutes` | `seg.config.episode_gap_minutes` | Dynamic threshold metadata (provisional default `240.0`). |
| `segmentation_input_scope` | `"all_messages"` or `"messages_argument_only"` | Transparent provenance; never claims full `MEDIA`/`DELETED` activity context when `all_messages` was not provided. |
| `low_sample_caveat` | `total_gap_observed < 5` | Descriptive small-sample flag (NOT a statistical significance threshold). |

**Zero-Denominator & Low-Sample Insight Behavior:**
- If `total_gap_observed == 0`: all senders have `percentage = 0.0`, and `insight` states neutrally that zero gap-observed episode openings occurred at threshold `episode_gap_minutes` (noting the first episode is left-censored).
- If `0 < total_gap_observed < 5`: insight appends a neutral descriptive caveat noting that proportions from fewer than 5 gap-observed openings are unstable (without framing 5 as a statistical significance cutoff).
- Neutral description: `"Pembukaan episode setelah jeda inaktivitas teramati (ambang {threshold:g} menit; bukan bukti niat inisiasi)."`

### 4.2 `RelationshipClassifier` & End-to-End Participant Cardinality Safety (R1.4)
- **Deterministic Participant Normalization:** Both `ChatAnalyzer` (`participants: set`) and `RelationshipClassifier` (`participants: List[str]`) normalize unique participants deterministically via `unique_participants = sorted(set(participants))` (deduplicating repeated names in `List[str]` before determining cardinality).
- **Exactly Two Unique Participants (`len(unique_participants) == 2`):**
  - `participant_a, participant_b = unique_participants[0], unique_participants[1]`.
  - `init_a = gap_observed_openings.get(participant_a, 0)`, `init_b = gap_observed_openings.get(participant_b, 0)`.
  - `initiation_ratio`:
    - `round(init_a / init_b, 2)` when `init_b > 0` (`initiation_ratio_available = True`, `initiation_ratio_unavailable_reason = None`)
    - `float("inf")` when `init_a > 0 and init_b == 0` (`initiation_ratio_available = True`, `initiation_ratio_unavailable_reason = None`)
    - `0.0` when `init_a == 0 and init_b == 0` (`initiation_ratio_available = False`, `initiation_ratio_unavailable_reason = "no_gap_observed_openings"`)
- **Non-Dyad Participant Counts (`len(unique_participants) != 2`: 0, 1, or $\ge 3$ unique participants):**
  - **End-to-End Guard:** All constructor paths (`ChatAnalyzer.__init__`, `RelationshipClassifier.__init__`), `_compute_metrics()`, `classify()`, `_score_stages()`, `analyze_relationship_stage()`, `analyze_balance()`, and `run_all()` must be safe against `IndexError` / unpacking errors for 0, 1, and $\ge 3$ participants.
  - **No Artificial Dyads / No Silent Slicing:** Never fabricate artificial A/B identities and never silently slice the first two participants of a $\ge 3$-participant group for dyad-only metrics.
  - **Non-Dyad `classify()` & Evidence Contract:** When `len(unique_participants) != 2`, `classify()` returns `stage="undefined"` (preserving existing non-dyad stage behavior) with structured `evidence` containing `participant_a = None`, `participant_b = None`, `participants = unique_participants`, `gap_observed_openings_a = 0`, `gap_observed_openings_b = 0`, `initiation_ratio = 0.0`, `initiation_ratio_available = False`, `initiation_ratio_unavailable_reason = "requires_exactly_two_participants"`, `total_messages = len(messages)`, `episode_count`, `left_censored_episode_count`, `episode_gap_minutes`, `speaker_transition_count = len(segmentation_result.transitions)`, and `segmentation_input_scope`.
  - **Scope Discipline:** Unrelated metrics (response time, message length, questions, repetition, validation seeking, double text, emotion timeline) retain their existing contracts and are not refactored in Stage 2.
- Global dyad evidence fields: `participant_a`, `participant_b`, `participants`, `gap_observed_openings_a`, `gap_observed_openings_b`, `initiation_ratio`, `initiation_ratio_available`, `initiation_ratio_unavailable_reason`, `episode_count`, `left_censored_episode_count`, `episode_gap_minutes`, `speaker_transition_count = len(segmentation_result.transitions)`, `segmentation_input_scope`.

---

## 5. Proposed API

```python
class ChatAnalyzer:
    def __init__(
        self,
        messages: List[Message],
        participants: set,
        *,
        all_messages: Optional[Sequence[Message]] = None,
        segmentation_config: Optional[SegmentationConfig] = None,
        segmentation_result: Optional[SegmentationResult] = None,
    ): ...

class RelationshipClassifier:
    def __init__(
        self,
        messages: List[Message],
        participants: List[str],
        *,
        all_messages: Optional[Sequence[Message]] = None,
        segmentation_config: Optional[SegmentationConfig] = None,
        segmentation_result: Optional[SegmentationResult] = None,
    ): ...
```

---

## 6. `SegmentationResult` Ownership, Input Consistency & Validation (R1)

### 6.1 Single Shared `SegmentationResult`
- `ChatAnalyzer.__init__` resolves `self.segmentation_result` **once** (reusing an injected `segmentation_result` if provided, otherwise calling `segment_conversation(seg_input, config=segmentation_config)`), and passes `segmentation_result=self.segmentation_result` to `RelationshipClassifier(...)`.
- Guarantee: `analyzer.segmentation_result is analyzer.relationship_classifier.segmentation_result` (zero duplicate segmentation).
- Standalone `RelationshipClassifier` callers remain fully supported (computing their own `SegmentationResult` when `segmentation_result` is `None`).

### 6.2 `messages` and `all_messages` Consistency Validation
- **When `all_messages is not None`:**
  - Compute `text_projection = [m for m in all_messages if m.message_type == MessageType.TEXT]`.
  - Require exact positional `Message` equality: `len(text_projection) == len(messages) and all(a == b for a, b in zip(text_projection, messages))`.
  - This preserves source order, preserves duplicate `Message` records and duplicate/empty `message_id`s (never keys on `message_id`), rejects empty `all_messages` when `messages` is non-empty, rejects missing/extra TEXT records, and rejects a different conversation sequence even when lengths match — raising a clear `ValueError`.
  - Set `seg_input = all_messages` and `segmentation_input_scope = "all_messages"`.
- **When `all_messages is None`:**
  - Set `seg_input = messages` (do not assume it came from `ChatParser`) and `segmentation_input_scope = "messages_argument_only"`.

### 6.3 Injected `SegmentationResult` Validation (R1.1)
When `segmentation_result is not None`, validate deterministically against `seg_input`:
1. If `segmentation_config is not None` and `segmentation_result.config != segmentation_config`: raise `ValueError`.
2. If `segmentation_result.total_input_messages != len(seg_input)`: raise `ValueError`.
3. For every `ep` in `segmentation_result.episodes`:
   - **Explicit tuple length check before `zip()` (R1.1):** Require `len(ep.activity_message_indices) == len(ep.activity_message_ids)`. If unequal (either fewer or more IDs than indices), raise `ValueError` immediately with a clear message.
   - Once lengths match, iterate `zip(ep.activity_message_indices, ep.activity_message_ids)` and require `0 <= idx < len(seg_input)` and `seg_input[idx].message_id == mid` (else raise `ValueError`).
4. **Caller responsibility:** Callers injecting a pre-computed `SegmentationResult` are responsible for ensuring it was produced from the exact same source sequence and ordering as `seg_input`.

---

## 7. API Compatibility vs. Intentional Semantic Change (R1 Final Clarification)

Stage 2 preserves **API and structural compatibility**, **not** complete semantic backward compatibility:

- **Preserved API & Structural Compatibility:**
  - Existing 2-argument constructors (`ChatAnalyzer(msgs, participants)`, `RelationshipClassifier(msgs, participants)`) remain compatible (`segmentation_input_scope = "messages_argument_only"`).
  - Production CLI paths (`main.py:86`, `privacy_cli.py:97`) pass `all_messages=chat_parser.all_messages` (`segmentation_input_scope = "all_messages"`).
  - Top-level keys of `analyze_balance().findings` remain strictly sender names; legacy field names `findings[sender]["initiations"]` and `RelationshipClassifier.evidence["initiation_ratio"]` remain available with numeric types.
- **Intentional Semantic Replacement (`BUG-004` Fix):**
  - Previously, `"initiations"` and `"initiation_ratio"` counted every cross-sender turn switch plus the first observed message.
  - After Stage 2, `"initiations"` is an alias for `"gap_observed_episode_opening_count"` and counts **only** gap-observed Episode openings ($\Delta t \ge \tau$), excluding the left-censored first Episode. Likewise, `evidence["initiation_ratio"]` adopts this gap-observed Episode-opening definition.
  - Existing consumers that depended on the old turn-switch counts **will observe changed numerical values**.
  - New consumers should prefer `"gap_observed_episode_opening_count"` and neutral episode-opening terminology rather than the legacy `"initiations"` alias.

---

## 8. Reporting & CLI Updates (Approved in R1)

1. **CLI Wiring (`chat_analyzer/cli/main.py:86` and `chat_analyzer/cli/privacy_cli.py:97`):**
   - Pass `all_messages=chat_parser.all_messages` to `ChatAnalyzer(messages, chat_parser.participants, all_messages=chat_parser.all_messages)`.
   - **Rationale:** Necessary so observed `MEDIA` and `DELETED` activity resets the episode inactivity clock and establishes accurate Episode boundaries in production CLI runs.
   - `chat_analyzer/cli/basic_cli.py` remains explicitly excluded.
2. **Neutral Report Labels, Explicit Participant A/B Identification & Ratio Availability Presentation (`chat_analyzer/reporting/markdown.py` — R1.3):**
   - Dynamically read `episode_gap_minutes`, `participant_a`, `participant_b`, `initiation_ratio_available`, and `initiation_ratio_unavailable_reason` from `r.findings` / `evidence` (never hardcoding `240` or displaying placeholder `(A/B)` when no dyad exists).
   - Update all 4 `INITIATION_BALANCE` blocks (`lines 97-102, 169-177, 274-282, 337-342`) to use `"Pembukaan Episode (jeda ≥ {gap} menit)"` and explicitly clarify that the metric reflects observed activity after an inactivity gap, not proven intentional initiation.
   - **Availability-Aware Ratio Presentation (`markdown.py:165`):**

   | Condition | Report Label | Internal Values | Report Presentation |
   | :--- | :--- | :--- | :--- |
   | Dyad (`participant_a` & `participant_b` present), both `> 0` | `Rasio Pembukaan Episode ({participant_a}/{participant_b})` | Numeric ratio, `available=True` | Formatted numeric ratio (`{ratio:.2f}`) |
   | Dyad, neither has gap-observed openings (`A == 0, B == 0`) | `Rasio Pembukaan Episode ({participant_a}/{participant_b})` | `0.0`, `available=False` | `Tidak tersedia (N=0)` (not `0.00`; never interpreted as balanced) |
   | Dyad, `A > 0, B == 0` | `Rasio Pembukaan Episode ({participant_a}/{participant_b})` | `float("inf")`, `available=True` | `∞ ({participant_b}=0)` (neutral one-sided presentation, no formatting error) |
   | Dyad, `A == 0, B > 0` | `Rasio Pembukaan Episode ({participant_a}/{participant_b})` | `0.0`, `available=True` | `0.00` |
   | Non-dyad (`participant_a is None` or `participant_b is None`) | `Rasio Pembukaan Episode` (never `(A/B)`) | `0.0`, `available=False`, `reason="requires_exactly_two_participants"` | `Tidak tersedia (membutuhkan tepat dua peserta)` (never interpreted as balanced) |

---

## 9. Regression Test Matrix (`tests/test_stage2_integration.py` — 35 Cases)

All 89 existing tests remain untouched and passing. Dedicated `tests/test_stage2_integration.py` covers:

| # | Test Case | Verification |
| :--- | :--- | :--- |
| 1 | Alternating A/B within 10 min (BUG-004 core) | `gap_observed_episode_opening_count == 0`, `episode_count == 1`, `left_censored_episode_count == 1`, `total_speaker_transition_count > 0` |
| 2 | One sender opening multiple gap-observed episodes (`< 5`) | `A: 100.0%`, `B: 0.0%`, `low_sample_caveat is True` |
| 3 | Different senders opening different episodes (`>= 5`) | Exact counts & percentages, `low_sample_caveat is False` |
| 4 | First episode left-censoring | Excluded from `gap_observed_episode_opening_count`, included in `activity_opening_count` |
| 5 | Episode opened by excluded `MEDIA` / `DELETED` via `all_messages` | Activity opener credited in `gap_observed_episode_opening_count` even with `include_media_in_turns=False` |
| 6 | Same sender opening multiple consecutive gap-observed episodes | Accurate counts across same-sender silence gaps |
| 7 | Empty conversation & single-episode conversation | Zero-division safe (`percentage == 0.0`, `initiation_ratio == 0.0`, `initiation_ratio_available is False`) |
| 8 | Threshold configuration propagation (`60.0` vs `720.0`) | `episode_gap_minutes` and episode counts reflect configured threshold |
| 9 | Shared `SegmentationResult` object identity | `analyzer.segmentation_result is analyzer.relationship_classifier.segmentation_result` |
| 10 | Direct `RelationshipClassifier` standalone use | Works with 2 args, with `all_messages`, and with injected `segmentation_result` |
| 11 | Legacy 2-arg constructor compatibility | `ChatAnalyzer(msgs, {"A", "B"})` and `RelationshipClassifier(msgs, ["A", "B"])` work unchanged |
| 12 | `messages_argument_only` vs `all_messages` scope | `segmentation_input_scope` accurately distinguishes both modes; `MEDIA` clock reset only with `all_messages` |
| 13 | Consistency between `analyze_balance()` findings and `ReportGenerator` output | `ReportGenerator` renders exact counts without error |
| 14 | `all_messages` empty while `messages` non-empty | Raises `ValueError` |
| 15 | `TEXT` projection mismatch (missing or extra `TEXT` record in `all_messages`) | Raises `ValueError` |
| 16 | Same-length but different conversation sequence in `all_messages` | Raises `ValueError` |
| 17 | Duplicate `message_id`s in matching `TEXT` projection | Accepted cleanly (comparison uses `Message` equality, not `message_id` keys) |
| 18 | Injected `SegmentationResult` with mismatched `segmentation_config` | Raises `ValueError` |
| 19 | Injected `SegmentationResult` with incorrect `total_input_messages` | Raises `ValueError` |
| 20 | Injected `SegmentationResult` with out-of-range activity indices or misaligned `activity_message_ids` | Raises `ValueError` |
| 21 | CLI `main.py` passes `all_messages=chat_parser.all_messages` | Verified via call-site / integration test |
| 22 | CLI `privacy_cli.py` passes `all_messages=chat_parser.all_messages` | Verified via call-site / integration test |
| 23 | Dynamic report threshold label (`episode_gap_minutes=60.0` vs `240.0`) | Report renders `jeda ≥ 60 menit` / `jeda ≥ 240 menit` dynamically (not hardcoded) |
| 24 | Neutral report wording (no intentional-initiation claims) | Report contains `"Pembukaan Episode"` / `"Rasio Pembukaan Episode"` and explains gap-observed activity |
| 25 | Per-sender transition attribution vs global transition count | `transitions_sent_count`, `transitions_received_count` reconcile to `total_speaker_transition_count == len(seg.transitions)` |
| 26 | `RelationshipClassifier` evidence `speaker_transition_count` == `len(seg.transitions)` | Matches global transition count, not a single sender's received count |
| 27 | Legacy alias & ratio semantic alignment | `findings[s]["initiations"] == findings[s]["gap_observed_episode_opening_count"]` for all senders; `evidence["initiation_ratio"]` reflects gap-observed Episode openings rather than speaker transitions |
| 28 | Alternating high-transition chat vs report rendering | Many speaker transitions within one Episode yield `initiations == 0` (no false Episode openings), and `ReportGenerator` renders cleanly using the preserved structure and new neutral labels |
| 29 | Zero gap-observed openings report availability | Internal `initiation_ratio == 0.0` with `initiation_ratio_available is False`; report displays `Tidak tersedia (N=0)` rather than `0.00` and does not interpret as balanced |
| 30 | One-sided gap-observed openings report presentation | `participant_a > 0, participant_b == 0` renders `∞ ({participant_b}=0)` and `participant_a == 0, participant_b > 0` renders `0.00` without formatting error or misleading balance interpretation |
| 31 | Deterministic A/B participant mapping with asymmetric fixture (R1.2) | Using an asymmetric fixture where Alice has 2 gap-observed episode openings and Bob has 1: (a) `ChatAnalyzer(msgs, {"Bob", "Alice"})` (`set` contract) yields `participant_a == "Alice"`, `participant_b == "Bob"`, `gap_observed_openings_a == 2`, `gap_observed_openings_b == 1`, `initiation_ratio == 2.00`; (b) `RelationshipClassifier(msgs, ["Bob", "Alice"])` and `RelationshipClassifier(msgs, ["Alice", "Bob"])` (`List[str]` contract) produce identical `participant_a == "Alice"`, `participant_b == "Bob"`, `gap_observed_openings_a == 2`, `gap_observed_openings_b == 1`, and `initiation_ratio == 2.00` without inverting numerator and denominator |
| 32 | Report label identifies participant A and B explicitly (R1.1) | `ReportGenerator` renders `Rasio Pembukaan Episode (Alice/Bob)` (and `∞ (Bob=0)` when one-sided) matching `evidence["participant_a"]` and `evidence["participant_b"]` |
| 33 | Injected `SegmentationResult` with fewer `activity_message_ids` than `activity_message_indices` (R1.1) | Explicit length check before `zip()` raises `ValueError` |
| 34 | Injected `SegmentationResult` with more `activity_message_ids` than `activity_message_indices` (R1.1) | Explicit length check before `zip()` raises `ValueError` |
| 35 | Participant cardinality safety — Scenarios A–E (R1.4) | **Scenario A (0 participants):** `ChatAnalyzer([], set())` and `RelationshipClassifier([], [])` construct and run cleanly without error. **Scenario B (1 participant with messages):** Non-empty single-sender chat runs through `ChatAnalyzer` & `RelationshipClassifier` without error or artificial A/B pair. **Scenario C (3 participants with messages):** Non-empty 3-sender chat runs through `ChatAnalyzer` & `RelationshipClassifier` without `IndexError`, artificial A/B pair, or silent 2-participant slicing. **Scenario D (Duplicate participant names):** `RelationshipClassifier` with `["Alice", "Alice"]` normalizes to 1 unique participant (non-dyad), while `["Bob", "Alice", "Alice"]` normalizes to 2 unique participants (`participant_a == "Alice"`, `participant_b == "Bob"`). **Scenario E (Normal asymmetric dyad):** Preserves Test #31 fixture (`Alice = 2, Bob = 1` -> `initiation_ratio == 2.00`). For all non-dyad scenarios (A, B, C, and 1-unique D): `participant_a is None`, `participant_b is None`, `initiation_ratio == 0.0`, `initiation_ratio_available is False`, `initiation_ratio_unavailable_reason == "requires_exactly_two_participants"`, and `ReportGenerator` renders neutral `Rasio Pembukaan Episode` -> `Tidak tersedia (membutuhkan tepat dua peserta)` without `(A/B)` |

---

## 10. Scope Boundaries & Explicit Exclusions

- **Included:** `BUG-004` integration across `analyzer.py`, `classifier.py`, `main.py`, `privacy_cli.py`, `markdown.py`, and `tests/test_stage2_integration.py`.
- **Excluded:** Response-time arithmetic (`BUG-012`), negative/mixed-timezone handling in unrelated metrics, burst/double-text refactoring, `BUG-005`, `BUG-006`–`BUG-013`, and legacy `chat_analyzer/cli/basic_cli.py`.

---

## 11. Risks & Mitigations

| Risk | Mitigation |
| :--- | :--- |
| Updating report wording could break an existing `test_reporting.py` assertion. | Inspected `tests/test_reporting.py`: assertions check `| Indikasi Heuristik |`, `| Validasi emosional |`, and section headers — none hardcode `| Inisiasi |` or `| Ratio Inisiasi |`. |
| Inconsistent `all_messages` passed by callers could silently misattribute episodes. | Enforced exact positional `Message`-equality `TEXT` projection check raising `ValueError`. |
| Stale or mismatched injected `SegmentationResult`. | Enforced `config`, `total_input_messages`, index bounds, and `activity_message_ids` validation. |

---

## 12. Exact Final Stage 2 File Scope (6 Files — Pending Implementation Authorization)

1. `chat_analyzer/analysis/analyzer.py`
2. `chat_analyzer/analysis/classifier.py`
3. `chat_analyzer/cli/main.py`
4. `chat_analyzer/cli/privacy_cli.py`
5. `chat_analyzer/reporting/markdown.py`
6. `tests/test_stage2_integration.py`

No other source or test file is authorized for modification.

---

## 13. Open Decisions

All Open Decisions (#1 CLI Wiring, #2 Neutral Report Labels, #3 Dedicated Integration Test File) are resolved in R1. Pending final independent review and explicit implementation authorization for Stage 2.
