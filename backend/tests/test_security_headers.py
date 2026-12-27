from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)  # no lifespan: these requests never reach the database


def test_mcp_401_carries_security_headers_and_hsts_only_on_https():
    plain = client.post("/mcp", json={})
    assert plain.status_code == 401 and plain.headers["x-content-type-options"] == "nosniff"
    assert "strict-transport-security" not in plain.headers
    secure = client.post("/mcp", json={}, headers={"X-Forwarded-Proto": "https"})
    assert secure.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"


def test_unknown_asset_gets_the_json_error_shape():
    response = client.get("/assets/does-not-exist.js")
    assert response.status_code == 404 and response.json()["error"]["code"] == "NOT_FOUND"
