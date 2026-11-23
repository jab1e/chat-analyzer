"""Deterministic and heuristic conversation analysis."""

from .analyzer import ChatAnalyzer
from .classifier import RelationshipClassifier
from .segmentation import (
    Episode,
    SegmentationAnomaly,
    SegmentationConfig,
    SegmentationResult,
    SpeakerTransition,
    Turn,
    segment_conversation,
)

__all__ = [
    "ChatAnalyzer",
    "Episode",
    "RelationshipClassifier",
    "SegmentationAnomaly",
    "SegmentationConfig",
    "SegmentationResult",
    "SpeakerTransition",
    "Turn",
    "segment_conversation",
]
