from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class OwnerOperationsDocumentationTests(unittest.TestCase):

    def test_disposable_atomic_metrics_fixture_has_no_phone_like_personal_value(self):
        text = (ROOT / "tools" / "test-offer-events-atomic.py").read_text(encoding="utf-8")
        self.assertIsNone(
            re.search(r"(?<![0-9A-Za-z])\\+[0-9]{1,3}[ -]?[0-9]{10}(?![0-9A-Za-z])", text),
            "local-only fixture must not contain phone-like personal values",
        )

    def test_cutover_documents_a_hidden_admin_only_rupee_test_plan(self):
        text = (ROOT / "PROD_CUTOVER.md").read_text(encoding="utf-8")
        self.assertIn("Owner-only temporary ₹1 plan", text)
        self.assertIn("admin-session-only", text)
        self.assertIn("OWNER_TEST_PLAN_ENABLED", text)
        self.assertIn("hidden from the public catalogue", text)
        self.assertIn("100 paise", text)
        self.assertIn("remove", text.lower())

    def test_cutover_preserves_manual_payment_approval_and_refund_rules(self):
        text = (ROOT / "PROD_CUTOVER.md").read_text(encoding="utf-8")
        self.assertIn("never says \"Paid\" before owner approval", text)
        self.assertIn("verify the exact bank credit independently", text)
        self.assertIn("refund", text.lower())
        self.assertIn("<PAYEE_NAME>", text)
        self.assertIn("<UPI_VPA>", text)
        self.assertIn("<TELEGRAM_CHAT_ID>", text)

    def test_owner_routine_covers_daily_queue_late_refunds_reconciliation_and_telegram(self):
        text = (ROOT / "docs" / "OWNER-ROUTINE.md").read_text(encoding="utf-8")
        for phrase in (
            "Daily approve queue",
            "Late payments",
            "Refunds and reversals",
            "Bank CSV reconciliation",
            "Telegram alerts",
            "UTR alone",
            "integer paise",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
