import pytest
from playwright.sync_api import expect
from pages.inventory_page import InventoryPage
from pages.cart_page import CartPage

@pytest.mark.ui
def test_gen_add_to_cart_happy_path(inventory_page: InventoryPage, cart_page: CartPage):
    # Add Sauce Labs Backpack to the cart
    inventory_page.add_to_cart("sauce-labs-backpack")
    
    # The cart badge shows 1
    expect(inventory_page.cart_badge).to_have_text("1")
    
    # Opening the cart shows exactly one item named "Sauce Labs Backpack"
    inventory_page.open_cart()
    expect(cart_page.items).toHaveCount = 1 if hasattr(cart_page.items, 'toHaveCount') else None
    expect(cart_page.items).to_have_count(1)
    expect(cart_page.item_names).to_have_text(["Sauce Labs Backpack"])

@pytest.mark.ui
def test_gen_add_to_cart_negative_not_added(inventory_page: InventoryPage, cart_page: CartPage):
    # Without adding any product, open the cart
    inventory_page.open_cart()
    
    # Cart badge should not be visible or present, and cart should be empty
    expect(inventory_page.cart_badge).not_to_be_visible()
    expect(cart_page.items).to_have_count(0)
