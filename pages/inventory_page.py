from playwright.sync_api import Page


class InventoryPage:
    """The product list page shown after login."""

    def __init__(self, page: Page):
        self.page = page
        self.items = page.locator(".inventory_item")
        self.cart_badge = page.locator(".shopping_cart_badge")
        self.cart_link = page.locator(".shopping_cart_link")
        self.sort_dropdown = page.locator("[data-test='product-sort-container']")
        self.prices = page.locator("[data-test='inventory-item-price']")

    def add_to_cart(self, slug: str) -> None:
        # slug example: "sauce-labs-backpack"
        self.page.locator(f"[data-test='add-to-cart-{slug}']").click()

    def remove_from_cart(self, slug: str) -> None:
        self.page.locator(f"[data-test='remove-{slug}']").click()

    def sort_by(self, option: str) -> None:
    # option values: "az", "za", "lohi", "hilo"
        self.sort_dropdown.select_option(option)
    
    def open_cart(self) -> None:
        self.cart_link.click()
