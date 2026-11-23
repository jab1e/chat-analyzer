"""Standalone pure conversation Turn and Episode segmentation engine (T-006 Stage 1)."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Dict, List, Optional, Sequence, Tuple

from ..models import Message, MessageType

_VALID_MESSAGE_TYPES = (
    MessageType.TEXT,
    MessageType.MEDIA,
    MessageType.SYSTEM,
    MessageType.DELETED,
)


@dataclass(frozen=True)
class SegmentationConfig:
    """Configuration for deterministic activity-based Episode and Turn segmentation."""

    episode_gap_minutes: float = 240.0  # Provisional configurable default (finite > 0, not bool)
    include_media_in_turns: bool = True
    include_deleted_in_turns: bool = True
    system_breaks_turn: bool = False

    def __post_init__(self) -> None:
        val = self.episode_gap_minutes
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError("episode_gap_minutes must be a finite positive number (not bool).")
        try:
            val_float = float(val)
        except OverflowError as exc:
            raise ValueError(
                "episode_gap_minutes cannot be represented as a finite float."
            ) from exc
        if not math.isfinite(val_float) or val_float <= 0:
            raise ValueError("episode_gap_minutes must be finite and strictly greater than 0.")
        if not math.isfinite(val_float * 60.0):
            raise ValueError("episode_gap_minutes in seconds must be finite.")


@dataclass(frozen=True)
class SegmentationAnomaly:
    """Privacy-safe structural anomaly recorded during segmentation (no raw message body)."""

    index: int
    message_id: str
    line_number: int
    reason: str
    detail: str = ""


@dataclass(frozen=True)
class Turn:
    """Maximal contiguous eligible participant-message sequence from one sender within an Episode."""

    turn_id: str
    episode_id: str
    sender: str
    start_index: int
    end_index: int
    message_indices: Tuple[int, ...]
    message_ids: Tuple[str, ...]
    line_start: int
    line_end: int
    first_message_timestamp: datetime
    last_message_timestamp: datetime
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
    """Transition between consecutive participant Turns with different senders within one Episode."""

    episode_id: str
    from_turn_id: str
    to_turn_id: str
    from_sender: str
    to_sender: str
    gap_seconds: Optional[float]


@dataclass(frozen=True)
class Episode:
    """Activity-based conversational episode bounded by observable inactivity gaps."""

    episode_id: str
    turn_ids: Tuple[str, ...]
    activity_message_indices: Tuple[int, ...]
    activity_message_ids: Tuple[str, ...]
    opening_activity_sender: str
    opening_activity_index: int
    opening_turn_sender: Optional[str]
    opening_turn_index: Optional[int]
    is_left_censored: bool
    activity_participants: Tuple[str, ...]
    turn_participants: Tuple[str, ...]
    first_activity_timestamp: datetime
    last_activity_timestamp: datetime
    latest_reliable_activity_timestamp: datetime
    preceding_gap_seconds: Optional[float]
    activity_message_count: int
    turn_eligible_message_count: int
    turn_count: int
    speaker_transition_count: int


@dataclass(frozen=True)
class SegmentationResult:
    """Deeply immutable result of segmenting a source-ordered sequence of Message records."""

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
    activity_openings_by_sender: Tuple[Tuple[str, int], ...]
    gap_observed_episode_openings_by_sender: Tuple[Tuple[str, int], ...]
    turn_openings_by_sender: Tuple[Tuple[str, int], ...]
    turn_counts_by_sender: Tuple[Tuple[str, int], ...]
    transitions_sent_by_sender: Tuple[Tuple[str, int], ...]
    transitions_received_by_sender: Tuple[Tuple[str, int], ...]


def _is_actually_aware(ts: datetime) -> bool:
    """Derive actual timezone awareness directly from a datetime object."""
    return ts.tzinfo is not None and ts.utcoffset() is not None


def _compute_compatible_delta(prev_ts: datetime, curr_ts: datetime) -> Optional[float]:
    """Compute (curr_ts - prev_ts) in seconds when awareness matches, else None."""
    prev_aware = _is_actually_aware(prev_ts)
    curr_aware = _is_actually_aware(curr_ts)
    if prev_aware != curr_aware:
        return None
    if curr_aware:
        return (curr_ts.astimezone(timezone.utc) - prev_ts.astimezone(timezone.utc)).total_seconds()
    return (curr_ts - prev_ts).total_seconds()


def _build_turn(
    items: List[Tuple[int, Message]],
    turn_id: str,
    episode_id: str,
    is_episode_opening_turn: bool,
) -> Turn:
    indices = tuple(idx for idx, _ in items)
    msg_ids = tuple(msg.message_id for _, msg in items)
    msgs = [msg for _, msg in items]

    positive_starts = [m.line_number for m in msgs if m.line_number > 0]
    positive_ends = [
        (m.end_line_number if m.end_line_number > 0 else m.line_number)
        for m in msgs
        if m.line_number > 0
    ]
    line_start = min(positive_starts) if positive_starts else 0
    line_end = max(positive_ends) if positive_ends else 0

    text_count = sum(1 for m in msgs if m.message_type == MessageType.TEXT)
    media_count = sum(1 for m in msgs if m.message_type == MessageType.MEDIA)
    deleted_count = sum(1 for m in msgs if m.message_type == MessageType.DELETED)

    return Turn(
        turn_id=turn_id,
        episode_id=episode_id,
        sender=msgs[0].sender,
        start_index=indices[0],
        end_index=indices[-1],
        message_indices=indices,
        message_ids=msg_ids,
        line_start=line_start,
        line_end=line_end,
        first_message_timestamp=msgs[0].timestamp,
        last_message_timestamp=msgs[-1].timestamp,
        message_count=len(msgs),
        text_count=text_count,
        media_count=media_count,
        deleted_count=deleted_count,
        word_count=sum(m.word_count for m in msgs),
        char_count=sum(m.char_count for m in msgs),
        question_count=sum(1 for m in msgs if m.is_question),
        is_episode_opening_turn=is_episode_opening_turn,
    )


def segment_conversation(
    messages: Sequence[Message],
    config: Optional[SegmentationConfig] = None,
) -> SegmentationResult:
    """Segment a source-ordered Message sequence into deeply immutable Episodes and Turns.

    Time complexity: O(N + U log U) where U <= N is the number of unique senders.
    Space complexity: O(N) auxiliary space. Never mutates input Message objects.
    """
    cfg = config if config is not None else SegmentationConfig()
    threshold_sec = float(cfg.episode_gap_minutes) * 60.0

    all_turns: List[Turn] = []
    all_episodes: List[Episode] = []
    all_transitions: List[SpeakerTransition] = []
    anomalies: List[SegmentationAnomaly] = []
    system_indices: List[int] = []
    system_ids: List[str] = []

    activity_count = 0
    eligible_count = 0
    excluded_activity_count = 0
    invalid_sender_count = 0

    turn_seq = 0
    ep_seq = 0

    # Active Episode state (Layer 1)
    ep_id: Optional[str] = None
    ep_left_censored = False
    ep_preceding_gap: Optional[float] = None
    ep_open_act_sender = ""
    ep_open_act_index = 0
    ep_first_act_ts: Optional[datetime] = None
    ep_last_act_ts: Optional[datetime] = None
    ep_act_indices: List[int] = []
    ep_act_ids: List[str] = []
    ep_act_participants: List[str] = []
    ep_act_participant_seen: set = set()
    ep_act_count = 0
    ep_elig_count = 0
    ep_turns: List[Turn] = []
    ep_turn_participants: List[str] = []
    ep_turn_participant_seen: set = set()
    ep_transition_count = 0

    # Active Turn state (Layer 2)
    active_turn_items: List[Tuple[int, Message]] = []

    # Reliable Activity Clock
    reliable_ts: Optional[datetime] = None
    reliable_aware: Optional[bool] = None

    # Summary counters
    activity_openings: Dict[str, int] = defaultdict(int)
    gap_observed_openings: Dict[str, int] = defaultdict(int)
    turn_openings: Dict[str, int] = defaultdict(int)
    turn_counts: Dict[str, int] = defaultdict(int)
    transitions_sent: Dict[str, int] = defaultdict(int)
    transitions_received: Dict[str, int] = defaultdict(int)

    def _start_episode(
        idx: int,
        msg: Message,
        is_left_censored: bool,
        preceding_gap: Optional[float],
    ) -> None:
        nonlocal ep_seq, ep_id, ep_left_censored, ep_preceding_gap
        nonlocal ep_open_act_sender, ep_open_act_index
        nonlocal ep_first_act_ts, ep_last_act_ts
        nonlocal ep_act_indices, ep_act_ids, ep_act_participants, ep_act_participant_seen
        nonlocal ep_act_count, ep_elig_count, ep_turns
        nonlocal ep_turn_participants, ep_turn_participant_seen, ep_transition_count

        ep_seq += 1
        ep_id = f"ep_{ep_seq:06d}"
        ep_left_censored = is_left_censored
        ep_preceding_gap = preceding_gap
        ep_open_act_sender = msg.sender
        ep_open_act_index = idx
        ep_first_act_ts = msg.timestamp
        ep_last_act_ts = msg.timestamp
        ep_act_indices = []
        ep_act_ids = []
        ep_act_participants = []
        ep_act_participant_seen = set()
        ep_act_count = 0
        ep_elig_count = 0
        ep_turns = []
        ep_turn_participants = []
        ep_turn_participant_seen = set()
        ep_transition_count = 0

    def _flush_turn() -> None:
        nonlocal turn_seq, ep_transition_count
        if not active_turn_items:
            return
        assert ep_id is not None
        turn_seq += 1
        turn_id = f"turn_{turn_seq:06d}"
        turn = _build_turn(
            active_turn_items,
            turn_id=turn_id,
            episode_id=ep_id,
            is_episode_opening_turn=(len(ep_turns) == 0),
        )
        if ep_turns:
            prev_turn = ep_turns[-1]
            if prev_turn.sender != turn.sender:
                t_gap = _compute_compatible_delta(
                    prev_turn.last_message_timestamp,
                    turn.first_message_timestamp,
                )
                all_transitions.append(
                    SpeakerTransition(
                        episode_id=ep_id,
                        from_turn_id=prev_turn.turn_id,
                        to_turn_id=turn.turn_id,
                        from_sender=prev_turn.sender,
                        to_sender=turn.sender,
                        gap_seconds=t_gap,
                    )
                )
                ep_transition_count += 1
                transitions_sent[prev_turn.sender] += 1
                transitions_received[turn.sender] += 1

        ep_turns.append(turn)
        if turn.sender not in ep_turn_participant_seen:
            ep_turn_participant_seen.add(turn.sender)
            ep_turn_participants.append(turn.sender)
        all_turns.append(turn)
        turn_counts[turn.sender] += 1
        active_turn_items.clear()

    def _flush_episode() -> None:
        nonlocal ep_id
        _flush_turn()
        if ep_id is None:
            return
        assert ep_first_act_ts is not None
        assert ep_last_act_ts is not None
        assert reliable_ts is not None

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
        activity_openings[ep.opening_activity_sender] += 1
        if not ep.is_left_censored:
            gap_observed_openings[ep.opening_activity_sender] += 1
        if ep.opening_turn_sender is not None:
            turn_openings[ep.opening_turn_sender] += 1
        ep_id = None

    for idx, msg in enumerate(messages):
        if not isinstance(msg.message_type, MessageType) or msg.message_type not in _VALID_MESSAGE_TYPES:
            raise ValueError(f"Unsupported message_type at index {idx}: {msg.message_type!r}")

        actual_aware = _is_actually_aware(msg.timestamp)
        if actual_aware != msg.timezone_aware:
            anomalies.append(
                SegmentationAnomaly(
                    index=idx,
                    message_id=msg.message_id,
                    line_number=msg.line_number,
                    reason="timezone_metadata_mismatch",
                    detail=(
                        f"Message.timezone_aware={msg.timezone_aware} disagrees with "
                        f"actual datetime awareness={actual_aware}."
                    ),
                )
            )

        if msg.message_type == MessageType.SYSTEM or msg.sender == "__system__":
            system_indices.append(idx)
            system_ids.append(msg.message_id)
            if cfg.system_breaks_turn:
                _flush_turn()
            continue

        if not isinstance(msg.sender, str) or not msg.sender.strip():
            anomalies.append(
                SegmentationAnomaly(
                    index=idx,
                    message_id=msg.message_id,
                    line_number=msg.line_number,
                    reason="invalid_sender",
                    detail="Message has empty or non-string sender.",
                )
            )
            invalid_sender_count += 1
            continue

        # Layer 1: Valid participant activity (TEXT / MEDIA / DELETED)
        activity_count += 1
        if ep_id is None:
            _start_episode(idx, msg, is_left_censored=True, preceding_gap=None)
            reliable_ts = msg.timestamp
            reliable_aware = actual_aware
        elif actual_aware != reliable_aware:
            anomalies.append(
                SegmentationAnomaly(
                    index=idx,
                    message_id=msg.message_id,
                    line_number=msg.line_number,
                    reason="mixed_timezone_awareness",
                    detail="Consecutive participant activity switched timezone awareness; clock re-anchored.",
                )
            )
            reliable_ts = msg.timestamp
            reliable_aware = actual_aware
        else:
            assert reliable_ts is not None
            if actual_aware:
                delta = (
                    msg.timestamp.astimezone(timezone.utc)
                    - reliable_ts.astimezone(timezone.utc)
                ).total_seconds()
            else:
                delta = (msg.timestamp - reliable_ts).total_seconds()

            if delta < 0:
                anomalies.append(
                    SegmentationAnomaly(
                        index=idx,
                        message_id=msg.message_id,
                        line_number=msg.line_number,
                        reason="timestamp_out_of_order",
                        detail="Participant activity timestamp precedes reliable activity clock.",
                    )
                )
            elif delta >= threshold_sec:
                _flush_episode()
                _start_episode(idx, msg, is_left_censored=False, preceding_gap=delta)
                reliable_ts = msg.timestamp
                reliable_aware = actual_aware
            else:
                reliable_ts = msg.timestamp
                reliable_aware = actual_aware

        # Record activity provenance on active Episode (O(1) participant membership)
        ep_act_indices.append(idx)
        ep_act_ids.append(msg.message_id)
        ep_act_count += 1
        ep_last_act_ts = msg.timestamp
        if msg.sender not in ep_act_participant_seen:
            ep_act_participant_seen.add(msg.sender)
            ep_act_participants.append(msg.sender)

        # Layer 2: Turn eligibility
        is_eligible = (
            msg.message_type == MessageType.TEXT
            or (msg.message_type == MessageType.MEDIA and cfg.include_media_in_turns)
            or (msg.message_type == MessageType.DELETED and cfg.include_deleted_in_turns)
        )
        if not is_eligible:
            excluded_activity_count += 1
            continue

        eligible_count += 1
        ep_elig_count += 1
        if active_turn_items and msg.sender != active_turn_items[-1][1].sender:
            _flush_turn()
        active_turn_items.append((idx, msg))

    _flush_episode()

    left_censored_count = sum(1 for ep in all_episodes if ep.is_left_censored)

    return SegmentationResult(
        config=cfg,
        turns=tuple(all_turns),
        episodes=tuple(all_episodes),
        transitions=tuple(all_transitions),
        system_message_indices=tuple(system_indices),
        system_message_ids=tuple(system_ids),
        anomalies=tuple(anomalies),
        total_input_messages=len(messages),
        activity_message_count=activity_count,
        turn_eligible_message_count=eligible_count,
        excluded_activity_message_count=excluded_activity_count,
        system_message_count=len(system_indices),
        invalid_sender_message_count=invalid_sender_count,
        left_censored_episode_count=left_censored_count,
        activity_openings_by_sender=tuple(sorted(activity_openings.items())),
        gap_observed_episode_openings_by_sender=tuple(sorted(gap_observed_openings.items())),
        turn_openings_by_sender=tuple(sorted(turn_openings.items())),
        turn_counts_by_sender=tuple(sorted(turn_counts.items())),
        transitions_sent_by_sender=tuple(sorted(transitions_sent.items())),
        transitions_received_by_sender=tuple(sorted(transitions_received.items())),
    )
