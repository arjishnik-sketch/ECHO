"""Test instruments API endpoints."""

def test_list_instruments(client):
    response = client.get("/api/v1/instruments")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] > 0
    assert len(data["items"]) > 0

    first = data["items"][0]
    assert "id" in first
    assert "symbol" in first
    assert "exchange_code" in first
    assert "provider_ticker" in first


def test_filter_instruments_by_market(client):
    response = client.get("/api/v1/instruments?market=NSE")
    assert response.status_code == 200
    data = response.json()
    for item in data["items"]:
        assert item["exchange_code"] == "NSE"


def test_get_instrument_by_id(client):
    list_res = client.get("/api/v1/instruments?limit=1")
    first_id = list_res.json()["items"][0]["id"]

    response = client.get(f"/api/v1/instruments/{first_id}")
    assert response.status_code == 200
    assert response.json()["id"] == first_id


def test_get_unknown_instrument_returns_404(client):
    response = client.get("/api/v1/instruments/999999")
    assert response.status_code == 404
    error = response.json()
    assert "error" in error
    assert error["error"]["code"] == "RESOURCE_NOT_FOUND"
