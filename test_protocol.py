"""Protocol invariants and the scope of the size experiment."""
import unittest

from flow import Flow, encode
from measure import measure


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.flow = Flow.seed("Publish", "Working examples")
        for path in ("docs", "docs/labs", "docs/guides"):
            self.flow.branch(path, "Review " + path, "Check " + path, [path], "Specific audience")

    def test_shared_signal_proposes_ancestor_without_changing_anything(self):
        before = encode(self.flow.data)
        advice = self.flow.assess("docs/labs", "shared", "docs/guides")
        self.assertEqual(advice["review_at"], "docs")
        self.assertEqual(encode(self.flow.data), before)
        with self.assertRaises(ValueError):
            self.flow.assess("docs/labs", "shared")

    def test_budget_includes_unicode_json_and_newline(self):
        self.flow.branch("terms", "术语", "概念一致", ["术语"], "中英文对照")
        size = len(encode(self.flow.context("terms")))
        self.assertEqual(self.flow.context("terms", size)["goal"], "术语")
        with self.assertRaises(ValueError):
            self.flow.context("terms", size - 1)

    def test_history_survives_withdrawal_but_never_enters_context(self):
        path = "docs/labs"
        before = self.flow.context(path)
        key = self.flow.propose(path, "Run offline.", "An outage broke a demo.")["id"]
        self.flow.review(key, "offline succeeded", "online succeeded", "guides intact", "adopt")
        self.flow.withdraw(key, "The runner now enforces this.")
        with self.assertRaises(ValueError):
            self.flow.review(key, "a", "b", "c", "reopen")
        record = self.flow.history(path)["changes"][0]
        self.assertEqual(record["status"], "withdrawn")
        self.assertEqual(record["evidence"]["failure"], "offline succeeded")
        self.assertEqual(self.flow.context(path), before)

    def test_broad_nodes_can_outgrow_the_budget(self):
        rows = list(measure())
        self.assertEqual(len({row[2] for row in rows}), 1)
        self.assertGreater(rows[-1][1], rows[0][1])
        self.assertEqual(rows[0][-1], "fits")
        self.assertEqual(rows[-1][-1], "over budget")


if __name__ == "__main__":
    unittest.main()
