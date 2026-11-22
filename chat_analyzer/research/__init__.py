"""Research evidence and curated academic reference stack."""

from .evidence import (
    DEFAULT_RESEARCH_KEYS,
    DeepResearcher,
    RESEARCH_STACK_AVAILABLE,
    ResearchEvidence,
    enrich_results_with_research,
)
from .stack import Domain, ResearchSource, ResearchStack

__all__ = [
    "DEFAULT_RESEARCH_KEYS",
    "DeepResearcher",
    "Domain",
    "RESEARCH_STACK_AVAILABLE",
    "ResearchEvidence",
    "ResearchSource",
    "ResearchStack",
    "enrich_results_with_research",
]
