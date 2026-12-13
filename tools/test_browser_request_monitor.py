import unittest

from browser_request_monitor import is_navigation_abort


class FakeRequest:
    def __init__(self, url, failure, navigation=False):
        self.url = url
        self.failure = failure
        self._navigation = navigation

    def is_navigation_request(self):
        return self._navigation


class BrowserRequestMonitorTests(unittest.TestCase):
    def test_module_err_aborted_by_pending_navigation_is_ignored(self):
        request = FakeRequest("/js/editor.mjs", "net::ERR_ABORTED")
        self.assertTrue(is_navigation_abort(request, navigation_pending=True))

    def test_missing_module_404_is_not_suppressed_during_navigation(self):
        request = FakeRequest("/js/missing-module.mjs", "404 (Not Found)")
        self.assertFalse(is_navigation_abort(request, navigation_pending=True))

    def test_real_module_network_failure_is_not_suppressed_during_navigation(self):
        request = FakeRequest("/js/editor.mjs", "net::ERR_FAILED")
        self.assertFalse(is_navigation_abort(request, navigation_pending=True))

    def test_module_abort_without_navigation_is_not_suppressed(self):
        request = FakeRequest("/js/editor.mjs", "net::ERR_ABORTED")
        self.assertFalse(is_navigation_abort(request, navigation_pending=False))

    def test_navigation_request_itself_is_not_suppressed(self):
        request = FakeRequest("/", "net::ERR_ABORTED", navigation=True)
        self.assertFalse(is_navigation_abort(request, navigation_pending=True))

    def test_icon_and_font_abort_are_only_suppressed_during_navigation(self):
        for url in ("/assets/icons/icon.svg", "https://fonts.googleapis.com/css2?family=Inter"):
            with self.subTest(url=url):
                request = FakeRequest(url, "net::ERR_ABORTED")
                self.assertFalse(is_navigation_abort(request, navigation_pending=False))
                self.assertTrue(is_navigation_abort(request, navigation_pending=True))


if __name__ == "__main__":
    unittest.main()
