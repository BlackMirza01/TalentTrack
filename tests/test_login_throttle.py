def test_repeated_bad_logins_are_throttled(client):
    form = {"username": "nobody@talent.local", "password": "wrong"}
    for _ in range(5):
        assert client.post("/api/auth/login", data=form).status_code == 401
    blocked = client.post("/api/auth/login", data=form)
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
