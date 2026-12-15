import pytest

pytestmark = pytest.mark.api


def test_get_single_post(api):
    r = api.get("/posts/1")
    assert r.status == 200
    body = r.json()
    assert body["id"] == 1
    assert body["userId"] == 1
    assert body["title"]


def test_list_has_100_posts(api):
    r = api.get("/posts")
    assert r.status == 200
    assert len(r.json()) == 100


def test_create_post(api):
    payload = {"title": "my title", "body": "my body", "userId": 1}
    r = api.post("/posts", data=payload)
    assert r.status == 201
    body = r.json()
    assert body["title"] == "my title"
    assert "id" in body


def test_missing_post_returns_404(api):
    r = api.get("/posts/999999")
    assert r.status == 404


def test_filter_posts_by_user(api):
    r = api.get("/posts", params={"userId": 1})
    assert r.status == 200
    posts = r.json()
    assert len(posts) == 10
    assert all(p["userId"] == 1 for p in posts)
