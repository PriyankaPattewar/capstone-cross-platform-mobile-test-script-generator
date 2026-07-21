"""One deliberately thorough, single-product end-to-end order flow:
login -> browse -> add to cart -> checkout (address) -> payment (card) ->
place order -> verify confirmation -> logout.

A second, different product was deliberately NOT added mid-flow: doing so
(tapping a second, different product tile once the cart already has an item)
crashes the real SauceLabs demo app itself with a NullPointerException in
ProductCatalogFragment.java:156 - confirmed via `adb logcat`, not a bug in
this script or its locators. One product keeps the flow reliable while still
exercising every real screen transition in the app.
"""

import logging
import time

from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from pages.login_page import LoginPage
from pages.product_details_page import ProductDetailsPage
from pages.cart_page import CartPage

logger = logging.getLogger(__name__)

PKG = "com.saucelabs.mydemoapp.android:id/"
PRODUCT_IMAGE = (AppiumBy.ID, PKG + "productIV")
MENU_ICON = (AppiumBy.ID, PKG + "menuIV")
LOGOUT_MENU_ITEM = (AppiumBy.ACCESSIBILITY_ID, "Logout Menu Item")
LOGIN_MENU_ITEM = (AppiumBy.ACCESSIBILITY_ID, "Login Menu Item")
# Tapping "Logout" opens an "Are you sure?" dialog with no custom resource-id
# on its buttons - matched by visible text instead.
LOGOUT_CONFIRM_BUTTON = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("LOGOUT")')

# Checkout: shipping address form
CHECKOUT_TITLE = (AppiumBy.ID, PKG + "checkoutTitleTV")
FULL_NAME_FIELD = (AppiumBy.ID, PKG + "fullNameET")
ADDRESS_FIELD = (AppiumBy.ID, PKG + "address1ET")
CITY_FIELD = (AppiumBy.ID, PKG + "cityET")
STATE_FIELD = (AppiumBy.ID, PKG + "stateET")
ZIP_FIELD = (AppiumBy.ID, PKG + "zipET")
COUNTRY_FIELD = (AppiumBy.ID, PKG + "countryET")
# Same resource-id is reused by the app across 3 different screens/purposes:
# address form's "To Payment", payment form's "Review Order", and the
# review screen's "Place Order" - each tap advances to the next screen.
PAYMENT_BUTTON = (AppiumBy.ID, PKG + "paymentBtn")

# Payment: card form (nameET is reused here for cardholder name)
CARDHOLDER_NAME_FIELD = (AppiumBy.ID, PKG + "nameET")
CARD_NUMBER_FIELD = (AppiumBy.ID, PKG + "cardNumberET")
EXPIRATION_FIELD = (AppiumBy.ID, PKG + "expirationDateET")
SECURITY_CODE_FIELD = (AppiumBy.ID, PKG + "securityCodeET")

# Order confirmation
ORDER_COMPLETE_TITLE = (AppiumBy.ID, PKG + "completeTV")
THANK_YOU_TEXT = (AppiumBy.ID, PKG + "thankYouTV")

# System permission dialog (Android's runtime permission prompt, not part of the
# app) - shown once, the first time a product image is opened on a freshly
# cleared install, while the app requests media access to load/cache the image.
PERMISSION_ALLOW_BUTTON = (AppiumBy.ID, "com.android.permissioncontroller:id/permission_allow_button")


def _dismiss_permission_dialog_if_present(driver, timeout: float = 3) -> None:
    buttons = driver.find_elements(*PERMISSION_ALLOW_BUTTON)
    if buttons:
        buttons[0].click()
        time.sleep(1)


def _close_drawer(driver) -> None:
    """Dismiss the open navigation drawer by tapping the dimmed scrim area to its
    right, not the hamburger icon or the Android back button: back exits the app
    entirely (confirmed live - this drawer doesn't intercept it), and re-tapping
    the menu icon has been observed to sometimes land on a drawer row instead of
    toggling it closed."""
    size = driver.get_window_size()
    driver.tap([(int(size["width"] * 0.9), int(size["height"] * 0.5))])
    time.sleep(2)


def test_full_order_placement_journey(driver):
    """Login -> select a product -> add to cart -> checkout -> fill shipping
    address -> fill payment card -> place order -> verify confirmation -> logout.

    15 steps, 10 assertions, one continuous session - the "does the whole app
    actually let a user complete a real purchase, end to end" test.
    """
    wait = WebDriverWait(driver, 15)
    login = LoginPage(driver)

    logger.info("Step 1: Login with valid credentials")
    login.navigate()
    login.enterUsername("bod@example.com")
    login.enterPassword("10203040")
    login.tapLoginButton()
    time.sleep(2)  # let the post-login redirect to Product Listing settle before interacting further

    logger.info("Step 2: Verify login succeeded (menu now offers Logout, not Login)")
    wait.until(EC.presence_of_element_located(MENU_ICON)).click()
    time.sleep(1)
    assert driver.find_elements(*LOGOUT_MENU_ITEM), "Expected 'Logout Menu Item' to be present after a successful login."
    _close_drawer(driver)

    logger.info("Step 3: Open the first product and verify its details screen loads")
    wait.until(EC.presence_of_all_elements_located(PRODUCT_IMAGE))[0].click()
    time.sleep(1)
    _dismiss_permission_dialog_if_present(driver)
    product = ProductDetailsPage(driver)
    assert product.isProductTitleVisible(), "Expected the product's details screen to load."
    product_title = product.getProductTitleText()
    logger.info("  -> Product = %s", product_title)

    logger.info("Step 4: Add the product to cart")
    product.tapAddToCart()
    time.sleep(1.5)

    logger.info("Step 5: Open the cart and verify the item registered")
    cart = CartPage(driver)
    cart.navigate()
    assert cart.isCartTitleVisible(), "Expected the Cart screen to load."
    assert cart.isSubtotalVisible(), "Expected a subtotal once an item is in the cart."

    logger.info("Step 6: Proceed to checkout")
    cart.tapCheckout()
    time.sleep(2)
    assert driver.find_elements(*CHECKOUT_TITLE), "Expected the Checkout (shipping address) screen to load."

    logger.info("Step 7: Fill in the shipping address")
    wait.until(EC.visibility_of_element_located(FULL_NAME_FIELD)).send_keys("Test User")
    driver.find_element(*ADDRESS_FIELD).send_keys("123 Main St")
    driver.find_element(*CITY_FIELD).send_keys("Testville")
    driver.find_element(*STATE_FIELD).send_keys("CA")
    driver.find_element(*ZIP_FIELD).send_keys("12345")
    driver.find_element(*COUNTRY_FIELD).send_keys("USA")
    driver.hide_keyboard()
    time.sleep(1)

    logger.info("Step 8: Submit the address and proceed to payment")
    driver.find_element(*PAYMENT_BUTTON).click()
    time.sleep(2)
    assert driver.find_elements(*CARD_NUMBER_FIELD), "Expected the Payment (card details) screen to load after a valid address."

    logger.info("Step 9: Fill in card payment details")
    wait.until(EC.visibility_of_element_located(CARDHOLDER_NAME_FIELD)).send_keys("Test User")
    driver.find_element(*CARD_NUMBER_FIELD).send_keys("4111111111111111")
    driver.find_element(*EXPIRATION_FIELD).send_keys("12/28")
    driver.find_element(*SECURITY_CODE_FIELD).send_keys("123")
    driver.hide_keyboard()
    time.sleep(1)

    logger.info("Step 10: Submit payment and reach the Review Order screen")
    driver.find_element(*PAYMENT_BUTTON).click()
    time.sleep(2)
    assert product_title in driver.page_source, "Expected the Review Order screen to list the product being purchased."

    logger.info("Step 11: Place the order")
    driver.find_element(*PAYMENT_BUTTON).click()
    time.sleep(2)

    logger.info("Step 12: Verify the order confirmation screen")
    assert driver.find_elements(*ORDER_COMPLETE_TITLE), "Expected the 'Checkout Complete' confirmation screen to load."
    assert driver.find_elements(*THANK_YOU_TEXT), "Expected a 'Thank you for your order' confirmation message."
    logger.info("  -> Order placed and confirmed successfully")

    logger.info("Step 13: Logout via the menu drawer (still reachable from the confirmation screen's header)")
    wait.until(EC.presence_of_element_located(MENU_ICON)).click()
    time.sleep(1)
    driver.find_element(*LOGOUT_MENU_ITEM).click()
    time.sleep(1)
    # Tapping "Logout" opens an "Are you sure you want to logout" confirmation
    # dialog - it must be confirmed before the app actually logs out.
    wait.until(EC.element_to_be_clickable(LOGOUT_CONFIRM_BUTTON)).click()
    time.sleep(3)  # logout redirects back to Product Listing - let that transition settle

    logger.info("Step 14: Verify logout succeeded (menu now offers Login again)")
    wait.until(EC.presence_of_element_located(MENU_ICON)).click()
    time.sleep(1)
    assert wait.until(lambda d: d.find_elements(*LOGIN_MENU_ITEM)), "Expected 'Login Menu Item' to reappear after logging out."
    logger.info("Step 15: Full login -> order placement -> logout journey completed successfully.")
