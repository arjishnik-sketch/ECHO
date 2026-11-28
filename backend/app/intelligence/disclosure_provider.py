"""Corporate Disclosure Provider Architecture for ECHO Intelligence.

Ingests real regulatory filings and corporate announcements from NSE and BSE,
computes raw byte-level SHA-256 hashes for cryptographic tamper evidence,
extracts normalized event metadata, and manages safe blocked-dependency fallbacks.
"""

import os
import hashlib
import json
import logging
import socket
import ipaddress
import urllib.request
import urllib.error
import urllib.parse
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum
from zoneinfo import ZoneInfo
from typing import Dict, List, Optional, Any, Tuple

from backend.app.intelligence.provenance import (
    ProvenanceRecord,
    DataQualityStatus,
    VerificationStatus,
    sha256_bytes,
    sha256_canonical_json,
)
from backend.app.intelligence.fixtures.disclosure_fixtures import FIXTURE_DISCLOSURES

logger = logging.getLogger(__name__)

IST_TZ = ZoneInfo("Asia/Kolkata")

ALLOWED_DISCLOSURE_DOMAINS = frozenset([
    "www.nseindia.com",
    "nsearchives.nseindia.com",
    "nseindia.com",
    "api.bseindia.com",
    "www.bseindia.com",
    "bseindia.com",
    "archives.bseindia.com",
    "corporate.bseindia.com",
])

MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB


def is_ip_blocked(ip_str: str) -> bool:
    """Return True if an IP is private, loopback, link-local, reserved, or multicast."""
    try:
        ip = ipaddress.ip_address(ip_str)
        return (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        )
    except Exception:
        return True


def validate_and_resolve_url(doc_url: str) -> Tuple[bool, str, Optional[str]]:
    """Validate doc_url against trusted exchange domains and block private/SSRF destination IPs."""
    if not doc_url or not isinstance(doc_url, str):
        return False, "URL is missing or not a string", None

    try:
        parsed = urllib.parse.urlparse(doc_url.strip())
    except Exception as exc:
        return False, f"Malformed URL: {exc}", None

    if parsed.scheme not in ("https", "http"):
        return False, f"Unsupported URL scheme: '{parsed.scheme}'. Only HTTPS/HTTP permitted.", None

    env = (os.getenv("ECHO_ENV") or os.getenv("ENVIRONMENT") or "").strip().lower()
    if env == "production" and parsed.scheme != "https":
        return False, "Production environment strictly requires HTTPS for disclosure downloads.", None

    hostname = (parsed.hostname or "").lower()
    if not hostname:
        return False, "URL missing hostname", None

    is_allowed = (
        hostname in ALLOWED_DISCLOSURE_DOMAINS
        or hostname.endswith(".nseindia.com")
        or hostname.endswith(".bseindia.com")
    )
    if not is_allowed:
        return False, f"Domain '{hostname}' is not in allowed NSE/BSE trusted domains.", None

    try:
        addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        for item in addr_info:
            ip_str = item[4][0]
            if is_ip_blocked(ip_str):
                return False, f"SSRF blocked: Hostname '{hostname}' resolved to private/reserved IP {ip_str}.", None
    except Exception as exc:
        return False, f"DNS resolution failed for '{hostname}': {exc}", None

    return True, "URL and IP validated successfully.", hostname


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Custom redirect handler strictly validating redirect destinations against SSRF and HTTPS downgrades."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed_orig = urllib.parse.urlparse(req.get_full_url())
        parsed_new = urllib.parse.urlparse(newurl)
        if parsed_orig.scheme == "https" and parsed_new.scheme == "http":
            raise urllib.error.HTTPError(
                newurl, code, f"SSRF security violation: redirect downgrade from HTTPS to HTTP is prohibited: {newurl}", headers, fp
            )

        is_valid, reason, _ = validate_and_resolve_url(newurl)
        if not is_valid:
            raise urllib.error.HTTPError(
                newurl, code, f"SSRF security violation: redirect target '{newurl}' rejected: {reason}", headers, fp
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class ProviderFetchStatus(str, Enum):
    SUCCESS_WITH_RECORDS = "SUCCESS_WITH_RECORDS"
    SUCCESS_EMPTY = "SUCCESS_EMPTY"
    BLOCKED_EXTERNAL_DEPENDENCY = "BLOCKED_EXTERNAL_DEPENDENCY"
    RATE_LIMITED = "RATE_LIMITED"
    AUTH_REQUIRED = "AUTH_REQUIRED"
    NETWORK_ERROR = "NETWORK_ERROR"
    SCHEMA_ERROR = "SCHEMA_ERROR"
    PARSE_ERROR = "PARSE_ERROR"


class DisclosureVerificationState(str, Enum):
    ORIGINAL_DOCUMENT_VERIFIED = "ORIGINAL_DOCUMENT_VERIFIED"
    LISTING_RECORD_VERIFIED = "LISTING_RECORD_VERIFIED"
    ORIGINAL_DOCUMENT_UNAVAILABLE = "ORIGINAL_DOCUMENT_UNAVAILABLE"
    PROVENANCE_PARTIAL = "PROVENANCE_PARTIAL"
    PROVENANCE_UNVERIFIED = "PROVENANCE_UNVERIFIED"
    BLOCKED_EXTERNAL_DEPENDENCY = "BLOCKED_EXTERNAL_DEPENDENCY"
    HASH_MISMATCH = "HASH_MISMATCH"


def download_and_verify_document(
    doc_url: Optional[str],
    timeout_seconds: int = 5,
) -> Tuple[Optional[str], DisclosureVerificationState, int]:
    """Retrieve original announcement document bytes, compute SHA-256 hash, and verify document integrity.
    
    Enforces SSRF prevention, trusted domain allowlisting, size limits, and timeout controls.
    """
    if not doc_url or not isinstance(doc_url, str) or not doc_url.strip():
        return None, DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE, 0

    is_valid, reason, hostname = validate_and_resolve_url(doc_url)
    if not is_valid:
        logger.warning(f"Disclosure URL rejected: {reason}")
        return None, DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE, 0

    req = urllib.request.Request(
        doc_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://www.nseindia.com/" if (hostname and "nse" in hostname) else "https://www.bseindia.com/",
        }
    )

    opener = urllib.request.build_opener(SafeRedirectHandler())

    try:
        with opener.open(req, timeout=timeout_seconds) as resp:
            chunks = []
            total_bytes = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_DOCUMENT_BYTES:
                    return None, DisclosureVerificationState.PROVENANCE_PARTIAL, total_bytes
                chunks.append(chunk)

            content = b"".join(chunks)
            if len(content) == 0:
                return None, DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE, 0

            # Verify magic bytes for document type integrity
            url_path = urllib.parse.urlparse(doc_url).path.lower()
            if url_path.endswith(".pdf"):
                if not content.startswith(b"%PDF"):
                    logger.warning("Downloaded document magic bytes mismatch: expected PDF '%PDF' header.")
                    return None, DisclosureVerificationState.PROVENANCE_UNVERIFIED, len(content)
            elif url_path.endswith(".xml"):
                if not (content.startswith(b"<?xml") or content.strip().startswith(b"<")):
                    logger.warning("Downloaded document magic bytes mismatch: expected XML header.")
                    return None, DisclosureVerificationState.PROVENANCE_UNVERIFIED, len(content)

            doc_hash = hashlib.sha256(content).hexdigest()
            return doc_hash, DisclosureVerificationState.ORIGINAL_DOCUMENT_VERIFIED, len(content)

    except urllib.error.HTTPError as exc:
        return None, DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE, 0
    except Exception as exc:
        return None, DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE, 0


def calculate_disclosure_materiality(category: str) -> float:
    """Dynamic materiality score based on regulatory classification."""
    scores = {
        "FINANCIAL_RESULTS": 0.90,
        "MANAGEMENT_GUIDANCE": 0.80,
        "PROMOTER_PLEDGE": 0.85,
        "INSIDER_TRANSACTION": 0.75,
        "DIVIDEND": 0.70,
        "BOARD_MEETING": 0.55,
        "UNCLASSIFIED": 0.40,
    }
    return scores.get(category, 0.40)


def calculate_extraction_confidence(item: Dict[str, Any]) -> float:
    """Dynamic extraction confidence based on source document artifacts."""
    conf = 0.70
    if item.get("attFilePath") or item.get("ATTACHMENTNAME"):
        conf += 0.15
    desc = item.get("desc") or item.get("attchmntText") or item.get("NEWSSUB") or ""
    if len(desc) > 50:
        conf += 0.10
    return min(0.98, conf)


class BaseDisclosureProvider(ABC):
    """Abstract interface for corporate disclosures."""

    @abstractmethod
    def fetch_disclosures(self, symbol: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieve corporate announcements for an instrument symbol."""
        pass


class NSECorporateAnnouncementsProvider(BaseDisclosureProvider):
    """Real live corporate disclosure provider querying the official NSE Corporate Announcements API."""

    def __init__(self, timeout_seconds: int = 6):
        self.timeout_seconds = timeout_seconds
        self.provider_id = "nse_corporate_announcements"
        self.base_url = "https://www.nseindia.com/api/corporate-announcements?index=equities"

    def fetch_disclosures(self, symbol: str, limit: int = 20) -> List[Dict[str, Any]]:
        clean_sym = symbol.strip().upper().replace(".NS", "").replace(".BO", "")

        req = urllib.request.Request(
            self.base_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Referer": "https://www.nseindia.com/",
                "Accept": "application/json, text/plain, */*",
            },
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw_bytes = resp.read()
                raw_hash = sha256_bytes(raw_bytes)
                data = json.loads(raw_bytes)

                if not isinstance(data, list):
                    return []

                # Filter for matching symbol if given, or return general list if general request
                matching_items = []
                for item in data:
                    item_sym = str(item.get("symbol", "")).upper()
                    if clean_sym == "ALL" or item_sym == clean_sym:
                        matching_items.append(item)

                results: List[Dict[str, Any]] = []
                for item in matching_items[:limit]:
                    desc = item.get("desc") or item.get("attchmntText") or "Corporate Announcement"
                    headline = item.get("sm_name") or f"{clean_sym} Announcement"
                    an_dt_str = item.get("an_dt") or item.get("sort_date") or item.get("dt")

                    pub_dt_utc = None
                    if an_dt_str:
                        for fmt in ("%d-%b-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                            try:
                                # NSE times are broadcast in Indian Standard Time (Asia/Kolkata)
                                pub_dt_ist = datetime.strptime(an_dt_str, fmt).replace(tzinfo=IST_TZ)
                                pub_dt_utc = pub_dt_ist.astimezone(timezone.utc)
                                break
                            except Exception:
                                pass
                    if not pub_dt_utc:
                        pub_dt_utc = None

                    raw_att = item.get("attFilePath")
                    doc_url = raw_att.strip() if (raw_att and isinstance(raw_att, str) and raw_att.strip()) else None
                    has_document = doc_url is not None
                    unique_key = f"{clean_sym}_{an_dt_str}_{desc[:30]}"
                    item_id = hashlib.sha256(unique_key.encode("utf-8")).hexdigest()[:16]

                    # Distinct hash types: listing item hash, listing response hash, original document hash
                    listing_item_hash = sha256_canonical_json(item)
                    listing_response_hash = raw_hash
                    original_document_hash = None  # None until original document bytes are downloaded and verified

                    # Classify category - unclassified if no regulatory pattern matches
                    desc_lower = desc.lower()
                    if "board meeting" in desc_lower:
                        cat = "BOARD_MEETING"
                    elif "financial result" in desc_lower or "quarter" in desc_lower:
                        cat = "FINANCIAL_RESULTS"
                    elif "dividend" in desc_lower:
                        cat = "DIVIDEND"
                    elif "pledge" in desc_lower or "encumbrance" in desc_lower:
                        cat = "PROMOTER_PLEDGE"
                    elif "insider" in desc_lower or "sast" in desc_lower or "pit" in desc_lower:
                        cat = "INSIDER_TRANSACTION"
                    elif "order" in desc_lower or "contract" in desc_lower or "bagging" in desc_lower:
                        cat = "MANAGEMENT_GUIDANCE"
                    else:
                        cat = "UNCLASSIFIED"

                    classification = "POSITIVE" if any(w in desc_lower for w in ["dividend", "bagging", "award", "profit"]) else ("NEGATIVE" if "resignation" in desc_lower or "loss" in desc_lower else "NEUTRAL")
                    materiality = calculate_disclosure_materiality(cat)
                    confidence = calculate_extraction_confidence(item)

                    if has_document and doc_url:
                        doc_hash, verif_state, doc_len = download_and_verify_document(
                            doc_url, timeout_seconds=self.timeout_seconds
                        )
                        doc_meta = {"byte_length": doc_len}
                        original_document_hash = doc_hash
                        doc_verified = (verif_state == DisclosureVerificationState.ORIGINAL_DOCUMENT_VERIFIED)
                    else:
                        doc_hash = None
                        verif_state = DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE
                        doc_meta = {"error": "No attachment URL present in listing"}
                        doc_verified = False
                        original_document_hash = None

                    prov_quality = DataQualityStatus.VERIFIED if doc_verified else DataQualityStatus.PARTIAL
                    prov_verif = VerificationStatus.VERIFIED if doc_verified else VerificationStatus.PROVISIONAL

                    # Provenance explicitly reflects document verification status
                    provenance = ProvenanceRecord(
                        record_id=f"prov_nse_disc_{item_id}",
                        symbol=clean_sym,
                        exchange="NSE",
                        provider_id=self.provider_id,
                        original_source_url=doc_url,
                        original_publication_timestamp=pub_dt_utc,
                        source_timestamp=pub_dt_utc,
                        retrieval_timestamp=datetime.now(timezone.utc),
                        quality_status=prov_quality,
                        verification_status=prov_verif,
                        original_payload_hash=listing_item_hash,
                        provider_response_metadata={
                            "http_status": resp.status,
                            "listing_item_hash": listing_item_hash,
                            "listing_response_hash": listing_response_hash,
                            "original_document_hash": original_document_hash,
                            "verification_state": verif_state.value,
                            "original_document_verified": doc_verified,
                            "document_verification_metadata": doc_meta,
                            "source_timezone": "Asia/Kolkata",
                            "source_timestamp_raw": an_dt_str,
                            "classifier_version": "RuleBasedDisclosureClassifier_v2.0",
                        },
                    )

                    results.append({
                        "id": f"nse_disc_{item_id}",
                        "symbol": clean_sym,
                        "category": cat,
                        "source": "NSE Corporate Announcements (Live API)",
                        "document_url": doc_url,
                        "document_status": "ORIGINAL_DOCUMENT_AVAILABLE" if has_document else "ORIGINAL_DOCUMENT_UNAVAILABLE",
                        "original_document_verified": doc_verified,
                        "verification_state": verif_state.value,
                        "listing_item_hash": listing_item_hash,
                        "listing_response_hash": listing_response_hash,
                        "original_document_hash": original_document_hash,
                        "headline": f"{headline}: {desc[:60]}",
                        "details": desc,
                        "published_at": pub_dt_utc.isoformat() if pub_dt_utc else None,
                        "event_timestamp": pub_dt_utc.isoformat() if pub_dt_utc else None,
                        "classification": classification,
                        "stated_facts": [desc[:120]],
                        "ai_interpretation": f"Official NSE regulatory announcement categorized as {cat}.",
                        "materiality_score": materiality,
                        "extraction_confidence": confidence,
                        "original_payload_hash": listing_item_hash,
                        "normalized_hash": sha256_canonical_json({"symbol": clean_sym, "desc": desc, "date": pub_dt_utc.isoformat() if pub_dt_utc else None}),
                        "provenance": provenance.model_dump(),
                    })

                logger.info(f"Fetched {len(results)} live NSE disclosures for {clean_sym}")
                return results

        except Exception as exc:
            logger.warning(f"Failed to fetch live NSE announcements for {clean_sym}: {exc}")
            return []


class BSECorporateAnnouncementsProvider(BaseDisclosureProvider):
    """BSE corporate disclosure adapter with documented security access constraints."""

    def __init__(self, timeout_seconds: int = 5):
        self.timeout_seconds = timeout_seconds
        self.provider_id = "bse_corporate_announcements"
        self.base_url = "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w?pageno=1&strCat=-1&strPrevDate=&strScrip=&strSearch=P&strToDate=&strType=C"

    def fetch_disclosures(self, symbol: str, limit: int = 20) -> List[Dict[str, Any]]:
        clean_sym = symbol.strip().upper().replace(".NS", "").replace(".BO", "")
        req = urllib.request.Request(
            self.base_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Referer": "https://www.bseindia.com/",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw_bytes = resp.read()
                raw_hash = sha256_bytes(raw_bytes)
                data = json.loads(raw_bytes)
                
                # Support both direct list and nested BSE {"Table": [...]} payload schemas
                if isinstance(data, dict):
                    items_list = data.get("Table") or data.get("Table1") or data.get("announcements") or []
                elif isinstance(data, list):
                    items_list = data
                else:
                    items_list = []

                results: List[Dict[str, Any]] = []
                for item in items_list[:limit]:
                    scrip_cd = str(item.get("SCRIP_CD", "")).upper()
                    long_name = str(item.get("SLONGNAME", "")).upper()
                    short_name = str(item.get("SHORT_NAME", "")).upper()
                    all_text = f"{scrip_cd} {long_name} {short_name} {str(item.get('HEADLINE', '')).upper()}"

                    if clean_sym != "ALL" and clean_sym not in all_text:
                        continue

                    headline = item.get("HEADLINE") or item.get("NEWSSUB") or f"BSE Announcement {clean_sym}"
                    desc = item.get("MORE") or item.get("NEWSSUB") or headline
                    dt_str = item.get("NEWS_DT") or item.get("DT_TM")

                    pub_dt_utc = None
                    if dt_str:
                        for fmt in ("%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
                            try:
                                pub_dt_ist = datetime.strptime(dt_str, fmt).replace(tzinfo=IST_TZ)
                                pub_dt_utc = pub_dt_ist.astimezone(timezone.utc)
                                break
                            except Exception:
                                pass
                    if not pub_dt_utc:
                        pub_dt_utc = None

                    item_id = hashlib.sha256(f"{clean_sym}_{dt_str}_{headline[:20]}".encode("utf-8")).hexdigest()[:16]
                    individual_hash = sha256_canonical_json(item)

                    desc_lower = f"{headline} {desc}".lower()
                    if "board meeting" in desc_lower:
                        cat = "BOARD_MEETING"
                    elif "financial result" in desc_lower or "quarter" in desc_lower:
                        cat = "FINANCIAL_RESULTS"
                    elif "dividend" in desc_lower:
                        cat = "DIVIDEND"
                    elif "pledge" in desc_lower:
                        cat = "PROMOTER_PLEDGE"
                    elif "insider" in desc_lower or "sast" in desc_lower or "pit" in desc_lower:
                        cat = "INSIDER_TRANSACTION"
                    elif "order" in desc_lower or "contract" in desc_lower or "bagging" in desc_lower:
                        cat = "MANAGEMENT_GUIDANCE"
                    else:
                        cat = "UNCLASSIFIED"

                    bse_att = item.get("ATTACHMENTNAME")
                    bse_doc_url = bse_att.strip() if (bse_att and isinstance(bse_att, str) and bse_att.strip() and not bse_att.endswith(".html")) else None

                    if bse_doc_url:
                        # Normalize relative BSE attachment URL to full official URL if needed
                        if not bse_doc_url.startswith("http"):
                            full_bse_url = f"https://www.bseindia.com/xml-data/corpfiling/AttachLive/{bse_doc_url}"
                        else:
                            full_bse_url = bse_doc_url
                        bse_doc_hash, bse_verif_state, bse_doc_len = download_and_verify_document(
                            full_bse_url, timeout_seconds=self.timeout_seconds
                        )
                        bse_doc_meta = {"byte_length": bse_doc_len}
                        bse_doc_verified = (bse_verif_state == DisclosureVerificationState.ORIGINAL_DOCUMENT_VERIFIED)
                    else:
                        full_bse_url = None
                        bse_doc_hash = None
                        bse_verif_state = DisclosureVerificationState.ORIGINAL_DOCUMENT_UNAVAILABLE
                        bse_doc_meta = {"error": "No attachment URL"}
                        bse_doc_verified = False

                    results.append({
                        "id": f"bse_disc_{item_id}",
                        "symbol": clean_sym,
                        "category": cat,
                        "source": "BSE Corporate Announcements (Live API)",
                        "document_url": full_bse_url,
                        "document_status": "ORIGINAL_DOCUMENT_AVAILABLE" if full_bse_url else "ORIGINAL_DOCUMENT_UNAVAILABLE",
                        "original_document_verified": bse_doc_verified,
                        "verification_state": bse_verif_state.value,
                        "listing_item_hash": individual_hash,
                        "listing_response_hash": raw_hash,
                        "original_document_hash": bse_doc_hash,
                        "headline": headline,
                        "details": desc,
                        "published_at": pub_dt_utc.isoformat() if pub_dt_utc else None,
                        "event_timestamp": pub_dt_utc.isoformat() if pub_dt_utc else None,
                        "classification": "NEUTRAL",
                        "stated_facts": [desc[:120]],
                        "ai_interpretation": "Official BSE regulatory disclosure.",
                        "materiality_score": calculate_disclosure_materiality(cat),
                        "extraction_confidence": calculate_extraction_confidence(item),
                        "original_payload_hash": individual_hash,
                        "normalized_hash": sha256_canonical_json({"symbol": clean_sym, "desc": desc, "date": pub_dt_utc.isoformat() if pub_dt_utc else "UNDATED"}),
                    })

                self.last_fetch_status = ProviderFetchStatus.SUCCESS_WITH_RECORDS if results else ProviderFetchStatus.SUCCESS_EMPTY
                logger.info(f"Retrieved and parsed {len(results)} announcements from BSE")
                return results

        except urllib.error.HTTPError as exc:
            if exc.code == 403:
                self.last_fetch_status = ProviderFetchStatus.BLOCKED_EXTERNAL_DEPENDENCY
            elif exc.code == 429:
                self.last_fetch_status = ProviderFetchStatus.RATE_LIMITED
            else:
                self.last_fetch_status = ProviderFetchStatus.NETWORK_ERROR
            logger.info(
                f"BSE India announcement API returned HTTP {exc.code} {exc.reason}. "
                f"Status recorded as {self.last_fetch_status.value}."
            )
            return []
        except Exception as exc:
            self.last_fetch_status = ProviderFetchStatus.NETWORK_ERROR
            logger.warning(f"BSE announcements fetch error for {clean_sym}: {exc}")
            return []


class FixtureDisclosureProvider(BaseDisclosureProvider):
    """Fallback provider serving curated disclosure fixtures for unit tests and demonstration."""

    def __init__(self):
        self.provider_id = "fixture_archive"

    def fetch_disclosures(self, symbol: str, limit: int = 20) -> List[Dict[str, Any]]:
        clean_sym = symbol.strip().upper().replace(".NS", "").replace(".BO", "")
        matched = [d for d in FIXTURE_DISCLOSURES if d["symbol"] == clean_sym]

        results = []
        for d in matched[:limit]:
            copy_d = dict(d)
            pub_str = copy_d["published_at"]
            try:
                pub_dt = datetime.fromisoformat(pub_str)
                if pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)
            except Exception:
                pub_dt = datetime.now(timezone.utc)

            prov = ProvenanceRecord(
                record_id=f"prov_fixture_{copy_d['id']}",
                symbol=clean_sym,
                provider_id=self.provider_id,
                original_source_url=copy_d.get("document_url"),
                original_publication_timestamp=pub_dt,
                retrieval_timestamp=datetime.now(timezone.utc),
                quality_status=DataQualityStatus.FIXTURE,
                verification_status=VerificationStatus.PROVISIONAL,
                original_payload_hash=sha256_canonical_json(copy_d),
            )
            copy_d["provenance"] = prov.model_dump()
            results.append(copy_d)

        return results


# Aliases for backward compatibility
BSECorporateDisclosureProvider = BSECorporateAnnouncementsProvider
NSECorporateDisclosureProvider = NSECorporateAnnouncementsProvider
