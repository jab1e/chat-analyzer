"""Research evidence and curated academic reference stack."""

from .evidence import DeepResearcher, RESEARCH_STACK_AVAILABLE, ResearchEvidence
from .stack import Domain, ResearchSource, ResearchStack

__all__ = [
    "DeepResearcher",
    "Domain",
    "RESEARCH_STACK_AVAILABLE",
    "ResearchEvidence",
    "ResearchSource",
    "ResearchStack",
]
