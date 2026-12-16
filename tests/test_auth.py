from datetime import timedelta
from typing import Dict

from flask_jwt_extended import create_access_token

from app import db
from app.models import User


def register_user(client, username: str = "user1", password: str = "password") -> None:
    response = client.post(
        "/user/register",
        json={"username": username, "password": password},
    )
    assert response.status_code == 201


def login_user(client, username: str = "user1", password: str = "password") -> Dict[str, str]:
    response = client.post(
        "/user/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert "access_token" in data
    assert "refresh_token" in data
    return data


def auth_header(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_and_login_returns_tokens(client):
    register_user(client)
    tokens = login_user(client)
    assert isinstance(tokens["access_token"], str)
    assert isinstance(tokens["refresh_token"], str)


def test_protected_endpoint_requires_token(client):
    response = client.get("/store/s")
    assert response.status_code == 401


def test_access_protected_endpoint_with_valid_token(client):
    register_user(client)
    tokens = login_user(client)

    response = client.post(
        "/store/",
        headers=auth_header(tokens["access_token"]),
        json={"name": "My Store"},
    )
    assert response.status_code == 201
    store = response.get_json()
    assert store["name"] == "My Store"


def test_logout_revokes_access_token(client):
    register_user(client)
    tokens = login_user(client)

    # Token works before logout
    create_resp = client.post(
        "/store/",
        headers=auth_header(tokens["access_token"]),
        json={"name": "Store before logout"},
    )
    assert create_resp.status_code == 201

    # Logout should revoke the token
    logout_resp = client.post(
        "/user/logout",
        headers=auth_header(tokens["access_token"]),
    )
    assert logout_resp.status_code == 200

    # Using the same token after logout should fail
    protected_resp = client.get(
        "/store/s",
        headers=auth_header(tokens["access_token"]),
    )
    assert protected_resp.status_code == 401


def test_refresh_uses_refresh_token_to_issue_new_access_token(client):
    register_user(client)
    tokens = login_user(client)

    refresh_resp = client.post(
        "/user/refresh",
        headers=auth_header(tokens["refresh_token"]),
    )
    assert refresh_resp.status_code == 200
    data = refresh_resp.get_json()
    assert "access_token" in data
    assert isinstance(data["access_token"], str)


def test_expired_access_token_returns_401(client, app):
    # Create a user and an already-expired access token.
    with app.app_context():
        user = User(username="expired-user")
        user.set_password("password")
        db.session.add(user)
        db.session.commit()

        expired_token = create_access_token(
            identity=str(user.id),
            expires_delta=timedelta(seconds=-1),
        )

    # Using the expired token against a protected endpoint should fail.
    response = client.get("/store/s", headers=auth_header(expired_token))
    assert response.status_code == 401
    data = response.get_json()
    assert "expired" in data.get("msg", "").lower()
