import os
import sys
from pathlib import Path

import pytest
from appium import webdriver
from appium.options.android import UiAutomator2Options

ROOT = Path(__file__).resolve().parents[2]
APPIUM_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(APPIUM_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(APPIUM_SCRIPTS_DIR))
# Also needed so generated code can `from utils.self_healing import ...` -
# APPIUM_SCRIPTS_DIR above only covers `pages.*`/`core.*` imports local to the
# generated output, not repo-root packages like utils/.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEMO_APPS_DIR = ROOT / "demo_mobile_apps"
DEFAULT_ANDROID_APP = DEMO_APPS_DIR / "mda-2.2.0-25.apk"
DEFAULT_IOS_APP = DEMO_APPS_DIR / "SauceLabs-Demo-App.ipa"


def _build_options():
    platform = os.getenv("MOBILE_PLATFORM", "android").lower()

    if platform == "ios":
        # Driver connection only - the LOCATORS["ios"] dict in every generated
        # Page Object is still empty until the vision/locator agents are run
        # against real iOS screenshots (out of scope here; this just makes an
        # iOS session launchable).
        from appium.options.ios import XCUITestOptions

        options = XCUITestOptions()
        options.platform_name = "iOS"
        options.automation_name = "XCUITest"
        options.device_name = os.getenv("IOS_DEVICE_NAME", "iPhone 15")
        options.app = os.getenv("IOS_APP_PATH", str(DEFAULT_IOS_APP))
        platform_version = os.getenv("IOS_PLATFORM_VERSION")
        if platform_version:
            options.platform_version = platform_version
        udid = os.getenv("IOS_UDID")
        if udid:
            options.udid = udid
        return options

    if platform != "android":
        raise ValueError(f"Unsupported MOBILE_PLATFORM: {platform!r}. Supported values: 'android', 'ios'.")

    options = UiAutomator2Options()
    options.platform_name = "Android"
    options.device_name = os.getenv("ANDROID_DEVICE_NAME", "Android Emulator")
    options.app = os.getenv("ANDROID_APP_PATH", str(DEFAULT_ANDROID_APP))
    options.automation_name = "UiAutomator2"
    return options


@pytest.fixture
def driver():
    """Yields a live Appium session for MOBILE_PLATFORM ("android" or "ios").

    Requires an Appium server reachable at APPIUM_SERVER_URL (default http://127.0.0.1:4723).
    Android defaults to the demo app checked into demo_mobile_apps/ unless ANDROID_APP_PATH
    overrides it; iOS likewise defaults to demo_mobile_apps/SauceLabs-Demo-App.ipa unless
    IOS_APP_PATH overrides it.
    """
    server_url = os.getenv("APPIUM_SERVER_URL", "http://127.0.0.1:4723")
    options = _build_options()

    session = webdriver.Remote(server_url, options=options)
    try:
        yield session
    finally:
        session.quit()
