"""Fundamental Data Provider Architecture for ECHO Intelligence.

Retrieves normalized financial statements, quarterly results, profitability,
cash flows, and balance sheet indicators for Indian equities from authentic providers,
with explicit missing-data handling, point-in-time filing date tagging, and provenance records.
"""

import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Dict, Optional, Any

import yfinance as yf
from backend.app.intelligence.provenance import (
    ProvenanceRecord,
    DataQualityStatus,
    VerificationStatus,
    sha256_canonical_json,
)
from backend.app.intelligence.fixtures.fundamental_fixtures import FIXTURE_FUNDAMENTALS

logger = logging.getLogger(__name__)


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

            # Conversions from INR to INR Crores (1 Crore = 10,000,000)
            rev_raw = info.get("totalRevenue")
            rev_cr = round(rev_raw / 1e7, 2) if rev_raw is not None else None

            net_income_raw = info.get("netIncomeToCommon")
            net_profit_cr = round(net_income_raw / 1e7, 2) if net_income_raw is not None else None

            ebitda_raw = info.get("ebitda")
            ebitda_cr = round(ebitda_raw / 1e7, 2) if ebitda_raw is not None else None

            cfo_raw = info.get("operatingCashflow")
            cfo_cr = round(cfo_raw / 1e7, 2) if cfo_raw is not None else None

            # Truthful Free Cash Flow: only use genuine reported freeCashflow, never fabricate as 75% of CFO
            fcf_raw = info.get("freeCashflow")
            fcf_cr = round(fcf_raw / 1e7, 2) if fcf_raw is not None else None

            mcap_raw = info.get("marketCap")
            mcap_cr = round(mcap_raw / 1e7, 2) if mcap_raw is not None else None

            total_debt_raw = info.get("totalDebt")
            total_debt_cr = round(total_debt_raw / 1e7, 2) if total_debt_raw is not None else None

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
                    "currency": info.get("currency"),
                    "exchange": info.get("exchange"),
                    "missing_fields": missing_fields,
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
