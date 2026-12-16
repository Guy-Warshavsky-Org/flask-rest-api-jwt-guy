def test_health_endpoint_reports_database_status(client):
    response = client.get("/health/")
    assert response.status_code == 200

    data = response.get_json()
    assert data["status"] == "healthy"
    assert data["database"] == "healthy"

