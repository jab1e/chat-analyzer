# T-006 Technical Design Proposal (Revision R3) — Conversation Turn & Episode Segmentation (BUG-004)

**Status:** T-006 R3 DESIGN REVISION COMPLETE — AWAITING FINAL INDEPENDENT REVIEW (IMPLEMENTATION NOT AUTHORIZED)  
**Baseline HEAD:** `f10062709094f2b55b9690eded9827d7e4f35229` (T-005 committed & verified, 58 passed)  
**Priority Reference:** `docs/phase1c/01_BACKLOG_REASSESSMENT.md`  
**Related Defect:** `BUG-004` (Turn-switch initiation inflation)

### Revision R3 Summary
1. **$O(N)$ Participant Tracking & Complete Complexity Accounting:** Replaced linear `msg.sender not in ep_act_participants` checks with an internal `ep_act_participant_seen: set` paired with an ordered list; stated complete complexity as $O(N + U \log U)$ time ($O(N)$ segmentation pass + $O(U \log U)$ summary tuple sorting over $U \le N$ unique senders) and $O(N)$ auxiliary space.
2. **Complete Episode Activity Provenance:** Added `Episode.activity_message_indices: Tuple[int, ...]` and `Episode.activity_message_ids: Tuple[str, ...]` with positional alignment and cross-Episode partition invariants (including activity-only zero-Turn Episodes).
3. **Explicit Timestamp Endpoint Semantics:** Distinguished source-order endpoints (`first_activity_timestamp`, `last_activity_timestamp` on `Episode`; `first_message_timestamp`, `last_message_timestamp` on `Turn`) from `Episode.latest_reliable_activity_timestamp`, clarified mixed-awareness endpoint behavior, and defined `SpeakerTransition.gap_seconds` between `prev_turn.last_message_timestamp` and `turn.first_message_timestamp` (retaining negative gaps descriptively without splitting Episodes).
4. **Unsupported `MessageType` Validation:** Rejected any unsupported `msg.message_type` with `ValueError` before returning partial results while preserving legacy 7-field `Message` compatibility (default `MessageType.TEXT`).
5. **Neutral Episode-Opening Terminology:** Renamed `confirmed_activity_initiations_by_sender` to `gap_observed_episode_openings_by_sender` — an operational activity-gap measure, never evidence of intentional human initiation — with neutral wording carried into Stage 2.

---

## 1. Executive Summary

Following **T-005** (Normalized `Message` model and hardened WhatsApp parser), the codebase preserves source order, `message_id`, `line_number`/`end_line_number`, `message_type` (`TEXT`, `MEDIA`, `SYSTEM`, `DELETED`), and timezone awareness metadata. However, `ChatAnalyzer` and `RelationshipClassifier` still operate on a flat `List[Message]` with no structural representation of **Episodes** or **Turns**.

This structural gap causes **`BUG-004`**: every cross-sender switch (`prev.sender != curr.sender`) is counted as a conversation initiation in both `ChatAnalyzer._compute_sender_stats()` (`analyzer.py:39-49`) and `RelationshipClassifier._compute_metrics()` (`classifier.py:59-88`).

This proposal specifies **Alternative A**: a **standalone, pure, deeply immutable Conversation Segmentation Engine** (`chat_analyzer/analysis/segmentation.py`) using a two-layer model — **Activity-Based Episodes** and **Eligible-Message Turns within Episodes** — executed in a deterministic single pass without mutating input `Message` objects.

---

## 2. Current-State Findings (Code-Verified)

Direct inspection at HEAD `f10062709094f2b55b9690eded9827d7e4f35229` confirms:

| Area | File & Line References | Observed Behavior |
| :--- | :--- | :--- |
| **Flat initiation counting (`BUG-004`)** | `chat_analyzer/analysis/analyzer.py:39-49` | Increments `stats[curr.sender]['initiations'] += 1` on every `prev.sender != curr.sender` (line 46) and unconditionally credits `self.messages[0].sender` (lines 48–49). |
| **Duplicated `BUG-004` in classifier** | `chat_analyzer/analysis/classifier.py:59-88` | Repeats the exact same flat turn-switch initiation logic (`init_a` / `init_b` at lines 78–88). |
| **Unguarded timestamp arithmetic** | `chat_analyzer/analysis/analyzer.py:34-37, 43`, `classifier.py:79, 97, 138` | Directly subtracts/compares `Message.timestamp` without awareness compatibility or negative-delta guards. |
| **Ad-hoc burst loops** | `chat_analyzer/analysis/analyzer.py:323-360`, `classifier.py:90-104` | Duplicated burst grouping with trailing-sequence flush omitted in `classifier.py:90-104`. |
| **Test coverage gap** | `tests/test_metrics.py` | Only covers `BUG-002` and `BUG-003`; zero unit tests for `analyze_balance`, `analyze_response_time`, `analyze_after_read`, or `RelationshipClassifier._compute_metrics`. |

---

## 3. Root Cause & Relationship with BUG-004

The current codebase conflates four distinct phenomena:
1. **Speaker transition (turn switch):** Changing speaker within an active Episode.
2. **Left-censored first Episode opening:** The first observed participant activity in an export where prior silence is unknown.
3. **Gap-observed Episode opening:** A participant sending the first observed activity of a new Episode after an observable preceding inactivity gap $\Delta t \ge \tau$ (an operational activity-gap measure, not proof of intentional initiation).
4. **Episode turn opening:** The first turn-eligible message within an Episode (which may differ from the activity opener if an excluded `MEDIA`/`DELETED` record opened the Episode).

T-006 models all four explicitly so `include_media_in_turns` and `include_deleted_in_turns` can **never** silently alter activity-opening attribution or fabricate false left-censoring.

---

## 4. Operational Definitions (Revised R3)

### 4.1 Input Validation & Two-Layer Separation
Before processing each record, validate `msg.message_type in (MessageType.TEXT, MessageType.MEDIA, MessageType.SYSTEM, MessageType.DELETED)`. Any unsupported `message_type` (e.g., `"unknown"`, `None`, arbitrary enum/int) **must raise `ValueError`** immediately before returning any partial result. Legacy 7-field `Message(...)` objects remain fully valid because `Message.message_type` defaults to `MessageType.TEXT`.

| Input Record Category | `is_episode_activity` (Layer 1: Episodes) | `is_turn_eligible` (Layer 2: Turns) | Turn-Break Effect |
| :--- | :--- | :--- | :--- |
| **`TEXT`** (valid non-empty sender) | `True` | `True` | Normal turn participant |
| **`MEDIA`** (valid non-empty sender) | **`True` (always)** | `config.include_media_in_turns` (default `True`) | Always participates in Episode boundaries/activity clock; joins Turns only when `True` |
| **`DELETED`** (valid non-empty sender) | **`True` (always)** | `config.include_deleted_in_turns` (default `True`) | Always participates in Episode boundaries/activity clock; joins Turns only when `True` |
| **`SYSTEM`** (`message_type == SYSTEM` or `sender == "__system__"`) | `False` | `False` | Accounted separately; breaks active Turn only when `config.system_breaks_turn=True` |
| **Invalid / empty sender** (`not isinstance(sender, str)` or `sender.strip() == ""`) | `False` | `False` | Logged as `invalid_sender` anomaly; accounted separately |

### 4.2 Activity-Based Episode & Left-Censoring (Layer 1)
- An **Episode** is a maximal contiguous sequence (in source order) of valid participant activity records (`TEXT`, `MEDIA`, `DELETED`) separated from the next Episode by an observable positive inactivity gap $\Delta t \ge \tau$ ($\tau = \text{episode\_gap\_minutes} \times 60$ seconds) measured against the **last reliable activity timestamp**.
- **Activity Provenance:** Every Episode records `activity_message_indices: Tuple[int, ...]` (unique, source-ordered) and positionally aligned `activity_message_ids: Tuple[str, ...]` (preserving `""` and duplicates), including for activity-only (zero-Turn) Episodes.
- **Opening Identity Distinction:** `opening_activity_sender` / `opening_activity_index` (always populated) vs. `opening_turn_sender` / `opening_turn_index` (`None` when `turn_count == 0`).
- **Left-Censoring:** `is_left_censored = True` **iff** the Episode is the first observed participant-activity Episode (`episode_index == 0`). Every subsequent Episode opened by $\Delta t \ge \tau$ has `is_left_censored = False` — even when opened by excluded `MEDIA`/`DELETED`.
- **Provisional Configurable Default Threshold:** `episode_gap_minutes = 240.0` (provisional operational default, **not** an established scientific standard). Rejects `0`, negative, `NaN`, `±inf`, `bool`, and non-numeric values with `ValueError`. Sensitivity plan covers `120`, `240`, `360`, and `720` minutes.

### 4.3 Turn & Speaker Transition (Layer 2)
- A **Turn** is a maximal **contiguous eligible participant-message sequence** (in source order) from the **same valid sender** within the **same Episode** without an intervening turn-breaking event.
- Episode boundaries close any open Turn and never emit a `SpeakerTransition`.
- `SYSTEM` turn breaks (`system_breaks_turn=True`) flush any open Turn; `SpeakerTransition` is computed strictly from consecutive participant Turns within the same Episode (`A → SYSTEM → B` produces 1 transition; `A1 → SYSTEM → A2` produces 0 transitions).

### 4.4 Timestamp Endpoint Semantics & Last-Reliable-Activity Rule (R3)
- **Source-Order Endpoints vs. Reliable Activity Clock:**
  - On `Episode`:
    - `first_activity_timestamp`: timestamp of the first participant activity record in source order.
    - `last_activity_timestamp`: timestamp of the last participant activity record in source order (may be chronologically earlier than `first_activity_timestamp` if out-of-order records occur; never assumed `>= first_activity_timestamp`).
    - `latest_reliable_activity_timestamp`: the final reliable high-water activity clock value for that Episode used for inactivity comparisons (never regresses on out-of-order timestamps within the same awareness regime).
  - On `Turn`:
    - `first_message_timestamp`: timestamp of the first turn-eligible message in source order.
    - `last_message_timestamp`: timestamp of the last turn-eligible message in source order (not assumed chronologically `>= first_message_timestamp`).
  - **Never use a source-order endpoint as a substitute for the reliable activity clock**, and **never sort input messages**.
- **Mixed Timezone Regimes on Endpoints:** If an Episode or Turn spans a mixed aware/naive transition, source-order endpoints preserve original source timestamps verbatim (potentially differing in awareness) and must never be subtracted directly without checking actual awareness. `latest_reliable_activity_timestamp` reflects the re-anchored awareness regime.
- **`SpeakerTransition.gap_seconds`:** Defined strictly as the difference between `prev_turn.last_message_timestamp` (last source-order message of the previous Turn) and `turn.first_message_timestamp` (first source-order message of the next Turn):
  - Same awareness: UTC-normalized difference (if aware) or direct difference (if naive). A negative transition gap is retained descriptively and **never** triggers an Episode split or exception.
  - Mixed awareness: `gap_seconds = None` (never raises `TypeError`).
- **Actual Awareness Derivation:** Always derive `actual_aware = (msg.timestamp.tzinfo is not None and msg.timestamp.utcoffset() is not None)`. If `actual_aware != msg.timezone_aware`, record `SegmentationAnomaly("timezone_metadata_mismatch")` without mutating `msg`.
- **Last-Reliable-Activity Clock (`reliable_ts`, `reliable_aware`):**
  1. First activity: sets `reliable_ts, reliable_aware`.
  2. Comparable $\Delta t \ge 0$: if $\Delta t \ge \tau$, flush Episode and open new Episode (`is_left_censored=False`, `preceding_gap_seconds=delta`); advance `reliable_ts`.
  3. Out-of-order ($\Delta t < 0$): record `timestamp_out_of_order` anomaly, do **not** split Episode, do **not** regress `reliable_ts`.
  4. Mixed awareness (`actual_aware != reliable_aware`): record `mixed_timezone_awareness` anomaly, do **not** subtract/split, re-anchor `(reliable_ts, reliable_aware)` to `(msg.timestamp, actual_aware)`.

---

## 5. Architectural Alternatives & 6. Recommended Design

Retain **Alternative A** — Standalone Pure Segmentation Engine (`chat_analyzer/analysis/segmentation.py`, re-exported via `chat_analyzer/analysis/__init__.py`).

---

## 7. Proposed Deeply Immutable Data Model & API (Revised R3)

All public dataclasses use `@dataclass(frozen=True)` with strictly immutable field types (`Tuple`, primitives, `Optional`, `datetime`). Internal sets/lists used during execution are never exposed.

```python
@dataclass(frozen=True)
class SegmentationConfig:
    episode_gap_minutes: float = 240.0   # Provisional configurable default (finite > 0, not bool)
    include_media_in_turns: bool = True
    include_deleted_in_turns: bool = True
    system_breaks_turn: bool = False

    def __post_init__(self) -> None:
        val = self.episode_gap_minutes
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError("episode_gap_minutes must be a finite positive number (not bool).")
        if not math.isfinite(val) or val <= 0:
            raise ValueError("episode_gap_minutes must be finite and strictly greater than 0.")

@dataclass(frozen=True)
class SegmentationAnomaly:
    index: int
    message_id: str
    line_number: int
    reason: str                          # "invalid_sender" | "timestamp_out_of_order" | "mixed_timezone_awareness" | "timezone_metadata_mismatch"
    detail: str = ""                     # Structural only; zero raw message body

@dataclass(frozen=True)
class Turn:
    turn_id: str                         # "turn_000001"
    episode_id: str                      # "ep_000001"
    sender: str
    start_index: int
    end_index: int
    message_indices: Tuple[int, ...]
    message_ids: Tuple[str, ...]
    line_start: int
    line_end: int
    first_message_timestamp: datetime    # First turn-eligible message in source order
    last_message_timestamp: datetime     # Last turn-eligible message in source order
    message_count: int
    text_count: int
    media_count: int
    deleted_count: int
    word_count: int
    char_count: int
    question_count: int
    is_episode_opening_turn: bool

@dataclass(frozen=True)
class SpeakerTransition:
    episode_id: str
    from_turn_id: str
    to_turn_id: str
    from_sender: str
    to_sender: str
    gap_seconds: Optional[float]         # prev_turn.last_message_timestamp -> turn.first_message_timestamp (None if mixed awareness)

@dataclass(frozen=True)
class Episode:
    episode_id: str                      # "ep_000001"
    turn_ids: Tuple[str, ...]            # () for activity-only episodes
    activity_message_indices: Tuple[int, ...]  # Complete ordered participant-activity indices
    activity_message_ids: Tuple[str, ...]      # Positionally aligned optional message IDs
    opening_activity_sender: str
    opening_activity_index: int
    opening_turn_sender: Optional[str]   # None if turn_count == 0
    opening_turn_index: Optional[int]    # None if turn_count == 0
    is_left_censored: bool               # True ONLY for first observed activity episode
    activity_participants: Tuple[str, ...]
    turn_participants: Tuple[str, ...]
    first_activity_timestamp: datetime   # First activity in source order
    last_activity_timestamp: datetime    # Last activity in source order
    latest_reliable_activity_timestamp: datetime  # Reliable high-water clock for this episode
    preceding_gap_seconds: Optional[float]
    activity_message_count: int
    turn_eligible_message_count: int
    turn_count: int
    speaker_transition_count: int

@dataclass(frozen=True)
class SegmentationResult:
    config: SegmentationConfig
    turns: Tuple[Turn, ...]
    episodes: Tuple[Episode, ...]
    transitions: Tuple[SpeakerTransition, ...]
    system_message_indices: Tuple[int, ...]
    system_message_ids: Tuple[str, ...]
    anomalies: Tuple[SegmentationAnomaly, ...]
    total_input_messages: int
    activity_message_count: int
    turn_eligible_message_count: int
    excluded_activity_message_count: int
    system_message_count: int
    invalid_sender_message_count: int
    left_censored_episode_count: int
    activity_openings_by_sender: Tuple[Tuple[str, int], ...]               # All episodes (opening_activity_sender)
    gap_observed_episode_openings_by_sender: Tuple[Tuple[str, int], ...]   # Episodes with is_left_censored == False (operational gap measure)
    turn_openings_by_sender: Tuple[Tuple[str, int], ...]                   # Episodes with opening_turn_sender is not None
    turn_counts_by_sender: Tuple[Tuple[str, int], ...]
    transitions_sent_by_sender: Tuple[Tuple[str, int], ...]                # from_sender
    transitions_received_by_sender: Tuple[Tuple[str, int], ...]            # to_sender
```

**Public API:** `segment_conversation(messages: Sequence[Message], config: Optional[SegmentationConfig] = None) -> SegmentationResult`

---

## 8. Revised Single-Pass Algorithm & Complexity (R3)

**Complexity:**
- **Segmentation pass:** Deterministic **$O(N)$ time** using internal hash sets (`ep_act_participant_seen`, `ep_turn_participant_seen`) and hash-table counters (`defaultdict(int)`) with $O(1)$ amortized membership/update.
- **Summary tuple construction:** $O(U \log U)$ where $U \le N$ is the number of unique senders, giving total time **$O(N + U \log U)$** and **$O(N)$ auxiliary space** (never duplicates message content strings).

```text
1. cfg = config or SegmentationConfig()
   threshold_sec = cfg.episode_gap_minutes * 60.0
   VALID_TYPES = (MessageType.TEXT, MessageType.MEDIA, MessageType.SYSTEM, MessageType.DELETED)

2. State:
   all_turns, all_episodes, all_transitions, anomalies = [], [], [], []
   system_indices, system_ids = [], []
   activity_count = eligible_count = excluded_activity_count = invalid_sender_count = 0

   # Active Episode state (Layer 1)
   ep_id = None
   ep_left_censored = False
   ep_preceding_gap = None
   ep_open_act_sender = ep_open_act_index = None
   ep_first_act_ts = ep_last_act_ts = None
   ep_act_indices, ep_act_ids = [], []
   ep_act_participants = []
   ep_act_participant_seen = set()       # Internal O(1) membership guard
   ep_act_count = ep_elig_count = 0
   ep_turns = []
   ep_turn_participants = []
   ep_turn_participant_seen = set()      # Internal O(1) membership guard
   ep_transition_count = 0

   # Active Turn state (Layer 2)
   active_turn_items = []                # List of (idx, msg, actual_aware)

   # Reliable Activity Clock
   reliable_ts = None
   reliable_aware = None

3. Helper flush_turn():
   if not active_turn_items: return
   turn = build_turn(active_turn_items, turn_id=next_turn_id(), episode_id=ep_id,
                     is_episode_opening_turn=(len(ep_turns) == 0))
   if ep_turns:
       prev_turn = ep_turns[-1]
       if prev_turn.sender != turn.sender:
           t_gap = compute_turn_gap(prev_turn.last_message_timestamp, turn.first_message_timestamp)
           all_transitions.append(SpeakerTransition(ep_id, prev_turn.turn_id, turn.turn_id,
                                                    prev_turn.sender, turn.sender, t_gap))
           ep_transition_count += 1
   ep_turns.append(turn)
   if turn.sender not in ep_turn_participant_seen:
       ep_turn_participant_seen.add(turn.sender)
       ep_turn_participants.append(turn.sender)
   all_turns.append(turn)
   active_turn_items.clear()

4. Helper flush_episode():
   flush_turn()
   if ep_id is None: return
   open_turn_sender = ep_turns[0].sender if ep_turns else None
   open_turn_index = ep_turns[0].start_index if ep_turns else None
   ep = Episode(
       episode_id=ep_id,
       turn_ids=tuple(t.turn_id for t in ep_turns),
       activity_message_indices=tuple(ep_act_indices),
       activity_message_ids=tuple(ep_act_ids),
       opening_activity_sender=ep_open_act_sender,
       opening_activity_index=ep_open_act_index,
       opening_turn_sender=open_turn_sender,
       opening_turn_index=open_turn_index,
       is_left_censored=ep_left_censored,
       activity_participants=tuple(ep_act_participants),
       turn_participants=tuple(ep_turn_participants),
       first_activity_timestamp=ep_first_act_ts,
       last_activity_timestamp=ep_last_act_ts,
       latest_reliable_activity_timestamp=reliable_ts,
       preceding_gap_seconds=ep_preceding_gap,
       activity_message_count=ep_act_count,
       turn_eligible_message_count=ep_elig_count,
       turn_count=len(ep_turns),
       speaker_transition_count=ep_transition_count,
   )
   all_episodes.append(ep)
   reset active episode state (including ep_act_indices, ep_act_ids, ep_act_participant_seen, ep_turn_participant_seen)

5. For idx, msg in enumerate(messages):
   a) Validate msg.message_type in VALID_TYPES; else raise ValueError(f"Unsupported message_type at index {idx}.")

   b) actual_aware = (msg.timestamp.tzinfo is not None and msg.timestamp.utcoffset() is not None)
      if actual_aware != msg.timezone_aware:
          anomalies.append(SegmentationAnomaly(idx, msg.message_id, msg.line_number, "timezone_metadata_mismatch"))

   c) SYSTEM check (msg.message_type == SYSTEM or msg.sender == "__system__"):
      system_indices.append(idx); system_ids.append(msg.message_id)
      if cfg.system_breaks_turn: flush_turn()
      continue

   d) Invalid sender check (not isinstance(msg.sender, str) or not msg.sender.strip()):
      anomalies.append(SegmentationAnomaly(idx, msg.message_id, msg.line_number, "invalid_sender"))
      invalid_sender_count += 1
      continue

   e) Valid participant activity (TEXT / MEDIA / DELETED):
      activity_count += 1
      if ep_id is None:
          start_new_episode(idx, msg, is_left_censored=True, preceding_gap=None)
          reliable_ts, reliable_aware = msg.timestamp, actual_aware
      elif actual_aware != reliable_aware:
          anomalies.append(SegmentationAnomaly(idx, msg.message_id, msg.line_number, "mixed_timezone_awareness"))
          reliable_ts, reliable_aware = msg.timestamp, actual_aware
      else:
          delta = utc_delta(reliable_ts, msg.timestamp) if actual_aware else (msg.timestamp - reliable_ts).total_seconds()
          if delta < 0:
              anomalies.append(SegmentationAnomaly(idx, msg.message_id, msg.line_number, "timestamp_out_of_order"))
          elif delta >= threshold_sec:
              flush_episode()
              start_new_episode(idx, msg, is_left_censored=False, preceding_gap=delta)
              reliable_ts, reliable_aware = msg.timestamp, actual_aware
          else:
              reliable_ts, reliable_aware = msg.timestamp, actual_aware

      # Record activity on active Episode (Layer 1 — O(1) participant tracking)
      ep_act_indices.append(idx)
      ep_act_ids.append(msg.message_id)
      ep_act_count += 1
      ep_last_act_ts = msg.timestamp
      if msg.sender not in ep_act_participant_seen:
          ep_act_participant_seen.add(msg.sender)
          ep_act_participants.append(msg.sender)

   f) Turn eligibility (Layer 2):
      is_eligible = (
          msg.message_type == TEXT
          or (msg.message_type == MEDIA and cfg.include_media_in_turns)
          or (msg.message_type == DELETED and cfg.include_deleted_in_turns)
      )
      if not is_eligible:
          excluded_activity_count += 1
          continue

      eligible_count += 1
      ep_elig_count += 1
      if active_turn_items and msg.sender != active_turn_items[-1][1].sender:
          flush_turn()
      active_turn_items.append((idx, msg, actual_aware))

6. At EOF:
   flush_episode()
   Build sorted immutable summary tuples and return SegmentationResult.
```

---

## 9. Acceptance Criteria (Revised R3)

1. **Full Message Conservation:**
   - `total_input_messages == activity_message_count + system_message_count + invalid_sender_message_count`
   - `activity_message_count == turn_eligible_message_count + excluded_activity_message_count`
2. **Episode Activity Provenance Invariants (R3):**
   - Every valid participant-activity index belongs to **exactly one** Episode.
   - The union of `e.activity_message_indices` across all Episodes equals the complete set of valid participant-activity input indices, with zero duplicates across Episodes.
   - `len(e.activity_message_ids) == len(e.activity_message_indices) == e.activity_message_count` with exact positional alignment (including for activity-only Episodes).
3. **Episode & Turn Conservation:**
   - `sum(e.activity_message_count for e in episodes) == activity_message_count`
   - `sum(e.turn_eligible_message_count for e in episodes) == turn_eligible_message_count`
   - `sum(t.message_count for t in turns) == turn_eligible_message_count`
   - `sum(e.turn_count for e in episodes) == len(turns)`
4. **Opening & Left-Censoring Conservation:**
   - `sum(c for _, c in activity_openings_by_sender) == len(episodes)`
   - `sum(c for _, c in gap_observed_episode_openings_by_sender) == len(episodes) - left_censored_episode_count`
   - `sum(c for _, c in turn_openings_by_sender) == sum(1 for e in episodes if e.turn_count > 0)`
   - Toggling `include_media_in_turns` or `include_deleted_in_turns` never alters `len(episodes)`, `activity_openings_by_sender`, or `gap_observed_episode_openings_by_sender`.
5. **Transition Attribution Reconciliation:**
   - `sum(c for _, c in transitions_sent_by_sender) == sum(c for _, c in transitions_received_by_sender) == len(transitions) == sum(e.speaker_transition_count for e in episodes)`
6. **Input Validation & Immutability:** Unsupported `message_type` raises `ValueError`; result structures are deeply immutable; input `Message` objects are unmutated; all 58 existing tests pass unchanged in Stage 1.

---

## 10. Proposed Test Matrix (`tests/test_segmentation.py` — Revised R3)

| # | Test Case | Expected Verification |
| :--- | :--- | :--- |
| 1–25 | All 25 R2 test cases (empty, single, left-censored, excluded MEDIA/DELETED first activity, multiple excluded boundaries, differing activity/turn openers, zero-Turn Episodes, independent counters, activity clock reset, bursts & alternating BUG-004, threshold boundaries, `SYSTEM` breaks, identical timestamps, `12:00→11:00→15:59` non-regression, invalid sender, missing/duplicate IDs & legacy `Message`, threshold validation, timezone aware/naive + mixed re-anchoring, metadata mismatch, deep immutability, transition reconciliation, sensitivity matrix 120/240/360/720, mixed `parser.all_messages`) | All R2 assertions preserved (using `gap_observed_episode_openings_by_sender` and explicit timestamp endpoint names) |
| 26 | $O(N)$ ordered participant tracking with many distinct senders (e.g., 500 unique senders in 1 Episode) | Exact first-appearance order preserved in `activity_participants` and `turn_participants`, zero duplicates (backed by $O(1)$ internal `set` structure) |
| 27 | Complete Episode activity provenance with multiple excluded `MEDIA`/`DELETED` records | Every activity index in exactly one Episode, zero duplicates across Episodes, `activity_message_ids` positionally aligned with `activity_message_indices` |
| 28 | Out-of-order Episode ending at EOF (`12:00 A`, `11:00 B`, EOF) | `first_activity_timestamp == 12:00`, `last_activity_timestamp == 11:00`, `latest_reliable_activity_timestamp == 12:00`, 1 Episode |
| 29 | Out-of-order Turn endpoints (`12:00 A`, `11:00 A`) | 1 Turn with `first_message_timestamp == 12:00`, `last_message_timestamp == 11:00`, `timestamp_out_of_order` anomaly |
| 30 | Negative descriptive transition gap (`12:00 A`, `11:00 B`) | 1 Episode, 2 Turns, 1 `SpeakerTransition` with `gap_seconds == -3600.0`, no Episode split, no exception |
| 31 | Unsupported `MessageType` rejection (`"poll"`, `None`, `999`) | Raises `ValueError` before returning partial result |

---

## 11. Scope Boundaries, Non-Goals & Stage 1 / Stage 2 Boundaries

- **Analytical Boundaries:** Never infer psychological intent, emotions, or relationship quality from turns, episodes, or `gap_observed_episode_openings_by_sender`.
- **Stage 1 (Requires Explicit Authorization):** Standalone `chat_analyzer/analysis/segmentation.py`, export in `chat_analyzer/analysis/__init__.py`, and `tests/test_segmentation.py` (all 31 test cases). **Zero** changes to existing metrics or outputs.
- **Stage 2 (Requires Separate Authorization After Stage 1 Audit):** Integrate into `ChatAnalyzer` and `RelationshipClassifier` using neutral wording ("gap-observed episode openings at threshold $\tau$" rather than intentional initiation claims), with optional `all_messages` and `segmentation_config` parameters preserving backward compatibility for callers passing only `parser.messages`.

---

## 12. Remaining Unresolved Decisions

All technical and semantic design questions are resolved in R3. Pending explicit authorization to begin **Stage 1** implementation (`chat_analyzer/analysis/segmentation.py`, `chat_analyzer/analysis/__init__.py`, `tests/test_segmentation.py`).
