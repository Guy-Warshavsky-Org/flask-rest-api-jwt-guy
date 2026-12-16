from typing import Dict


def auth_header(token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_happy_path_crud_flow(client):
    # Register and log in
    reg_resp = client.post(
        "/user/register",
        json={"username": "flow-user", "password": "flow-password"},
    )
    assert reg_resp.status_code == 201

    login_resp = client.post(
        "/user/login",
        json={"username": "flow-user", "password": "flow-password"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.get_json()
    headers = auth_header(tokens["access_token"])

    # Create a store
    store_resp = client.post(
        "/store/",
        headers=headers,
        json={"name": "Flow Store"},
    )
    assert store_resp.status_code == 201
    store = store_resp.get_json()
    store_id = store["id"]

    # Create an item in the store
    item_resp = client.post(
        "/item/",
        headers=headers,
        json={"name": "Flow Item", "price": 19.99, "store_id": store_id},
    )
    assert item_resp.status_code == 201
    item = item_resp.get_json()
    item_id = item["id"]

    # Create a tag for the store
    tag_resp = client.post(
        f"/tag/store/{store_id}",
        headers=headers,
        json={"name": "Flow Tag"},
    )
    assert tag_resp.status_code == 201
    tag = tag_resp.get_json()
    tag_id = tag["id"]

    # List stores/items/tags
    stores_list = client.get("/store/s", headers=headers)
    assert stores_list.status_code == 200
    assert any(s["id"] == store_id for s in stores_list.get_json())

    items_list = client.get("/item/s", headers=headers)
    assert items_list.status_code == 200
    assert any(i["id"] == item_id for i in items_list.get_json())

    tags_list = client.get(f"/tag/store/{store_id}/s", headers=headers)
    assert tags_list.status_code == 200
    assert any(t["id"] == tag_id for t in tags_list.get_json())

    # Delete resources
    delete_item = client.delete(f"/item/{item_id}", headers=headers)
    assert delete_item.status_code == 200

    delete_tag = client.delete(f"/tag/{tag_id}", headers=headers)
    assert delete_tag.status_code == 200

    delete_store = client.delete(f"/store/{store_id}", headers=headers)
    assert delete_store.status_code == 200
