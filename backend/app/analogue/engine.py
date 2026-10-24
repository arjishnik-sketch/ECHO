"""Deterministic similarity engine, candidate retrieval, and de-overlapping filters."""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd

from backend.app.analysis.feature_extractor import CORE_FEATURE_NAMES, DEFAULT_FEATURE_WEIGHTS
from backend.app.core.errors import EchoException

logger = logging.getLogger(__name__)


class LeakageError(EchoException):
    """Raised when an analogue candidate violates temporal precedence rules."""
    def __init__(self, message: str):
        super().__init__(message=message, code="TEMPORAL_LEAKAGE", status_code=500)


def compute_weighted_distance(
    query_vector: np.ndarray,
    candidate_matrix: np.ndarray,
    weights: np.ndarray,
    valid_mask: np.ndarray,
) -> np.ndarray:
    """Compute weighted Euclidean distance across normalized feature dimensions.
    
    Handles partial missing features per row by renormalizing active weights.
    
    Args:
        query_vector: 1D array of shape (D,)
        candidate_matrix: 2D array of shape (N, D)
        weights: 1D array of shape (D,)
        valid_mask: 2D boolean array of shape (N, D) indicating non-NaN features
        
    Returns:
        1D array of shape (N,) with weighted Euclidean distances.
    """
    # Diff: (N, D)
    diff = candidate_matrix - query_vector
    squared_diff = diff ** 2

    # Apply valid mask (zero out missing dimensions)
    effective_squared_diff = np.where(valid_mask, squared_diff, 0.0)
    effective_weights = np.where(valid_mask, weights, 0.0)

    # Sum of weights for each candidate row
    weight_sum = np.sum(effective_weights, axis=1)
    # Prevent division by zero
    weight_sum = np.where(weight_sum > 0, weight_sum, 1e-9)

    weighted_squared_sum = np.sum(effective_squared_diff * effective_weights, axis=1)
    distance = np.sqrt(weighted_squared_sum / weight_sum)

    # If all features were missing for a row, set distance to infinity
    all_missing = np.sum(valid_mask, axis=1) == 0
    distance[all_missing] = np.inf

    return distance


def distance_to_similarity(distance: np.ndarray) -> np.ndarray:
    """Deterministic monotonic conversion from distance to similarity score in [0.0, 1.0].
    
    Identical patterns (distance == 0) yield similarity == 1.0.
    """
    return 1.0 / (1.0 + distance)


def deoverlap_candidates(
    candidates: List[Dict[str, Any]],
    deoverlap_window_bars: int = 5,
) -> List[Dict[str, Any]]:
    """Group and prune temporally adjacent matches from the same instrument.
    
    Applies greedy non-maximum suppression:
    1. Sort candidates by similarity_score descending.
    2. Maintain accepted independent candidates.
    3. Any candidate within `deoverlap_window_bars` of an accepted match from the
       same instrument is marked as non-independent (is_independent = False).
    """
    if not candidates:
        return []

    # Sort strictly by similarity descending
    sorted_candidates = sorted(candidates, key=lambda c: c["similarity_score"], reverse=True)

    accepted: List[Dict[str, Any]] = []
    # Map instrument_id -> list of accepted bar indices
    accepted_by_inst: Dict[int, List[int]] = {}

    for cand in sorted_candidates:
        inst_id = cand["instrument_id"]
        bar_idx = cand["bar_index"]

        if inst_id not in accepted_by_inst:
            accepted_by_inst[inst_id] = []

        is_overlapping = False
        for acc_bar in accepted_by_inst[inst_id]:
            if abs(bar_idx - acc_bar) < deoverlap_window_bars:
                is_overlapping = True
                break

        if not is_overlapping:
            cand["is_independent"] = True
            cand["overlap_cluster_size"] = 1
            accepted_by_inst[inst_id].append(bar_idx)
        else:
            cand["is_independent"] = False

        accepted.append(cand)

    return accepted


def verify_temporal_precedence(candidate_ts: datetime, query_ts: datetime) -> None:
    """Strict assertion that candidate observation ended before query timestamp."""
    if candidate_ts >= query_ts:
        raise LeakageError(
            f"Temporal leakage detected: Candidate timestamp ({candidate_ts.isoformat()}) "
            f"is not strictly before query timestamp ({query_ts.isoformat()})"
        )
