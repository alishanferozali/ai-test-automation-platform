import pytest
from playwright.sync_api import Page, expect

from pages.login_page import LoginPage

pytestmark = pytest.mark.ui


@pytest.mark.smoke
def test_login_success(page: Page, login_page: LoginPage):
    login_page.login("standard_user", "secret_sauce")
    expect(page).to_have_url("https://www.saucedemo.com/inventory.html")
    expect(page.locator(".inventory_item").first).to_be_visible()


@pytest.mark.parametrize(
    "username, password, expected_error",
    [
        ("standard_user", "wrong_password", "do not match"),
        ("locked_out_user", "secret_sauce", "locked out"),
        ("", "secret_sauce", "Username is required"),
        ("standard_user", "", "Password is required"),
        ("standard_us er", "", "Password is required"),
        ("standard_userrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrr", "", "Password is required"),
    ],
    ids=["wrong-password", "locked-user", "no-username", "no-password","space_user","long_user"],
)
def test_login_failure(login_page: LoginPage, username, password, expected_error):
    login_page.login(username, password)
    expect(login_page.error).to_be_visible()
    expect(login_page.error).to_contain_text(expected_error)

@pytest.mark.test
def test_login_success2(page: Page, login_page: LoginPage):
    login_page.login("problem_user", "secret_sauce")
    expect(page).to_have_url("https://www.saucedemo.com/inventory.html")
    expect(page.locator(".inventory_item").first).to_be_visible()
