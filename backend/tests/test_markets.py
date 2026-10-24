"""Test markets API endpoints."""

def test_list_markets(client):
    response = client.get("/api/v1/markets")
    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "items" in data
    assert data["total"] >= 4

    exchange_codes = [m["code"] for m in data["items"]]
    assert "NSE" in exchange_codes
    assert "BSE" in exchange_codes
    assert "NASDAQ" in exchange_codes
    assert "NYSE" in exchange_codes
