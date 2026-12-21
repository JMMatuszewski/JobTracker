def test_post_without_required_header(api_client):
    # Remove the default header configured by our fixture.
    api_client.headers.pop("X-JobTracker")

    response = api_client.post(
        "/api/v1/auth/register",
        json={},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == ("Browser requests must use the frontend")


def test_post_with_browser_origin(api_client):
    response = api_client.post(
        "/api/v1/auth/register",
        json={},
        headers={"Origin": "http://example.com"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == ("Browser requests must use the frontend")
