from typing import Dict


def auth_header(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register_and_login(client, username: str, password: str) -> str:
    reg_resp = client.post(
        "/user/register",
        json={"username": username, "password": password},
    )
    assert reg_resp.status_code == 201

    login_resp = client.post(
        "/user/login",
        json={"username": username, "password": password},
    )
    assert login_resp.status_code == 200
    return login_resp.get_json()["access_token"]


def test_user_cannot_access_another_users_store(client):
    token_user1 = register_and_login(client, "user1", "password1")

    # User1 creates a store
    store_resp = client.post(
        "/store/",
        headers=auth_header(token_user1),
        json={"name": "User1 Store"},
    )
    assert store_resp.status_code == 201
    store_id = store_resp.get_json()["id"]

    # User2 logs in and attempts to access User1's store
    token_user2 = register_and_login(client, "user2", "password2")
    unauthorized_resp = client.get(
        f"/store/{store_id}",
        headers=auth_header(token_user2),
    )
    assert unauthorized_resp.status_code == 401


def test_user_cannot_access_another_users_items_and_tags(client):
    token_user1 = register_and_login(client, "user3", "password3")

    # User1 creates a store, item, and tag
    store_resp = client.post(
        "/store/",
        headers=auth_header(token_user1),
        json={"name": "Shared Store"},
    )
    assert store_resp.status_code == 201
    store_id = store_resp.get_json()["id"]

    item_resp = client.post(
        "/item/",
        headers=auth_header(token_user1),
        json={"name": "Item1", "price": 9.99, "store_id": store_id},
    )
    assert item_resp.status_code == 201
    item_id = item_resp.get_json()["id"]

    tag_resp = client.post(
        f"/tag/store/{store_id}",
        headers=auth_header(token_user1),
        json={"name": "Tag1"},
    )
    assert tag_resp.status_code == 201
    tag_id = tag_resp.get_json()["id"]

    # User4 attempts to access User3's item and tag
    token_user4 = register_and_login(client, "user4", "password4")

    item_unauth = client.get(
        f"/item/{item_id}",
        headers=auth_header(token_user4),
    )
    assert item_unauth.status_code == 401

    tag_unauth = client.get(
        f"/tag/{tag_id}",
        headers=auth_header(token_user4),
    )
    assert tag_unauth.status_code == 401

