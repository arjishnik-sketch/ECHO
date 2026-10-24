"""Integration tests for Analogue Engine API endpoints."""

def test_get_instrument_analysis_endpoint(client):
    """Test GET /api/v1/instruments/{id}/analysis returns valid feature vector."""
    inst_res = client.get("/api/v1/instruments?query=RELIANCE")
    assert inst_res.status_code == 200
    items = inst_res.json()["items"]
    assert len(items) > 0
    reliance_id = items[0]["id"]

    res = client.get(f"/api/v1/instruments/{reliance_id}/analysis?timeframe=1d")
    assert res.status_code == 200
    data = res.json()

    assert data["instrument_id"] == reliance_id
    assert data["symbol"] == "RELIANCE"
    assert "query_timestamp" in data
    assert "close_price" in data
    assert "features" in data

    features = data["features"]
    assert "ret_1" in features
    assert "rel_volume" in features
    assert "volatility" in features
    assert "body_ratio" in features
    assert "dist_sma20" in features
    assert "atr_norm_range" in features


def test_get_instrument_analogues_endpoint(client):
    """Test GET /api/v1/instruments/{id}/analogues returns matching candidates and outcomes."""
    inst_res = client.get("/api/v1/instruments?query=RELIANCE")
    reliance_id = inst_res.json()["items"][0]["id"]

    res = client.get(
        f"/api/v1/instruments/{reliance_id}/analogues"
        f"?timeframe=1d&min_similarity=0.3&top_k=10&horizons=1,5,10"
    )
    assert res.status_code == 200
    data = res.json()

    assert data["query_instrument_id"] == reliance_id
    assert "total_candidates_evaluated" in data
    assert "raw_matches_count" in data
    assert "independent_matches_count" in data
    assert "matches" in data
    assert isinstance(data["matches"], list)

    if data["matches"]:
        match = data["matches"][0]
        assert "similarity_score" in match
        assert match["similarity_score"] >= 0.3
        assert "is_independent" in match
        assert "forward_returns" in match


def test_get_instrument_forecast_endpoint(client):
    """Test GET /api/v1/instruments/{id}/forecast returns empirical distributions and disclaimer."""
    inst_res = client.get("/api/v1/instruments?query=RELIANCE")
    reliance_id = inst_res.json()["items"][0]["id"]

    res = client.get(
        f"/api/v1/instruments/{reliance_id}/forecast"
        f"?timeframe=1d&min_similarity=0.3&top_k=10&horizons=1,5,10"
    )
    assert res.status_code == 200
    data = res.json()

    assert data["query_instrument_id"] == reliance_id
    assert "horizons" in data
    assert "regulatory_disclaimer" in data
    # Regulatory disclaimer must clearly emphasize that historical frequencies are descriptive
    assert "descriptive" in data["regulatory_disclaimer"].lower()

    # Check horizon 5 stats
    if "5" in data["horizons"]:
        h5 = data["horizons"]["5"]
        assert "sample_size" in h5
        assert "positive_outcome_fraction" in h5
        assert "quantiles" in h5


def test_get_stored_analogue_run_by_id(client):
    """Test GET /api/v1/analogues/{run_id} returns persisted search run."""
    inst_res = client.get("/api/v1/instruments?query=RELIANCE")
    reliance_id = inst_res.json()["items"][0]["id"]

    # Trigger a forecast search which persists the run
    forecast_res = client.get(f"/api/v1/instruments/{reliance_id}/forecast?timeframe=1d")
    assert forecast_res.status_code == 200

    # Retrieve from DB directly to get its UUID
    from backend.app.models.analogue import AnalogueRun
    from backend.app.db.session import SessionLocal

    with SessionLocal() as db:
        latest_run = db.query(AnalogueRun).filter(AnalogueRun.instrument_id == reliance_id).order_by(AnalogueRun.created_at.desc()).first()
        assert latest_run is not None
        run_id = latest_run.id

    res = client.get(f"/api/v1/analogues/{run_id}")
    assert res.status_code == 200
    run_data = res.json()
    assert run_data["id"] == run_id
    assert run_data["instrument_id"] == reliance_id
    assert "data" in run_data


def test_invalid_parameter_horizons_returns_400(client):
    """Test invalid horizons query parameter triggers 400."""
    res = client.get("/api/v1/instruments/1/analogues?horizons=invalid,xyz")
    assert res.status_code == 400
    data = res.json()
    assert data["error"]["code"] == "INVALID_PARAMETER"


def test_unknown_analogue_run_returns_404(client):
    """Test non-existent analogue run ID returns 404."""
    res = client.get("/api/v1/analogues/non-existent-uuid")
    assert res.status_code == 404
    data = res.json()
    assert data["error"]["code"] == "RESOURCE_NOT_FOUND"
