import importlib
import unittest

from agents.reporter_agent import ReporterAgent


class ReporterAgentConfigTests(unittest.TestCase):
    def test_default_scripts_dir_points_at_real_generated_output(self) -> None:
        agent = ReporterAgent()
        self.assertTrue(str(agent.scripts_dir).endswith("artifacts/appium_scripts"))


class SelfHealingOptInTests(unittest.TestCase):
    """BasePage must behave exactly as before unless SELF_HEALING_ENABLED=true -
    this locks in that the integration is additive, not a default behavior change."""

    def _load_base_page_module(self):
        import pipelines.templates.appium_base_page as module

        return importlib.reload(module)

    def test_self_healing_disabled_by_default(self, monkeypatch=None) -> None:
        import os

        os.environ.pop("SELF_HEALING_ENABLED", None)
        module = self._load_base_page_module()
        self.assertFalse(module.SELF_HEALING_ENABLED)

        page = module.BasePage(driver=object())
        self.assertIsNone(page._healing_driver)
        self.assertIsNone(page._healing_strategy((module.AppiumBy.ID, "some_id")))

    def test_self_healing_enabled_via_env_flag(self) -> None:
        import os

        os.environ["SELF_HEALING_ENABLED"] = "true"
        try:
            module = self._load_base_page_module()
            self.assertTrue(module.SELF_HEALING_ENABLED)

            page = module.BasePage(driver=object())
            self.assertIsNotNone(page._healing_driver)

            strategy = page._healing_strategy((module.AppiumBy.ID, "com.example:id/loginBtn"))
            self.assertEqual(strategy.type, "resource_id")
            self.assertEqual(strategy.value, "com.example:id/loginBtn")

            # UiAutomator2 selector strings are already fully-built - must not be
            # routed through self-healing's own selector builder (double-wrapping).
            uiautomator_locator = (module.AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("X")')
            self.assertIsNone(page._healing_strategy(uiautomator_locator))
        finally:
            os.environ.pop("SELF_HEALING_ENABLED", None)
            self._load_base_page_module()


if __name__ == "__main__":
    unittest.main()
