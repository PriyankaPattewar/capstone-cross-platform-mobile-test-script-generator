import os

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

DEFAULT_TIMEOUT = int(os.getenv("APPIUM_WAIT_TIMEOUT", "10"))

# Opt-in, off by default - existing behaviour is unchanged unless a test run
# explicitly sets SELF_HEALING_ENABLED=true. When on, click()/typeText() try
# to locate the element through utils.self_healing.SelfHealingDriver instead
# of a plain WebDriverWait, which records every attempt's reliability to
# artifacts/healing_repository.db.
SELF_HEALING_ENABLED = os.getenv("SELF_HEALING_ENABLED", "false").lower() == "true"

# Only resource_id/accessibility_id locators are routed through self-healing.
# Our other locator strategy (a raw `new UiSelector()...` expression under
# AppiumBy.ANDROID_UIAUTOMATOR) is already a fully-built selector string, and
# self_healing.py's own selector builder would wrap it a second time and
# produce an invalid selector - those keep using the plain wait path below.
_SELF_HEALABLE_STRATEGY = {
    AppiumBy.ID: "resource_id",
    AppiumBy.ACCESSIBILITY_ID: "accessibility_id",
}


class BasePage:
    """Shared Appium interactions every generated Page Object builds on.

    Generated Page Objects should never call WebDriverWait directly - they
    delegate to these helpers so wait/retry behaviour stays consistent and
    isn't reinvented (or gotten wrong) per screen.
    """

    def __init__(self, driver):
        self.driver = driver
        self._healing_driver = None
        if SELF_HEALING_ENABLED:
            from utils.self_healing import SelfHealingDriver

            self._healing_driver = SelfHealingDriver(driver)

    def _healing_strategy(self, locator):
        """Return a LocatorStrategy for `locator` if self-healing can safely
        handle it, else None (caller falls back to the plain wait path)."""
        if not self._healing_driver:
            return None
        by, value = locator
        strategy_type = _SELF_HEALABLE_STRATEGY.get(by)
        if not strategy_type:
            return None
        from utils.self_healing import LocatorStrategy

        return LocatorStrategy(strategy_type=strategy_type, value=value, element_name=value)

    def waitForVisible(self, locator, timeout: int = DEFAULT_TIMEOUT):
        return WebDriverWait(self.driver, timeout).until(EC.visibility_of_element_located(locator))

    def waitForClickable(self, locator, timeout: int = DEFAULT_TIMEOUT):
        return WebDriverWait(self.driver, timeout).until(EC.element_to_be_clickable(locator))

    def click(self, locator, timeout: int = DEFAULT_TIMEOUT):
        strategy = self._healing_strategy(locator)
        if strategy:
            self._healing_driver.tap_element([strategy])
            return
        self.waitForClickable(locator, timeout=timeout).click()

    def typeText(self, locator, text: str, timeout: int = DEFAULT_TIMEOUT):
        strategy = self._healing_strategy(locator)
        if strategy:
            self._healing_driver.type_text([strategy], text)
            return
        element = self.waitForVisible(locator, timeout=timeout)
        element.click()
        element.clear()
        if text:
            element.send_keys(text)

    def isVisible(self, locator, timeout: int = 3) -> bool:
        try:
            self.waitForVisible(locator, timeout=timeout)
            return True
        except TimeoutException:
            return False

    def getText(self, locator, timeout: int = DEFAULT_TIMEOUT) -> str:
        return self.waitForVisible(locator, timeout=timeout).text
