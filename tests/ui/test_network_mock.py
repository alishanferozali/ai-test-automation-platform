"""Network mocking: we intercept a request and answer it ourselves.

No real server is contacted, so the test is fast and always predictable.
"""
import json

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.ui

PAGE_HTML = """
<h1 id="title">loading...</h1>
<script>
  fetch("https://jsonplaceholder.typicode.com/posts/1")
    .then(r => r.json())
    .then(d => { document.getElementById("title").textContent = d.title; });
</script>
"""


def test_page_shows_mocked_api_title(page: Page):
    def fake_response(route):
        route.fulfill(
            status=200,
            content_type="application/json",
            headers={"access-control-allow-origin": "*"},
            body=json.dumps({"id": 1, "title": "Hello from the mock"}),
        )

    page.route("**/posts/1", fake_response)
    page.set_content(PAGE_HTML)
    expect(page.locator("#title")).to_have_text("Hello from the mock")
