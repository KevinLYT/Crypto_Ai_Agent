def test_dashboard_assets_and_api_docs(client):
    response = client.get("/")
    assert "Wallet overview" in response.text
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    for path in ("/static/style.css", "/static/dashboard.js", "/static/mark.svg", "/docs"):
        assert client.get(path).status_code == 200
    schema = client.get("/openapi.json").json()
    assert "/analyze-wallet" in schema["paths"]
    assert "/agent/analyze-wallet" in schema["paths"]
