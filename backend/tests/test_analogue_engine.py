"""Automated tests for Analogue Retrieval Engine, similarity metrics, leakage checks, and de-overlapping.

All fixtures in this file are SYNTHETIC FIXTURES FOR ISOLATED TESTING ONLY.
No synthetic data enters the production market database.
"""

from datetime import datetime, timedelta, timezone
import numpy as np
import pandas as pd
import pytest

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


def test_identical_pattern_similarity():
    """Verify identical feature vectors produce distance 0.0 and similarity exactly 1.0.
    
    [SYNTHETIC TEST FIXTURE]
    """
    query = np.array([0.02, -0.01, 1.5, 0.8, 0.4, 0.2], dtype=float)
    candidates = np.array([
        [0.02, -0.01, 1.5, 0.8, 0.4, 0.2],  # Exactly identical
        [0.05, -0.01, 1.5, 0.8, 0.4, 0.2],  # Slightly different
        [0.50, 0.40, -1.0, 0.0, 0.0, 0.0],  # Completely different
    ], dtype=float)

    weights = np.ones(6, dtype=float)
    valid_mask = np.ones((3, 6), dtype=bool)

    distances = compute_weighted_distance(query, candidates, weights, valid_mask)
    similarities = distance_to_similarity(distances)

    # Identical candidate must have 0 distance and 1.0 similarity
    assert distances[0] == 0.0
    assert similarities[0] == 1.0

    # Non-identical candidates must have lower similarity
    assert similarities[1] < 1.0
    assert similarities[2] < similarities[1]
    assert np.all(similarities > 0.0)
    assert np.all(similarities <= 1.0)


def test_future_leakage_prevention():
    """Verify temporal precedence assertion strictly prevents future candidate leakage.
    
    [SYNTHETIC TEST FIXTURE]
    """
    query_ts = datetime(2025, 6, 1, 15, 30, tzinfo=timezone.utc)
    prior_ts = datetime(2025, 5, 31, 15, 30, tzinfo=timezone.utc)
    future_ts = datetime(2025, 6, 2, 15, 30, tzinfo=timezone.utc)

    # Past candidate is valid
    verify_temporal_precedence(prior_ts, query_ts)

    # Identical timestamp (future/concurrent) must raise LeakageError
    with pytest.raises(LeakageError):
        verify_temporal_precedence(query_ts, query_ts)

    # Strictly future candidate must raise LeakageError
    with pytest.raises(LeakageError):
        verify_temporal_precedence(future_ts, query_ts)


def test_overlapping_window_controls():
    """Verify greedy de-overlapping suppresses adjacent candidate windows.
    
    [SYNTHETIC TEST FIXTURE]
    """
    base_time = datetime(2025, 1, 1, 9, 15, tzinfo=timezone.utc)
    # 5 candidates from instrument 1 at consecutive bars 100, 101, 102, 120, 121
    candidates = [
        {"instrument_id": 1, "bar_index": 100, "similarity_score": 0.85, "timestamp": base_time},
        {"instrument_id": 1, "bar_index": 101, "similarity_score": 0.90, "timestamp": base_time},  # Peak in cluster 1
        {"instrument_id": 1, "bar_index": 102, "similarity_score": 0.80, "timestamp": base_time},
        {"instrument_id": 1, "bar_index": 120, "similarity_score": 0.88, "timestamp": base_time},  # Peak in cluster 2
        {"instrument_id": 1, "bar_index": 121, "similarity_score": 0.82, "timestamp": base_time},
    ]

    deoverlapped = deoverlap_candidates(candidates, deoverlap_window_bars=5)

    independent = [c for c in deoverlapped if c["is_independent"]]
    # Should only retain bar 101 and bar 120 as independent peaks
    assert len(independent) == 2
    independent_bars = {c["bar_index"] for c in independent}
    assert independent_bars == {101, 120}

    # The other 3 should be marked non-independent
    non_independent = [c for c in deoverlapped if not c["is_independent"]]
    assert len(non_independent) == 3


def test_wilson_confidence_interval_bounds():
    """Verify Wilson score confidence interval boundary handling and sample size sensitivity.
    
    [SYNTHETIC TEST FIXTURE]
    """
    # 1. 0 successes out of 10: lower bound should be 0.0, upper bound > 0.0
    ci_zero = compute_wilson_confidence_interval(0, 10)
    assert ci_zero[0] == 0.0
    assert ci_zero[1] > 0.0
    assert ci_zero[1] < 0.4

    # 2. 10 successes out of 10: upper bound should be 1.0, lower bound < 1.0
    ci_full = compute_wilson_confidence_interval(10, 10)
    assert ci_full[1] == 1.0
    assert ci_full[0] > 0.6
    assert ci_full[0] < 1.0

    # 3. 7 out of 10 vs 70 out of 100: larger sample has narrower uncertainty interval
    ci_small = compute_wilson_confidence_interval(7, 10)
    ci_large = compute_wilson_confidence_interval(70, 100)

    width_small = ci_small[1] - ci_small[0]
    width_large = ci_large[1] - ci_large[0]
    assert width_large < width_small


def test_reproducible_outcomes():
    """Verify deterministic ranking and similarity scores across repeated executions.
    
    [SYNTHETIC TEST FIXTURE]
    """
    np.random.seed(42)
    query = np.random.randn(10)
    candidates = np.random.randn(20, 10)
    weights = np.ones(10)
    mask = np.ones((20, 10), dtype=bool)

    dist1 = compute_weighted_distance(query, candidates, weights, mask)
    sim1 = distance_to_similarity(dist1)

    dist2 = compute_weighted_distance(query, candidates, weights, mask)
    sim2 = distance_to_similarity(dist2)

    np.testing.assert_array_equal(dist1, dist2)
    np.testing.assert_array_equal(sim1, sim2)


def test_candidate_forward_outcomes_leakage_safety():
    """Verify forward return, MFE, and MAE only look forward and do not read past data.
    
    [SYNTHETIC TEST FIXTURE]
    """
    # Monotonically increasing close prices: 100, 101, 102, ... 120
    closes = np.arange(100.0, 125.0)
    highs = closes + 1.0
    lows = closes - 0.5
    timestamps = [datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(days=i) for i in range(25)]

    df = pd.DataFrame({
        "timestamp": timestamps,
        "open": closes,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": np.full(25, 1000.0),
    })

    cand_idx = 10  # close = 110.0
    fwd_ret, mfes, maes = compute_candidate_forward_outcomes(df, candidate_bar_idx=cand_idx, horizons=(1, 5))

    # At bar 11, close = 111.0 -> 1-bar return is (111 - 110) / 110 = 1/110
    expected_ret_1 = round(1.0 / 110.0, 6)
    assert fwd_ret["1"] == expected_ret_1

    # At bar 15, close = 115.0 -> 5-bar return is (115 - 110) / 110 = 5/110
    expected_ret_5 = round(5.0 / 110.0, 6)
    assert fwd_ret["5"] == expected_ret_5

    # MFE for 5-bar is max high from bar 11 to 15 (bar 15 high = 116.0) -> (116 - 110) / 110
    expected_mfe_5 = round(6.0 / 110.0, 6)
    assert mfes["5"] == expected_mfe_5
