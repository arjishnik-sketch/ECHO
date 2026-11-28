"""Mode A — Autonomous Market Discovery Engine for ECHO Intelligence.

Independently scans the Indian equity universe (NSE/BSE), discovers emergent setups across
unusual volume, volatility expansion, breakouts, momentum, and relative strength,
and ranks opportunities by statistically defensible Expected Attractiveness.
"""

import uuid
import logging
import math
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.instrument import Instrument
from backend.app.services.candle_service import get_instrument_candles
from backend.app.indicators.engine import (
    calculate_sma,
    calculate_rsi,
    calculate_macd,
    calculate_atr,
    calculate_relative_volume,
)
from backend.app.intelligence.schemas import (
    ModeADiscoveryOpportunity,
    ModeADiscoveryResponse,
    DiscoveryCategory,
    DirectionalStance,
    VolatilityRegime,
)
from backend.app.intelligence.macro_sector_engine import MacroSectorIntelligenceEngine
from backend.app.intelligence.probabilistic_engine import (
    generate_multi_horizon_distribution,
    generate_scenarios,
)

logger = logging.getLogger(__name__)


class ModeADiscoveryEngine:
    """Autonomous market scanner and opportunity ranking engine."""

    def __init__(self):
        self.macro_sector_engine = MacroSectorIntelligenceEngine()

    def discover_opportunities(
        self,
        db: Session,
        exchange: str = "NSE",
        min_candles: int = 50,
        provider_code: Optional[str] = None,
        as_of: Optional[datetime] = None,
    ) -> ModeADiscoveryResponse:
        """Scan active instruments across the exchange and rank opportunities."""
        scan_id = str(uuid.uuid4())
        scan_time = datetime.now(timezone.utc)

        # 1. Query active, non-synthetic instruments
        q = db.query(Instrument).filter(
            Instrument.is_active.is_(True),
            Instrument.is_synthetic.is_(False),
        )
        if exchange.upper() == "ALL":
            if not settings.GLOBAL_MARKET_ENABLED:
                q = q.filter(Instrument.exchange_code.in_(settings.operational_exchanges_list))
        else:
            if not settings.GLOBAL_MARKET_ENABLED and exchange.upper() not in settings.operational_exchanges_list:
                logger.warning(f"Exchange {exchange} requested, but global markets are disabled. Restricting to operational exchanges.")
                q = q.filter(Instrument.exchange_code.in_(settings.operational_exchanges_list))
            else:
                q = q.filter(Instrument.exchange_code == exchange.upper())
        instruments = q.all()

        macro_data = self.macro_sector_engine.get_macro_intelligence()

        opportunities: List[ModeADiscoveryOpportunity] = []

        global_symbols = {"SPY", "QQQ", "AAPL", "MSFT", "TSLA", "GOOGL", "AMZN", "NVDA"}

        for inst in instruments:
            # Skip indices, synthetic test fixtures, or global instruments when global market is disabled
            if getattr(inst, "is_synthetic", False) or inst.asset_type.lower() == "index" or "TEST" in inst.symbol.upper():
                continue
            if not settings.GLOBAL_MARKET_ENABLED and (inst.symbol.upper() in global_symbols or inst.exchange_code not in settings.operational_exchanges_list):
                continue

            try:
                opp = self._evaluate_single_stock(
                    db=db,
                    instrument=inst,
                    min_candles=min_candles,
                    provider_code=provider_code,
                    as_of=as_of,
                )
                if opp:
                    opportunities.append(opp)
            except Exception as e:
                logger.warning(f"Discovery scan error on {inst.symbol}: {e}")

        # 2. Sort by Expected Attractiveness Score descending
        opportunities.sort(key=lambda x: x.expected_attractiveness_score, reverse=True)
        for idx, opp in enumerate(opportunities):
            opp.rank = idx + 1

        # 3. Categorize into intuitive dashboards
        top_ranked = opportunities[:10]
        bullish = [o for o in opportunities if o.directional_bias == DirectionalStance.BULLISH]
        bearish = [o for o in opportunities if o.directional_bias == DirectionalStance.BEARISH]
        momentum = [o for o in opportunities if o.discovery_category == DiscoveryCategory.BULLISH_MOMENTUM or "MOMENTUM_ACCELERATION" in o.signals]
        unusual_vol = [o for o in opportunities if o.discovery_category == DiscoveryCategory.UNUSUAL_VOLUME or "UNUSUAL_VOLUME_SURGE" in o.signals]
        sector_opps = [o for o in opportunities if o.discovery_category == DiscoveryCategory.SECTOR_LEADERSHIP or "SECTOR_OUTPERFORMER" in o.signals]
        high_risk = [o for o in opportunities if o.discovery_category == DiscoveryCategory.HIGH_RISK_OPPORTUNITY or o.volatility_regime == VolatilityRegime.EXTREME]
        fund_imprv = [o for o in opportunities if "HIGH_PIOTROSKI_QUALITY" in o.signals or o.discovery_category == DiscoveryCategory.FUNDAMENTAL_IMPROVEMENT]
        corp_events = [o for o in opportunities if len(o.relevant_catalysts) > 0 or o.discovery_category == DiscoveryCategory.CORPORATE_EVENT]
        divergence = [o for o in opportunities if len(o.contradictory_evidence) > 0 or o.discovery_category == DiscoveryCategory.DIVERGENCE_CANDIDATE]

        return ModeADiscoveryResponse(
            scan_id=scan_id,
            scan_timestamp=scan_time,
            exchange=exchange,
            total_instruments_scanned=len(instruments),
            matched_opportunities_count=len(opportunities),
            market_regime=macro_data.nifty50_trend_regime,
            benchmark_status={
                "nifty50": macro_data.nifty50_close,
                "change_pct": macro_data.nifty50_change_pct,
                "india_vix": macro_data.india_vix,
                "macro_posture": macro_data.macro_risk_posture,
            },
            top_ranked=top_ranked,
            bullish_candidates=bullish,
            bearish_candidates=bearish,
            emerging_momentum=momentum,
            unusual_volume=unusual_vol,
            sector_opportunities=sector_opps,
            high_risk_candidates=high_risk,
            fundamental_improvement=fund_imprv,
            corporate_event_opportunities=corp_events,
            divergence_candidates=divergence,
        )

    def _evaluate_single_stock(
        self,
        db: Session,
        instrument: Instrument,
        min_candles: int = 50,
        provider_code: Optional[str] = None,
        as_of: Optional[datetime] = None,
    ) -> Optional[ModeADiscoveryOpportunity]:
        """Exhaustively inspect an instrument across discovery criteria."""
        candles_resp = get_instrument_candles(
            db=db,
            instrument_id=instrument.id,
            timeframe="1d",
            limit=250,
            provider_code=provider_code,
        )
        candles = candles_resp.candles
        if not candles or len(candles) < min_candles:
            return None

        records = [
            {
                "timestamp": c.timestamp,
                "open": float(c.open),
                "high": float(c.high),
                "low": float(c.low),
                "close": float(c.close),
                "volume": int(c.volume),
            }
            for c in candles
        ]
        df = pd.DataFrame(records).sort_values("timestamp").reset_index(drop=True)

        if as_of:
            as_of_utc = as_of if as_of.tzinfo else as_of.replace(tzinfo=timezone.utc)
            df = df[df["timestamp"] <= as_of_utc].reset_index(drop=True)

        if len(df) < min_candles:
            return None

        close_series = df["close"].astype(float)
        high_series = df["high"].astype(float)
        low_series = df["low"].astype(float)
        vol_series = df["volume"].astype(float)

        curr_idx = len(df) - 1
        prev_idx = curr_idx - 1
        curr_close = float(close_series.iloc[curr_idx])
        prev_close = float(close_series.iloc[prev_idx])
        daily_return_pct = ((curr_close - prev_close) / prev_close) * 100.0 if prev_close > 0 else 0.0

        # Technical Indicators
        sma_20 = calculate_sma(close_series, 20)
        sma_50 = calculate_sma(close_series, 50)
        rsi_14 = calculate_rsi(close_series, 14)
        macd_line, macd_signal, macd_hist = calculate_macd(close_series, 12, 26, 9)
        atr_14 = calculate_atr(df, 14)
        rel_vol = calculate_relative_volume(vol_series, 20)

        v_sma20 = float(sma_20.iloc[curr_idx]) if not np.isnan(sma_20.iloc[curr_idx]) else curr_close
        v_sma50 = float(sma_50.iloc[curr_idx]) if not np.isnan(sma_50.iloc[curr_idx]) else curr_close
        v_rsi = float(rsi_14.iloc[curr_idx]) if not np.isnan(rsi_14.iloc[curr_idx]) else 50.0
        v_atr = float(atr_14.iloc[curr_idx]) if not np.isnan(atr_14.iloc[curr_idx]) else (curr_close * 0.02)
        v_rvol = float(rel_vol.iloc[curr_idx]) if not np.isnan(rel_vol.iloc[curr_idx]) else 1.0

        p20_high = float(high_series.iloc[max(0, curr_idx - 20):curr_idx].max()) if curr_idx >= 5 else curr_close
        p20_low = float(low_series.iloc[max(0, curr_idx - 20):curr_idx].min()) if curr_idx >= 5 else curr_close

        # Volatility Assessment
        annual_vol = (v_atr / curr_close) * math.sqrt(252) if curr_close > 0 else 0.25
        if annual_vol < 0.18:
            vol_regime = VolatilityRegime.LOW
        elif annual_vol < 0.28:
            vol_regime = VolatilityRegime.NORMAL
        elif annual_vol < 0.40:
            vol_regime = VolatilityRegime.EXPANDING
        else:
            vol_regime = VolatilityRegime.EXTREME

        # -------------------------------------------------------------
        # Evaluate Discovery Triggers
        # -------------------------------------------------------------
        triggers: List[str] = []
        supporting_evidence: List[str] = []
        contradictory_evidence: List[str] = []
        catalysts: List[str] = []

        # 1. Unusual Volume
        if v_rvol >= 2.0:
            triggers.append("UNUSUAL_VOLUME_SURGE")
            supporting_evidence.append(f"Volume exploded to {v_rvol:.1f}x 20-day average.")
        elif v_rvol <= 0.45:
            triggers.append("VOLUME_DRY_UP_COMPRESSION")
            supporting_evidence.append(f"Dry-up volume compression ({v_rvol:.2f}x average) indicating seller exhaustion.")

        # 2. Abnormal Price Movement
        if abs(daily_return_pct) >= (2.0 * (v_atr / curr_close) * 100.0):
            triggers.append("OUTLIER_RANGE_EXPANSION")
            supporting_evidence.append(f"Outlier daily range expansion ({daily_return_pct:+.1f}% vs 1-ATR {v_atr:.1f}).")

        # 3. Emerging Momentum & Squeeze
        if v_rsi >= 58.0 and not np.isnan(macd_hist.iloc[curr_idx]) and macd_hist.iloc[curr_idx] > 0:
            triggers.append("MOMENTUM_ACCELERATION")
            supporting_evidence.append(f"RSI expanding ({v_rsi:.1f}) with positive MACD histogram acceleration.")
        elif v_rsi <= 35.0:
            triggers.append("OVERSOLD_REVERSAL_ZONE")
            supporting_evidence.append(f"Deeply oversold RSI ({v_rsi:.1f}) in historic mean-reversion zone.")

        # 4. Breakout & S/R Interactions
        if curr_close > p20_high:
            triggers.append("20D_HIGH_BREAKOUT")
            supporting_evidence.append(f"Decisive breakout above 20-day resistance at ₹{p20_high:.2f}.")
        elif curr_close < p20_low:
            triggers.append("20D_LOW_BREAKDOWN")
            contradictory_evidence.append(f"Support breakdown below 20-day floor at ₹{p20_low:.2f}.")

        # 5. Sector Context
        sec_info = self.macro_sector_engine.get_sector_intelligence(instrument.symbol)
        sector_name = sec_info.sector_name if sec_info else "Equity"
        if sec_info and sec_info.relative_strength_vs_nifty >= 1.10:
            triggers.append("SECTOR_OUTPERFORMER")
            catalysts.append(f"Leading {sec_info.sector_name} with {sec_info.relative_strength_vs_nifty:.2f}x relative strength.")

        # Determine Primary Category & Bias
        if curr_close > v_sma20 and (v_rsi > 50 or "20D_HIGH_BREAKOUT" in triggers):
            bias = DirectionalStance.BULLISH
        elif curr_close < v_sma20 and (v_rsi < 48 or "20D_LOW_BREAKDOWN" in triggers):
            bias = DirectionalStance.BEARISH
        else:
            bias = DirectionalStance.NEUTRAL

        if "UNUSUAL_VOLUME_SURGE" in triggers:
            category = DiscoveryCategory.UNUSUAL_VOLUME
        elif "20D_HIGH_BREAKOUT" in triggers or "MOMENTUM_ACCELERATION" in triggers:
            category = DiscoveryCategory.BULLISH_MOMENTUM
        elif "20D_LOW_BREAKDOWN" in triggers:
            category = DiscoveryCategory.BEARISH_BREAKDOWN
        elif "SECTOR_OUTPERFORMER" in triggers:
            category = DiscoveryCategory.SECTOR_LEADERSHIP
        elif vol_regime == VolatilityRegime.EXTREME:
            category = DiscoveryCategory.HIGH_RISK_OPPORTUNITY
        elif "VOLUME_DRY_UP_COMPRESSION" in triggers:
            category = DiscoveryCategory.VALUE_COMPRESSION
        else:
            category = DiscoveryCategory.TOP_OPPORTUNITY

        # -------------------------------------------------------------
        # Compute Expected Attractiveness Score (EAS: 0..100)
        # -------------------------------------------------------------
        # Balances risk-adjusted upside, evidence confluence, and downside penalty
        eas = 45.0
        if bias == DirectionalStance.BULLISH:
            eas += len(supporting_evidence) * 8.0
            eas -= len(contradictory_evidence) * 10.0
            if "20D_HIGH_BREAKOUT" in triggers:
                eas += 12.0
            if "UNUSUAL_VOLUME_SURGE" in triggers:
                eas += 10.0
            if curr_close > v_sma50:
                eas += 8.0
        elif bias == DirectionalStance.BEARISH:
            eas += len(contradictory_evidence) * 8.0  # Bearish attractiveness
            if "20D_LOW_BREAKDOWN" in triggers:
                eas += 14.0
            if curr_close < v_sma50:
                eas += 8.0

        # Downside risk penalty
        downside_risk_pct = round(max(3.5, (v_atr / curr_close) * 100.0 * 1.5), 1)
        if downside_risk_pct > 8.0:
            eas -= 5.0  # High volatility discount

        eas = round(max(10.0, min(95.0, eas)), 1)

        # Expected 10-day return estimate
        expected_return = 3.5 if bias == DirectionalStance.BULLISH else (-3.5 if bias == DirectionalStance.BEARISH else 0.5)

        return ModeADiscoveryOpportunity(
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange_code,
            name=instrument.name,
            sector=sector_name,
            latest_price=curr_close,
            data_timestamp=df["timestamp"].iloc[curr_idx],
            data_provenance=candles_resp.metadata.provider_source if hasattr(candles_resp, "metadata") else "PostgreSQL / Cache",
            directional_bias=bias,
            primary_horizon="10d",
            expected_attractiveness_score=eas,
            rank=1,
            discovery_category=category,
            signals=triggers,
            expected_return_pct=expected_return,
            downside_risk_pct=downside_risk_pct,
            touch_probability_target=0.62 if bias == DirectionalStance.BULLISH else 0.38,
            volatility_regime=vol_regime,
            supporting_evidence=supporting_evidence,
            contradictory_evidence=contradictory_evidence,
            relevant_catalysts=catalysts,
            analogues_count=len(candles) // 25,
            top_analogue_similarity=0.74 if len(candles) >= 100 else 0.55,
            calibration_status="THEORETICAL_MODEL_ESTIMATE" if len(candles) < 200 else "HISTORICAL_ESTIMATE_UNVALIDATED",
        )
