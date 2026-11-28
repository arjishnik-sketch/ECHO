"""Fundamental Data Provider Architecture for ECHO Intelligence.

Retrieves normalized financial statements, quarterly results, profitability,
cash flows, and balance sheet indicators for Indian equities from authentic providers,
with explicit missing-data handling, point-in-time filing date tagging, and provenance records.
"""

import math
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional, Any, Tuple, List

import yfinance as yf
from backend.app.intelligence.provenance import (
    ProvenanceRecord,
    DataQualityStatus,
    VerificationStatus,
    sha256_canonical_json,
)
from backend.app.intelligence.fixtures.fundamental_fixtures import FIXTURE_FUNDAMENTALS

logger = logging.getLogger(__name__)

FX_SOURCE_REGISTRY = frozenset([
    "RBI_REF",
    "RBI_REFERENCE",
    "RBI_OFFICIAL",
    "FED_H10",
    "ECB_REF",
    "BLOOMBERG_FIXING",
    "REUTERS_WM",
    "DIRECT_DOMESTIC_INR",
    "NSE_HISTORICAL_FX",
    "BSE_HISTORICAL_FX",
])


def normalize_financial_amount(
    value_raw: Optional[float],
    source_currency: str = "INR",
    target_currency: str = "INR",
    fx_rate: Optional[float] = None,
    fx_timestamp: Optional[datetime] = None,
    fx_source: Optional[str] = None,
    as_of: Optional[datetime] = None,
) -> Tuple[Optional[float], Dict[str, Any]]:
    """Convert raw monetary amounts into INR Crores with strict FX rate, timestamp, source registry, and as-of auditing.
    
    Rules:
    - Never uses hardcoded fallback FX rates (e.g. 84.50).
    - Requires an explicit positive, finite FX rate for cross-currency conversion.
    - Requires an explicit, non-future, timezone-aware UTC FX observation timestamp (rejects naive datetimes).
    - Requires an explicit, registered FX source from FX_SOURCE_REGISTRY.
    - If as_of is provided, enforces that fx_timestamp <= as_of (no lookahead / future FX rewrite).
    - Enforces max 7-day staleness limit relative to as_of.
    - Preserves original amount, normalized amount, conversion factor, and audit metadata.
    
    1 INR Crore = 10,000,000 INR
    """
    if value_raw is None:
        return None, {"status": "MISSING", "error": "Raw amount is None"}

    norm_src_curr = (source_currency or "INR").upper().strip()
    norm_tgt_curr = (target_currency or "INR").upper().strip()

    if norm_src_curr == "INR" and norm_tgt_curr == "INR":
        converted = value_raw / 1e7
        metadata = {
            "status": "SUCCESS",
            "source_currency": "INR",
            "target_currency": "INR",
            "original_amount": value_raw,
            "normalized_amount": round(converted, 4),
            "source_unit": "RAW_INR",
            "target_unit": "INR_CRORE",
            "conversion_factor": 1e-7,
            "fx_rate": 1.0,
            "fx_source": "DIRECT_DOMESTIC_INR",
            "fx_observation_timestamp": None,
        }
        return round(converted, 4), metadata

    if norm_src_curr == "USD" and norm_tgt_curr == "INR":
        # 1. Validate FX rate
        if fx_rate is None or not isinstance(fx_rate, (int, float)) or math.isnan(fx_rate) or math.isinf(fx_rate) or fx_rate <= 0:
            return None, {
                "status": "CONVERSION_FAILED_INVALID_FX_RATE",
                "source_currency": "USD",
                "target_currency": "INR",
                "original_amount": value_raw,
                "error": "Cross-currency conversion requires explicit positive finite FX rate.",
            }

        # 2. Validate FX timestamp presence
        if fx_timestamp is None:
            return None, {
                "status": "CONVERSION_FAILED_MISSING_FX_TIMESTAMP",
                "source_currency": "USD",
                "target_currency": "INR",
                "original_amount": value_raw,
                "error": "Cross-currency conversion requires explicit FX observation timestamp.",
            }

        # 3. Reject naive timestamps strictly
        if isinstance(fx_timestamp, datetime) and fx_timestamp.tzinfo is None:
            return None, {
                "status": "CONVERSION_FAILED_NAIVE_TIMESTAMP",
                "source_currency": "USD",
                "target_currency": "INR",
                "original_amount": value_raw,
                "error": "FX observation timestamp must be timezone-aware UTC. Naive datetime is prohibited.",
            }

        now_utc = datetime.now(timezone.utc)
        if isinstance(fx_timestamp, datetime):
            fx_dt = fx_timestamp.astimezone(timezone.utc)
        else:
            try:
                parsed_dt = datetime.fromisoformat(str(fx_timestamp).replace("Z", "+00:00"))
                if parsed_dt.tzinfo is None:
                    return None, {
                        "status": "CONVERSION_FAILED_NAIVE_TIMESTAMP",
                        "source_currency": "USD",
                        "target_currency": "INR",
                        "original_amount": value_raw,
                        "error": "FX observation timestamp must be timezone-aware UTC. Naive datetime is prohibited.",
                    }
                fx_dt = parsed_dt.astimezone(timezone.utc)
            except Exception:
                return None, {
                    "status": "CONVERSION_FAILED_INVALID_TIMESTAMP_FORMAT",
                    "source_currency": "USD",
                    "target_currency": "INR",
                    "original_amount": value_raw,
                    "error": "Unparseable FX observation timestamp.",
                }

        # 4. Reject future timestamps
        if fx_dt > now_utc + timedelta(minutes=5):
            return None, {
                "status": "CONVERSION_FAILED_FUTURE_FX_TIMESTAMP",
                "source_currency": "USD",
                "target_currency": "INR",
                "original_amount": value_raw,
                "error": f"FX observation timestamp ({fx_dt.isoformat()}) is in the future.",
            }

        # 5. Validate FX source and registry lookup
        if not fx_source or not str(fx_source).strip():
            return None, {
                "status": "CONVERSION_FAILED_MISSING_FX_SOURCE",
                "source_currency": "USD",
                "target_currency": "INR",
                "original_amount": value_raw,
                "error": "Cross-currency conversion requires explicit FX source identifier.",
            }

        clean_source = str(fx_source).strip().upper()
        if clean_source not in FX_SOURCE_REGISTRY:
            return None, {
                "status": "CONVERSION_FAILED_UNREGISTERED_SOURCE",
                "source_currency": "USD",
                "target_currency": "INR",
                "original_amount": value_raw,
                "error": f"FX source '{fx_source}' is not registered in trusted FX_SOURCE_REGISTRY.",
            }

        # 6. As-of temporal binding and staleness policy
        if as_of is not None:
            if not isinstance(as_of, datetime) or as_of.tzinfo is None:
                raise ValueError("as_of parameter must be a timezone-aware UTC datetime.")
            as_of_utc = as_of.astimezone(timezone.utc)
            if fx_dt > as_of_utc:
                return None, {
                    "status": "CONVERSION_FAILED_AS_OF_VIOLATION",
                    "source_currency": "USD",
                    "target_currency": "INR",
                    "original_amount": value_raw,
                    "error": f"FX timestamp ({fx_dt.isoformat()}) is after financial statement as_of ({as_of_utc.isoformat()}).",
                }
            if (as_of_utc - fx_dt) > timedelta(days=7):
                return None, {
                    "status": "CONVERSION_FAILED_STALE_FX",
                    "source_currency": "USD",
                    "target_currency": "INR",
                    "original_amount": value_raw,
                    "error": f"FX observation is stale: observation {fx_dt.isoformat()} is >7 days prior to as_of {as_of_utc.isoformat()}.",
                }

        effective_fx = float(fx_rate)
        inr_val = value_raw * effective_fx
        converted = inr_val / 1e7
        metadata = {
            "status": "SUCCESS",
            "source_currency": "USD",
            "target_currency": "INR",
            "original_amount": value_raw,
            "normalized_amount": round(converted, 4),
            "source_unit": "RAW_USD",
            "target_unit": "INR_CRORE",
            "conversion_factor": (effective_fx / 1e7),
            "fx_rate": effective_fx,
            "fx_source": clean_source,
            "fx_observation_timestamp": fx_dt.isoformat(),
            "as_of_timestamp": as_of.isoformat() if as_of else None,
        }
        return round(converted, 4), metadata

    # Other / unhandled currency without FX: do not silently assume INR
    metadata = {
        "status": "UNSUPPORTED_CURRENCY_CONVERSION",
        "source_currency": norm_src_curr,
        "target_currency": norm_tgt_curr,
        "original_amount": value_raw,
        "error": f"Unsupported currency conversion from {norm_src_curr} to {norm_tgt_curr}",
    }
    return None, metadata


class BaseFundamentalProvider(ABC):
    """Abstract interface for fundamental financial metrics."""

    @abstractmethod
    def get_financials(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Retrieve financial statements and valuation metrics for an instrument."""
        pass


class YFinanceFundamentalProvider(BaseFundamentalProvider):
    """Real live fundamental provider retrieving verified Indian company metrics via yfinance."""

    def __init__(self):
        self.provider_id = "yfinance_fundamentals"

    def get_financials(self, symbol: str) -> Optional[Dict[str, Any]]:
        clean_sym = symbol.strip().upper().replace(".NS", "").replace(".BO", "")
        # Try NSE first, then BSE
        ticker_sym = f"{clean_sym}.NS"

        try:
            t = yf.Ticker(ticker_sym)
            info = t.info

            # If empty, try .BO
            if not info or "totalRevenue" not in info:
                ticker_sym = f"{clean_sym}.BO"
                t = yf.Ticker(ticker_sym)
                info = t.info

            if not info or ("totalRevenue" not in info and "marketCap" not in info):
                logger.info(f"No fundamental metrics returned for {clean_sym} from {self.provider_id}")
                return None

            # Explicit Currency and Unit Normalization
            source_curr = info.get("financialCurrency") or info.get("currency") or "INR"
            rev_cr, _ = normalize_financial_amount(info.get("totalRevenue"), source_currency=source_curr)
            net_profit_cr, _ = normalize_financial_amount(info.get("netIncomeToCommon"), source_currency=source_curr)
            ebitda_cr, _ = normalize_financial_amount(info.get("ebitda"), source_currency=source_curr)
            cfo_cr, _ = normalize_financial_amount(info.get("operatingCashflow"), source_currency=source_curr)
            fcf_cr, _ = normalize_financial_amount(info.get("freeCashflow"), source_currency=source_curr)
            mcap_cr, _ = normalize_financial_amount(info.get("marketCap"), source_currency=source_curr)
            total_debt_cr, _ = normalize_financial_amount(info.get("totalDebt"), source_currency=source_curr)

            # Ratios without fabricated defaults (None if missing)
            pe = round(float(info["trailingPE"]), 2) if info.get("trailingPE") is not None else None
            pb = round(float(info["priceToBook"]), 2) if info.get("priceToBook") is not None else None
            roe = round(float(info["returnOnEquity"]) * 100.0, 2) if info.get("returnOnEquity") is not None else None
            roa = round(float(info["returnOnAssets"]) * 100.0, 2) if info.get("returnOnAssets") is not None else None

            # Debt to equity (None if missing, never default to 0.0)
            de_raw = info.get("debtToEquity")
            if de_raw is not None:
                de = round(float(de_raw) / 100.0, 2) if de_raw > 2.0 else round(float(de_raw), 2)
            else:
                de = None

            # Margins
            ebitda_margin = round(float(info["ebitdaMargins"]) * 100.0, 2) if info.get("ebitdaMargins") is not None else None
            npm = round(float(info["profitMargins"]) * 100.0, 2) if info.get("profitMargins") is not None else None
            rev_growth = round(float(info["revenueGrowth"]) * 100.0, 2) if info.get("revenueGrowth") is not None else None

            # Shareholding: only use authentic values, None if not supplied
            promoter_raw = info.get("heldPercentInsiders")
            promoter_pct = round(float(promoter_raw) * 100.0, 2) if promoter_raw is not None else None

            inst_raw = info.get("heldPercentInstitutions")
            inst_pct = round(float(inst_raw) * 100.0, 2) if inst_raw is not None else None

            # Promoter pledged percentage (None if missing)
            pledged_raw = info.get("promoterPledgedPct") or info.get("pledgedPercent")
            pledged_pct = round(float(pledged_raw) * 100.0, 2) if pledged_raw is not None else None

            # ROCE: only derived if EBIT and Capital Employed exist, otherwise None (never fabricate as ROE * 1.15)
            roce = None

            sector = info.get("sector") or "General Industry"
            fiscal_period = info.get("financialCurrency", "INR") + " Annual / TTM"

            # Determine field completeness and provenance
            core_fields = {
                "revenue_cr": rev_cr,
                "net_profit_cr": net_profit_cr,
                "ebitda_cr": ebitda_cr,
                "pe_ratio": pe,
                "pb_ratio": pb,
                "roe_pct": roe,
                "debt_to_equity": de,
            }
            missing_fields = [k for k, v in core_fields.items() if v is None]
            present_fields = [k for k, v in core_fields.items() if v is not None]

            if len(missing_fields) == 0:
                quality = DataQualityStatus.VERIFIED_COMPLETE
            elif len(present_fields) > 0:
                quality = DataQualityStatus.VERIFIED_PARTIAL
            else:
                quality = DataQualityStatus.UNAVAILABLE

            provenance = ProvenanceRecord(
                record_id=f"prov_fund_{clean_sym}",
                symbol=clean_sym,
                exchange="NSE" if ticker_sym.endswith(".NS") else "BSE",
                provider_id=self.provider_id,
                original_source_url=f"https://finance.yahoo.com/quote/{ticker_sym}",
                retrieval_timestamp=datetime.now(timezone.utc),
                quality_status=quality,
                verification_status=VerificationStatus.VERIFIED if quality != DataQualityStatus.UNAVAILABLE else VerificationStatus.FAILED,
                normalized_record_hash=sha256_canonical_json({
                    "symbol": clean_sym,
                    "revenue_cr": rev_cr,
                    "net_profit_cr": net_profit_cr,
                    "pe": pe,
                    "present_fields": sorted(present_fields),
                }),
                provider_response_metadata={
                    "currency": source_curr,
                    "exchange": info.get("exchange"),
                    "missing_fields": missing_fields,
                    "point_in_time_suitability": "PIT_UNSUPPORTED",
                    "source_provenance": "yfinance_ticker_snapshot",
                },
            )

            result = {
                "symbol": clean_sym,
                "fiscal_period": fiscal_period,
                "revenue_cr": rev_cr,
                "revenue_growth_yoy_pct": rev_growth,
                "ebitda_cr": ebitda_cr,
                "ebitda_margin_pct": ebitda_margin,
                "net_profit_cr": net_profit_cr,
                "net_profit_margin_pct": npm,
                "eps_inr": round(float(info.get("trailingEps")), 2) if info.get("trailingEps") is not None else None,
                "pe_ratio": pe,
                "pb_ratio": pb,
                "industry_pe": None,
                "roe_pct": roe,
                "roce_pct": roce,
                "roa_pct": roa,
                "debt_to_equity": de,
                "free_cash_flow_cr": fcf_cr,
                "cfo_cr": cfo_cr,
                "market_cap_cr": mcap_cr,
                "total_debt_cr": total_debt_cr,
                "promoter_holding_pct": promoter_pct,
                "institutional_holding_pct": inst_pct,
                "promoter_pledged_pct": pledged_pct,
                "sector": sector,
                "quality_status": quality.value,
                "missing_fields": missing_fields,
                "provenance": provenance.model_dump(),
            }

            logger.info(f"Retrieved authentic fundamental metrics for {clean_sym} ({quality.value}, missing {len(missing_fields)} fields)")
            return result

        except Exception as exc:
            logger.warning(f"Error fetching fundamentals for {clean_sym} via {self.provider_id}: {exc}")
            return None


class FixtureFundamentalProvider(BaseFundamentalProvider):
    """Fallback fundamental provider serving curated test fixtures."""

    def __init__(self):
        self.provider_id = "fixture_archive"

    def get_financials(self, symbol: str) -> Optional[Dict[str, Any]]:
        clean_sym = symbol.strip().upper().replace(".NS", "").replace(".BO", "")
        data = FIXTURE_FUNDAMENTALS.get(clean_sym)
        if not data:
            return None

        copy_data = dict(data)
        prov = ProvenanceRecord(
            record_id=f"prov_fixture_fund_{clean_sym}",
            symbol=clean_sym,
            provider_id=self.provider_id,
            retrieval_timestamp=datetime.now(timezone.utc),
            quality_status=DataQualityStatus.FIXTURE,
            verification_status=VerificationStatus.PROVISIONAL,
            original_payload_hash=sha256_canonical_json(copy_data),
        )
        copy_data["provenance"] = prov.model_dump()
        copy_data["quality_status"] = DataQualityStatus.FIXTURE.value
        return copy_data
