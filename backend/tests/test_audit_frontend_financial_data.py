"""Unit and adversarial regression tests for backend/scripts/audit_frontend_financial_data.py.

Verifies that the audit script strictly flags:
1. Instrument ID modulo arithmetic / multiplication for prices
2. Math.random() market price / candle generators
3. Fixed static VaR multipliers
4. Defaulting feedStatus to "CONNECTED"
5. Missing HYPOTHETICAL DEMONSTRATION disclosure on portfolio positions
6. Verifies clean production components pass without false positives.
"""

import os
import tempfile
import pytest
from backend.scripts.audit_frontend_financial_data import audit_component, discover_source_files


def test_audit_detects_instrument_id_arithmetic():
    with tempfile.NamedTemporaryFile("w", suffix=".tsx", delete=False) as f:
        f.write('const price = inst.id * 123.45 % 3000;\n')
        tmp_name = f.name
    try:
        violations = audit_component(tmp_name)
        assert len(violations) > 0
        assert any("modulo arithmetic" in v["rule"].lower() or "price proxy" in v["rule"].lower() for v in violations)
    finally:
        os.unlink(tmp_name)


def test_audit_detects_random_price_generator():
    with tempfile.NamedTemporaryFile("w", suffix=".tsx", delete=False) as f:
        f.write('const syntheticPrice = 100 + Math.random() * 500;\n')
        tmp_name = f.name
    try:
        violations = audit_component(tmp_name)
        assert len(violations) > 0
        assert any("random number generator" in v["rule"].lower() for v in violations)
    finally:
        os.unlink(tmp_name)


def test_audit_detects_static_var_multiplier():
    with tempfile.NamedTemporaryFile("w", suffix=".tsx", delete=False) as f:
        f.write('const portfolioVaR = totalValue * 0.0165;\n')
        tmp_name = f.name
    try:
        violations = audit_component(tmp_name)
        assert len(violations) > 0
        assert any("arbitrary fixed multiplier" in v["rule"].lower() for v in violations)
    finally:
        os.unlink(tmp_name)


def test_audit_detects_false_connected_feed_status():
    with tempfile.NamedTemporaryFile("w", suffix=".tsx", delete=False) as f:
        f.write('const status = feedStatus || "CONNECTED";\n')
        tmp_name = f.name
    try:
        violations = audit_component(tmp_name)
        assert len(violations) > 0
        assert any("defaulting missing feedstatus to connected" in v["rule"].lower() for v in violations)
    finally:
        os.unlink(tmp_name)


def test_audit_detects_unlabeled_portfolio_page():
    with tempfile.NamedTemporaryFile("w", suffix="page.tsx", delete=False) as f:
        # File name contains 'portfolio' and ends with page.tsx
        f.write('const positions = [{ symbol: "RELIANCE", shares: 100 }];\n')
        tmp_name = f.name
    
    # We rename to simulate portfolio/page.tsx
    portfolio_tmp = os.path.join(tempfile.gettempdir(), "portfolio_test_page.tsx")
    os.rename(tmp_name, portfolio_tmp)
    try:
        violations = audit_component(portfolio_tmp)
        assert len(violations) > 0
        assert any("unlabeled portfolio positions" in v["rule"].lower() for v in violations)
    finally:
        if os.path.exists(portfolio_tmp):
            os.unlink(portfolio_tmp)


def test_audit_passes_on_clean_component():
    with tempfile.NamedTemporaryFile("w", suffix=".tsx", delete=False) as f:
        f.write('''
"use client";
import React from "react";
export const CleanComponent = ({ price, feedStatus }: { price: number | null; feedStatus?: string }) => {
  const currentStatus = feedStatus || "UNAVAILABLE";
  return <div>{price !== null ? price.toFixed(2) : "N/A"} [{currentStatus}]</div>;
};
''')
        tmp_name = f.name
    try:
        violations = audit_component(tmp_name)
        assert len(violations) == 0
    finally:
        os.unlink(tmp_name)
