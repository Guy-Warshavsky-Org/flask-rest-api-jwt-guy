import os
import uuid
from datetime import timedelta
from typing import Dict, Tuple

import pytest
import requests
from flask import Flask
from flask_jwt_extended import JWTManager, create_access_token


BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:5000")
HEALTH_URL = os.getenv("HEALTH_URL", f"{BASE_URL.rstrip('/')}/health/")
RUN_NS = f"ftrun_{uuid.uuid4().hex[:8]}"


def auth_header(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _unique_suffix() -> str:
    return uuid.uuid4().hex[:8]


def unique_username(label: str) -> str:
    return f"{RUN_NS}_{label}_{_unique_suffix()}"


def unique_name(label: str) -> str:
    return f"{RUN_NS}_{label}_{_unique_suffix()}"


def register_user(username: str, password: str) -> int:
    response = requests.post(
        f"{BASE_URL}/user/register",
        json={"username": username, "password": password},
        timeout=10,
    )
    assert response.status_code == 201
    body = response.json()
    return body["id"]


def login_user(username: str, password: str) -> Dict[str, str]:
    response = requests.post(
        f"{BASE_URL}/user/login",
        json={"username": username, "password": password},
        timeout=10,
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    return data


def register_and_login(label: str) -> Tuple[int, str, str]:
    username = unique_username(label)
    password = "password123!"
    user_id = register_user(username, password)
    tokens = login_user(username, password)
    return user_id, tokens["access_token"], tokens["refresh_token"]


def create_store(access_token: str, name: str) -> int:
    response = requests.post(
        f"{BASE_URL}/store/",
        headers=auth_header(access_token),
        json={"name": name},
        timeout=10,
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_item(access_token: str, store_id: int, name: str, price: float) -> int:
    response = requests.post(
        f"{BASE_URL}/item/",
        headers=auth_header(access_token),
        json={"name": name, "price": price, "store_id": store_id},
        timeout=10,
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_tag(access_token: str, store_id: int, name: str) -> int:
    response = requests.post(
        f"{BASE_URL}/tag/store/{store_id}",
        headers=auth_header(access_token),
        json={"name": name},
        timeout=10,
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_expired_access_token(identity: str = "1") -> str:
    """Create an already-expired access token compatible with the running app."""
    secret = os.environ.get("SECRET_KEY") or "your-secret-key-change-me"
    helper_app = Flask("jwt-helper")
    helper_app.config["JWT_SECRET_KEY"] = secret
    helper_app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(minutes=15)
    JWTManager(helper_app)

    with helper_app.app_context():
        # Negative expires_delta yields a token whose `exp` is already in the past.
        return create_access_token(identity=identity, expires_delta=timedelta(seconds=-1))


@pytest.fixture(autouse=True)
def health_check() -> None:
    """Confirm the app is reachable before every test."""
    response = requests.get(HEALTH_URL, timeout=5)
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "healthy"
    assert data.get("database") == "healthy"


def test_health_endpoint_reports_database_status_http() -> None:
    response = requests.get(HEALTH_URL, timeout=5)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "healthy"


def test_register_and_login_returns_tokens_http() -> None:
    username = unique_username("auth")
    password = "password123!"

    reg_resp = requests.post(
        f"{BASE_URL}/user/register",
        json={"username": username, "password": password},
        timeout=10,
    )
    assert reg_resp.status_code == 201

    login_resp = requests.post(
        f"{BASE_URL}/user/login",
        json={"username": username, "password": password},
        timeout=10,
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()
    assert isinstance(tokens.get("access_token"), str)
    assert isinstance(tokens.get("refresh_token"), str)


def test_protected_endpoint_requires_token_http() -> None:
    response = requests.get(f"{BASE_URL}/store/s", timeout=10)
    assert response.status_code == 401


def test_access_protected_endpoint_with_valid_token_http() -> None:
    user_id, access_token, _ = register_and_login("protected")

    response = requests.post(
        f"{BASE_URL}/store/",
        headers=auth_header(access_token),
        json={"name": unique_name("protected-store")},
        timeout=10,
    )
    assert response.status_code == 201
    store = response.json()
    assert store["name"].startswith(RUN_NS)

    # Best-effort cleanup; ignore failures to avoid masking core assertions.
    try:
        requests.delete(
            f"{BASE_URL}/user/{user_id}",
            headers=auth_header(access_token),
            timeout=10,
        )
    except Exception:
        pass


def test_logout_revokes_access_token_http() -> None:
    user_id, access_token, _ = register_and_login("logout")

    # Token works before logout.
    create_resp = requests.post(
        f"{BASE_URL}/store/",
        headers=auth_header(access_token),
        json={"name": unique_name("before-logout-store")},
        timeout=10,
    )
    assert create_resp.status_code == 201

    # Logout should revoke the token.
    logout_resp = requests.post(
        f"{BASE_URL}/user/logout",
        headers=auth_header(access_token),
        timeout=10,
    )
    assert logout_resp.status_code == 200

    # Using the same token after logout should fail.
    protected_resp = requests.get(
        f"{BASE_URL}/store/s",
        headers=auth_header(access_token),
        timeout=10,
    )
    assert protected_resp.status_code == 401

    # Cleanup: delete the user via a fresh login to get a valid token again.
    # This avoids relying on the revoked token.
    # Best-effort only; failures here must not hide earlier assertions.
    try:
        username = unique_username("logout-cleanup")
        password = "password123!"
        reg_resp = requests.post(
            f"{BASE_URL}/user/register",
            json={"username": username, "password": password},
            timeout=10,
        )
        if reg_resp.status_code == 201:
            tokens = login_user(username, password)
            cleanup_token = tokens["access_token"]
            requests.delete(
                f"{BASE_URL}/user/{user_id}",
                headers=auth_header(cleanup_token),
                timeout=10,
            )
    except Exception:
        pass


def test_refresh_uses_refresh_token_to_issue_new_access_token_http() -> None:
    user_id, access_token, refresh_token = register_and_login("refresh")

    refresh_resp = requests.post(
        f"{BASE_URL}/user/refresh",
        headers=auth_header(refresh_token),
        timeout=10,
    )
    assert refresh_resp.status_code == 200
    data = refresh_resp.json()
    assert isinstance(data.get("access_token"), str)

    # New access token should work on a protected endpoint.
    new_access = data["access_token"]
    stores_resp = requests.get(
        f"{BASE_URL}/store/s",
        headers=auth_header(new_access),
        timeout=10,
    )
    assert stores_resp.status_code in (200, 404)

    # Cleanup user via new access token where possible.
    try:
        requests.delete(
            f"{BASE_URL}/user/{user_id}",
            headers=auth_header(new_access),
            timeout=10,
        )
    except Exception:
        pass


def test_expired_access_token_returns_401_http() -> None:
    # Use an expired token that shares the same signing key as the running app.
    expired_token = create_expired_access_token(identity="1")

    response = requests.get(
        f"{BASE_URL}/store/s",
        headers=auth_header(expired_token),
        timeout=10,
    )
    assert response.status_code == 401
    data = response.json()
    assert "expired" in data.get("msg", "").lower()


def test_happy_path_crud_flow_http() -> None:
    # Register and log in.
    user_id, access_token, _ = register_and_login("crud-flow")
    headers = auth_header(access_token)

    # Create a store.
    store_name = unique_name("crud-store")
    store_resp = requests.post(
        f"{BASE_URL}/store/",
        headers=headers,
        json={"name": store_name},
        timeout=10,
    )
    assert store_resp.status_code == 201
    store = store_resp.json()
    store_id = store["id"]

    # Create an item in the store.
    item_resp = requests.post(
        f"{BASE_URL}/item/",
        headers=headers,
        json={
            "name": unique_name("crud-item"),
            "price": 19.99,
            "store_id": store_id,
        },
        timeout=10,
    )
    assert item_resp.status_code == 201
    item = item_resp.json()
    item_id = item["id"]

    # Create a tag for the store.
    tag_resp = requests.post(
        f"{BASE_URL}/tag/store/{store_id}",
        headers=headers,
        json={"name": unique_name("crud-tag")},
        timeout=10,
    )
    assert tag_resp.status_code == 201
    tag = tag_resp.json()
    tag_id = tag["id"]

    # List stores/items/tags.
    stores_list = requests.get(f"{BASE_URL}/store/s", headers=headers, timeout=10)
    assert stores_list.status_code == 200
    assert any(s["id"] == store_id for s in stores_list.json())

    items_list = requests.get(f"{BASE_URL}/item/s", headers=headers, timeout=10)
    assert items_list.status_code == 200
    assert any(i["id"] == item_id for i in items_list.json())

    tags_list = requests.get(
        f"{BASE_URL}/tag/store/{store_id}/s",
        headers=headers,
        timeout=10,
    )
    assert tags_list.status_code == 200
    assert any(t["id"] == tag_id for t in tags_list.json())

    # Delete resources (best-effort cleanup).
    try:
        requests.delete(
            f"{BASE_URL}/item/{item_id}",
            headers=headers,
            timeout=10,
        )
        requests.delete(
            f"{BASE_URL}/tag/{tag_id}",
            headers=headers,
            timeout=10,
        )
        requests.delete(
            f"{BASE_URL}/store/{store_id}",
            headers=headers,
            timeout=10,
        )
        requests.delete(
            f"{BASE_URL}/user/{user_id}",
            headers=headers,
            timeout=10,
        )
    except Exception:
        pass


def test_user_cannot_access_another_users_store_http() -> None:
    # User1 creates a store.
    user1_id, user1_token, _ = register_and_login("auth-store-user1")
    store_id = create_store(user1_token, unique_name("auth-store"))

    # User2 attempts to access User1's store.
    user2_id, user2_token, _ = register_and_login("auth-store-user2")
    unauthorized_resp = requests.get(
        f"{BASE_URL}/store/{store_id}",
        headers=auth_header(user2_token),
        timeout=10,
    )
    assert unauthorized_resp.status_code == 401

    # Cleanup users (stores cascade from user).
    try:
        requests.delete(
            f"{BASE_URL}/user/{user1_id}",
            headers=auth_header(user1_token),
            timeout=10,
        )
        requests.delete(
            f"{BASE_URL}/user/{user2_id}",
            headers=auth_header(user2_token),
            timeout=10,
        )
    except Exception:
        pass


def test_user_cannot_access_another_users_items_and_tags_http() -> None:
    # User3 creates a store, item, and tag.
    user3_id, user3_token, _ = register_and_login("auth-user3")
    headers_user3 = auth_header(user3_token)

    store_id = create_store(user3_token, unique_name("auth-shared-store"))
    item_id = create_item(
        user3_token,
        store_id=store_id,
        name=unique_name("auth-item"),
        price=9.99,
    )
    tag_id = create_tag(
        user3_token,
        store_id=store_id,
        name=unique_name("auth-tag"),
    )

    # User4 attempts to access User3's item and tag.
    user4_id, user4_token, _ = register_and_login("auth-user4")
    headers_user4 = auth_header(user4_token)

    item_unauth = requests.get(
        f"{BASE_URL}/item/{item_id}",
        headers=headers_user4,
        timeout=10,
    )
    assert item_unauth.status_code == 401

    tag_unauth = requests.get(
        f"{BASE_URL}/tag/{tag_id}",
        headers=headers_user4,
        timeout=10,
    )
    assert tag_unauth.status_code == 401

    # Cleanup: delete both users (cascades clean stores/items/tags).
    try:
        requests.delete(
            f"{BASE_URL}/user/{user3_id}",
            headers=headers_user3,
            timeout=10,
        )
        requests.delete(
            f"{BASE_URL}/user/{user4_id}",
            headers=headers_user4,
            timeout=10,
        )
    except Exception:
        pass

