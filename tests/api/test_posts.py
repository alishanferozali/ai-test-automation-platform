import pytest

pytestmark = pytest.mark.api


def test_get_single_post(api):
    r = api.get("/posts/1")
    assert r.status == 200
    body = r.json()
    assert body["id"] == 1
    assert body["userId"] == 1
    assert body["title"] == "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"


def test_list_has_100_posts(api):
    r = api.get("/posts")
    assert r.status == 200
    assert len(r.json()) == 100


def test_create_post(api):
    payload = {"title": "Alex", "body": "Shape", "userId": 2012}
    r = api.post("/posts", data=payload)
    assert r.status == 201
    body = r.json()
    assert body["title"] == "Alex"
    assert "id" in body
    # getID = body["id"]
    # rr = api.get(f"/posts/{getID}")
    # body2 = rr.json()
    # assert body2["id"] == getID
    # assert body2["userId"] == 2012
    # assert body2["title"] == "Alex"





def test_missing_post_returns_404(api):
    r = api.get("/posts/999999")
    assert r.status == 404


def test_filter_posts_by_user(api):
    r = api.get("/posts", params={"userId": 1})
    assert r.status == 200
    posts = r.json()
    assert len(posts) == 10
    assert all(p["userId"] == 1 for p in posts)

def test_update_post(api):
    payload = {"id":1,"title": "Alex", "body": "Shape", "userId": 2012}
    r = api.put("/posts/1", data=payload)
    assert r.status == 200
    body = r.json()
    assert body["title"] == "Alex"

def test_delete_post(api):
    r = api.delete("/posts/1")
    assert r.status == 200