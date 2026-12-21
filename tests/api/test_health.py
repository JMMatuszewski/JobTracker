def test_health_status(api_client):
    response = api_client.get("/api/v1/health")

    assert response.status_code == 200


def test_health_response(api_client):
    response = api_client.get("/api/v1/health")
    data = response.json()

    assert response.status_code == 200
    assert data["status"] == "ok"
    assert data["application"] == "JobTracker"
    assert isinstance(data["version"], str)
    assert data["environment"] == "testing"


def test_health_response_headers(api_client):
    response = api_client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.headers["cache-control"] == "no-store"


def test_nonexistent_endpoint(api_client):
    response = api_client.get("/api/v1/nonexistent")

    assert response.status_code == 404
    assert response.json()["detail"] == "Not Found"
