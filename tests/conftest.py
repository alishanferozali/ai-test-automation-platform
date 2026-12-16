import pytest
from playwright.sync_api import Page

from pages.cart_page import CartPage
from pages.inventory_page import InventoryPage
from pages.login_page import LoginPage

VALID_USER = "standard_user"
VALID_PASSWORD = "secret_sauce"


@pytest.fixture
def login_page(page: Page) -> LoginPage:
    """A fresh login page, already opened."""
    return LoginPage(page).open()


@pytest.fixture
def inventory_page(page: Page, login_page: LoginPage) -> InventoryPage:
    """Logs in with a valid user and hands back the product page."""
    login_page.login(VALID_USER, VALID_PASSWORD)
    return InventoryPage(page)


@pytest.fixture
def cart_page(page: Page) -> CartPage:
    return CartPage(page)

@pytest.fixture
def two_items_in_cart(inventory_page: InventoryPage) -> InventoryPage:
    """Logs in (via inventory_page) and adds two products to the cart."""
    inventory_page.add_to_cart("sauce-labs-backpack")
    inventory_page.add_to_cart("sauce-labs-bike-light")
    return inventory_page


@pytest.fixture(scope="session")
def api(playwright):
    """An API client with a base URL, shared by all API tests."""
    ctx = playwright.request.new_context(
        base_url="https://jsonplaceholder.typicode.com"
    )
    yield ctx
    ctx.dispose()
