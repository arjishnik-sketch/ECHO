"""Historical analogue pattern matching and distribution engine."""

from backend.app.analogue.schemas import (
    FeatureAnalysisResponse,
    AnalogueMatch,
    HorizonStatistics,
    AnalogueSearchResponse,
    ForecastResponse,
)
from backend.app.analogue.engine import (
    compute_weighted_distance,
    distance_to_similarity,
    deoverlap_candidates,
    verify_temporal_precedence,
    LeakageError,
)
from backend.app.analogue.outcomes import (
    compute_candidate_forward_outcomes,
    compute_wilson_confidence_interval,
    compute_horizon_statistics,
)
from backend.app.analogue.service import (
    get_instrument_analysis,
    search_analogues,
    get_analogue_run_by_id,
)

__all__ = [
    "FeatureAnalysisResponse",
    "AnalogueMatch",
    "HorizonStatistics",
    "AnalogueSearchResponse",
    "ForecastResponse",
    "compute_weighted_distance",
    "distance_to_similarity",
    "deoverlap_candidates",
    "verify_temporal_precedence",
    "LeakageError",
    "compute_candidate_forward_outcomes",
    "compute_wilson_confidence_interval",
    "compute_horizon_statistics",
    "get_instrument_analysis",
    "search_analogues",
    "get_analogue_run_by_id",
]
