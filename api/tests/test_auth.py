from __future__ import annotations

from conftest import signup


def test_first_run_status(client):
    response = client.get("/api/auth/status")
    assert response.status_code == 200
    assert response.json() == {"setup_required": True, "user": None}


def test_setup_creates_session_and_is_one_time(client):
    signup(client)
    status = client.get("/api/auth/status")
    assert status.json()["setup_required"] is False
    assert status.json()["user"]["email"] == "owner@example.com"

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["name"] == "Owner"

    again = client.post(
        "/api/auth/setup",
        json={"email": "other@example.com", "password": "correct-horse", "name": "Other"},
    )
    assert again.status_code == 403


def test_login_logout_and_invalid_credentials(client):
    signup(client)
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401

    bad = client.post(
        "/api/auth/login",
        json={"email": "owner@example.com", "password": "wrong-password"},
    )
    assert bad.status_code == 401

    good = client.post(
        "/api/auth/login",
        json={"email": "owner@example.com", "password": "correct-horse"},
    )
    assert good.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_protected_endpoints_require_auth(client):
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/stats").status_code == 401
    assert client.get("/api/exports/csv").status_code == 401


def test_cross_origin_mutation_is_rejected(auth_client):
    response = auth_client.post(
        "/api/documents",
        files={"file": ("x.pdf", b"%PDF-1.4", "application/pdf")},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
