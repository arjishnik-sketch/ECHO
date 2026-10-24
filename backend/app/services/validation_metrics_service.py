"""Validation metrics calculation, uncertainty intervals, baseline comparisons, and engine benchmarking."""

import math
import logging
from typing import Dict, List, Optional, Tuple, Any
from sqlalchemy.orm import Session
from sqlalchemy import func
import numpy as np

from backend.app.models.prediction_ledger import PredictionRecord
from backend.app.schemas.prediction_ledger import (
    ValidationMetricsSummary,
    ScoreBucketMetrics,
    EngineVersionComparison,
)
from backend.app.analogue.outcomes import compute_wilson_confidence_interval

logger = logging.getLogger(__name__)


def compute_validation_metrics(
    db: Session,
    horizon: Optional[str] = None,
    exchange: Optional[str] = None,
    engine_version: Optional[str] = None,
) -> ValidationMetricsSummary:
    """Compute prospective validation metrics with rigorous uncertainty intervals and baseline comparisons."""
    q = db.query(PredictionRecord)
    if horizon:
        q = q.filter(PredictionRecord.forecast_horizon == horizon)
    if exchange:
        q = q.filter(PredictionRecord.exchange_code == exchange.upper())
    if engine_version:
        q = q.filter(PredictionRecord.prediction_engine_version == engine_version)

    records = q.all()

    total = len(records)
    pending_count = sum(1 for r in records if r.status == "PENDING")
    evaluated_count = sum(1 for r in records if r.status == "EVALUATED")
    expired_count = sum(1 for r in records if r.status == "EXPIRED")
    failed_count = sum(1 for r in records if r.status == "FAILED")
    insufficient_count = sum(1 for r in records if r.directional_forecast == "insufficient_evidence")

    # Directional sample (evaluated records with definitive True/False outcome)
    eval_with_dir = [r for r in records if r.status == "EVALUATED" and r.is_direction_correct is not None]
    sample_size = len(eval_with_dir)

    dir_accuracy = None
    dir_ci = None
    if sample_size > 0:
        correct_count = sum(1 for r in eval_with_dir if r.is_direction_correct is True)
        dir_accuracy = round(correct_count / sample_size, 4)
        dir_ci = compute_wilson_confidence_interval(correct_count, sample_size)

    # Statistical Significance / Sample Size Flag
    status_label = "PILOT / INSUFFICIENT SAMPLE" if sample_size < 30 else "CONFIRMED SAMPLE"

    # Numeric Forecast Errors (MAE & RMSE)
    abs_errors = [float(r.absolute_error) for r in records if r.absolute_error is not None]
    sq_errors = [float(r.squared_error) for r in records if r.squared_error is not None]

    mae = round(float(np.mean(abs_errors)), 6) if abs_errors else None
    rmse = round(float(np.sqrt(np.mean(sq_errors))), 6) if sq_errors else None

    # Baseline Comparisons
    # 1. Majority class baseline in realized outcomes
    majority_class_acc = None
    realized_dirs = [r.realized_direction for r in records if r.status == "EVALUATED" and r.realized_direction]
    if realized_dirs:
        counts = {d: realized_dirs.count(d) for d in set(realized_dirs)}
        majority_count = max(counts.values()) if counts else 0
        majority_class_acc = round(majority_count / len(realized_dirs), 4)

    # Accuracy by Horizon
    accuracy_by_hz: Dict[str, Optional[float]] = {}
    for hz in ["15m", "1h", "1d"]:
        hz_records = [r for r in eval_with_dir if r.forecast_horizon == hz]
        if hz_records:
            hz_correct = sum(1 for r in hz_records if r.is_direction_correct is True)
            accuracy_by_hz[hz] = round(hz_correct / len(hz_records), 4)
        else:
            accuracy_by_hz[hz] = None

    # Score Bucket Breakdown
    buckets = [
        ("[0, 40)", 0.0, 40.0),
        ("[40, 60)", 40.0, 60.0),
        ("[60, 80)", 60.0, 80.0),
        ("[80, 100]", 80.0, 100.01),
    ]
    bucket_results: List[ScoreBucketMetrics] = []
    for label, low, high in buckets:
        b_records = [
            r for r in eval_with_dir
            if r.composite_score is not None and low <= float(r.composite_score) < high
        ]
        b_size = len(b_records)
        if b_size > 0:
            b_correct = sum(1 for r in b_records if r.is_direction_correct is True)
            b_acc = round(b_correct / b_size, 4)
            b_ci = compute_wilson_confidence_interval(b_correct, b_size)
        else:
            b_acc = None
            b_ci = None

        bucket_results.append(
            ScoreBucketMetrics(
                bucket_range=label,
                total_evaluated=b_size,
                correct_count=b_correct if b_size > 0 else 0,
                directional_accuracy=b_acc,
                wilson_ci_95=b_ci,
            )
        )

    # Performance by Market
    perf_by_mkt: Dict[str, Dict[str, Any]] = {}
    markets = set(r.exchange_code for r in records if r.exchange_code)
    for m in sorted(markets):
        m_eval = [r for r in eval_with_dir if r.exchange_code == m]
        m_size = len(m_eval)
        m_acc = None
        if m_size > 0:
            m_correct = sum(1 for r in m_eval if r.is_direction_correct is True)
            m_acc = round(m_correct / m_size, 4)
        perf_by_mkt[m] = {
            "total": sum(1 for r in records if r.exchange_code == m),
            "evaluated": m_size,
            "accuracy": m_acc,
        }

    return ValidationMetricsSummary(
        total_predictions=total,
        evaluated_count=evaluated_count,
        pending_count=pending_count,
        expired_count=expired_count,
        insufficient_data_count=insufficient_count,
        failed_count=failed_count,
        sample_size=sample_size,
        directional_accuracy=dir_accuracy,
        directional_accuracy_ci_95=dir_ci,
        status_label=status_label,
        mean_absolute_error=mae,
        root_mean_squared_error=rmse,
        is_calibrated_probability=False,
        baseline_random_accuracy=0.50,
        baseline_majority_class_accuracy=majority_class_acc,
        accuracy_by_horizon=accuracy_by_hz,
        score_bucket_breakdown=bucket_results,
        performance_by_market=perf_by_mkt,
    )


def compare_engine_versions(db: Session) -> List[EngineVersionComparison]:
    """Retrieve comparative empirical accuracy and error distributions across engine versions."""
    versions_query = (
        db.query(PredictionRecord.prediction_engine_version)
        .distinct()
        .all()
    )
    versions = [v[0] for v in versions_query if v[0]]

    comparisons: List[EngineVersionComparison] = []
    for ver in sorted(versions):
        recs = db.query(PredictionRecord).filter(PredictionRecord.prediction_engine_version == ver).all()
        total = len(recs)
        evaluated = sum(1 for r in recs if r.status == "EVALUATED")

        eval_with_dir = [r for r in recs if r.status == "EVALUATED" and r.is_direction_correct is not None]
        n_sample = len(eval_with_dir)

        acc = None
        ci = None
        if n_sample > 0:
            correct = sum(1 for r in eval_with_dir if r.is_direction_correct is True)
            acc = round(correct / n_sample, 4)
            ci = compute_wilson_confidence_interval(correct, n_sample)

        abs_errs = [float(r.absolute_error) for r in recs if r.absolute_error is not None]
        sq_errs = [float(r.squared_error) for r in recs if r.squared_error is not None]

        mae = round(float(np.mean(abs_errs)), 6) if abs_errs else None
        rmse = round(float(np.sqrt(np.mean(sq_errs))), 6) if sq_errs else None

        status = "PILOT / INSUFFICIENT SAMPLE" if n_sample < 30 else "CONFIRMED SAMPLE"

        comparisons.append(
            EngineVersionComparison(
                version_name=ver,
                total_predictions=total,
                evaluated_count=evaluated,
                sample_size=n_sample,
                directional_accuracy=acc,
                wilson_ci_95=ci,
                mean_absolute_error=mae,
                root_mean_squared_error=rmse,
                status_label=status,
            )
        )

    return comparisons
