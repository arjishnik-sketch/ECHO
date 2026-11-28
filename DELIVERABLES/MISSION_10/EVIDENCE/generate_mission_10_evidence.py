"""
Generate sample outputs and evidence for Mission 10.
"""
import sys
import os
import json
from pathlib import Path

# Add project root and backend directory to sys.path
root_dir = Path(r"D:\AI\Projects\ECHO")
backend_dir = root_dir / "backend"
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(backend_dir))

from backend.app.db.session import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.intelligence.mode_a_discovery import ModeADiscoveryEngine
from backend.app.intelligence.mode_b_deep import ModeBDeepIntelligenceEngine
from backend.app.main import app

evidence_dir = Path(r"D:\AI\Projects\ECHO\DELIVERABLES\MISSION_10\EVIDENCE")
evidence_dir.mkdir(parents=True, exist_ok=True)

db = SessionLocal()
try:
    print("Executing Mode A Discovery Engine...")
    mode_a = ModeADiscoveryEngine()
    discovery_res = mode_a.discover_opportunities(db=db, exchange="NSE", min_candles=50)
    with open(evidence_dir / "mode_a_sample_discovery.json", "w", encoding="utf-8") as f:
        f.write(discovery_res.model_dump_json(indent=2))
    print(f"Mode A dumped successfully: {len(discovery_res.top_ranked)} top opportunities, total scanned={discovery_res.total_instruments_scanned}.")

    print("Executing Mode B Deep Intelligence Engine...")
    mode_b = ModeBDeepIntelligenceEngine()
    inst = db.query(Instrument).first()
    if inst:
        deep_res = mode_b.conduct_deep_investigation(db=db, instrument=inst)
        with open(evidence_dir / "mode_b_sample_deep_intelligence.json", "w", encoding="utf-8") as f:
            f.write(deep_res.model_dump_json(indent=2))
        print(f"Mode B dumped successfully for instrument {deep_res.symbol}: Conviction={deep_res.composite_conviction}, Direction={deep_res.overall_directional_bias}.")

    print("Dumping FastAPI Endpoint Inventory...")
    routes = []
    for route in app.routes:
        if hasattr(route, "methods"):
            routes.append({
                "path": route.path,
                "name": route.name,
                "methods": sorted(list(route.methods)),
                "summary": getattr(route, "summary", "") or getattr(route, "description", "")
            })
    with open(evidence_dir / "backend_endpoints_inventory.json", "w", encoding="utf-8") as f:
        json.dump(routes, f, indent=2)
    print(f"FastAPI endpoints dumped successfully: {len(routes)} routes.")

finally:
    db.close()
