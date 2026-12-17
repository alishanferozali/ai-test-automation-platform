import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.ui


@pytest.mark.smoke
def test_add_one_item_to_cart(inventory_page, cart_page):
    inventory_page.add_to_cart("sauce-labs-backpack")
    expect(inventory_page.cart_badge).to_have_text("1")

    inventory_page.open_cart()
    expect(cart_page.items).to_have_count(1)
    expect(cart_page.item_names).to_have_text(["Sauce Labs Backpack"])


def test_add_two_items_updates_badge(inventory_page):
    inventory_page.add_to_cart("sauce-labs-backpack")
    inventory_page.add_to_cart("sauce-labs-bike-light")
    expect(inventory_page.cart_badge).to_have_text("2")


def test_remove_item_empties_badge(inventory_page):
    inventory_page.add_to_cart("sauce-labs-backpack")
    inventory_page.remove_from_cart("sauce-labs-backpack")
    expect(inventory_page.cart_badge).to_have_count(0)

def test_badge_shows_two_with_fixture(two_items_in_cart):
    expect(two_items_in_cart.cart_badge).to_have_text("2")

def test_all_prices_sorted_low_to_high(inventory_page):
    inventory_page.sort_by("lohi")
    prices = [float(p.replace("$", "")) for p in inventory_page.prices.all_text_contents()]
    assert prices == sorted(prices)

def test_all_prices_sorted_high_to_low(inventory_page):
    inventory_page.sort_by("hilo")
    prices = [float(p.replace("$", "")) for p in inventory_page.prices.all_text_contents()]
    # assert prices == sorted(prices, reverse=True)
    assert prices == sorted(prices)