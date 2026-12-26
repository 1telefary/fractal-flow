"""Exercise the public CLI from an empty workspace, one process per step."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CLI = Path(__file__).resolve().parents[1] / "flow.py"
RULE = "Check each fragment against the destination's heading IDs."


class FlowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        self.state = self.workspace / ".fractal" / "flow.json"

    def cli(self, *args, reject=False):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(CLI), *map(str, args)],
            cwd=self.workspace,
            capture_output=True,
            encoding="utf-8",
            timeout=15,
        )
        if reject:
            self.assertEqual(result.returncode, 2, result)
            self.assertTrue(result.stderr.strip(), result)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def start(self):
        self.cli("init", "--goal", "Ship a field guide", "--accept", "All pages reviewed")

    def branch(self, path, term, goal, *, reject=False):
        self.cli(
            "branch", path, "--goal", goal, "--match", term,
            "--accept", f"{term} checks pass",
            "--why", f"Reviewing {term} requires a separate check.",
            reject=reject,
        )

    def guide(self):
        self.start()
        self.branch("docs", "guide", "Edit the field guide")
        self.branch("docs/links", "links", "Resolve internal links")
        self.branch("docs/images", "images", "Check illustration credits")

    def propose(self):
        return self.cli(
            "propose", "docs/links", "--rule", RULE,
            "--why", "A renamed heading broke a link on an otherwise valid page.",
        )["id"]

    def test_routes_choose_the_deepest_match_or_stop_at_a_common_parent(self):
        self.guide()
        self.branch("print", "proof", "Check the paper proof")
        cases = [
            ("Guide LINKS", "matched", "docs/links"),
            ("images and links", "ambiguous", "docs"),
            ("proof and links", "ambiguous", "."),
            ("new recording", "unmatched", "."),
        ]
        for query, status, node in cases:
            with self.subTest(query=query):
                result = self.cli("route", query)
                self.assertEqual((result["status"], result["node"]), (status, node))

    def test_invalid_branches_leave_the_tree_intact(self):
        self.start()
        self.branch("docs", "guide", "Edit the field guide")
        before = self.state.read_bytes()
        for path in ("docs", "missing/links", "../escape", "docs/../other"):
            with self.subTest(path=path):
                self.branch(path, "replace", "Overwrite a branch", reject=True)
                self.assertEqual(self.state.read_bytes(), before)

    def test_context_omits_grandchildren_and_unrelated_work(self):
        self.guide()
        root = self.cli("context", ".")
        self.assertEqual(len(root["children"]), 1)
        self.assertNotIn("Resolve internal links", json.dumps(root))
        leaf = self.cli("context", "docs/links")
        self.assertFalse(leaf["children"])
        self.assertNotIn("Check illustration credits", json.dumps(leaf))
        self.branch("print", "proof", "Check the paper proof")
        self.assertEqual(self.cli("context", "docs/links"), leaf)

    def test_review_and_withdrawal_change_only_the_target_node(self):
        self.guide()
        untouched = {p: self.cli("context", p) for p in (".", "docs", "docs/images")}
        key = self.propose()
        self.assertEqual(self.cli("context", "docs/links")["rules"], [])
        self.cli(
            "review", key, "--failure", "Caught the stale #reed fragment.",
            "--normal", "The valid #oak fragment still passes.",
            "--sibling", "Image credit checks are unchanged.",
            "--decision", "Adopt for link checks only.",
        )
        self.assertEqual(self.cli("context", "docs/links")["rules"], [RULE])
        for path, before in untouched.items():
            self.assertEqual(self.cli("context", path), before)
        self.cli("withdraw", key, "--why", "The site builder now checks fragments.")
        self.assertEqual(self.cli("context", "docs/links")["rules"], [])
        self.cli("withdraw", key, "--why", "Duplicate request", reject=True)

    def test_reused_evidence_cannot_activate_a_rule(self):
        self.guide()
        key = self.propose()
        result = "Caught the stale #reed fragment."
        self.cli(
            "review", key, "--failure", result, "--normal", result,
            "--sibling", result, "--decision", "Accept", reject=True,
        )
        self.assertEqual(self.cli("context", "docs/links")["rules"], [])
        self.cli("withdraw", key, "--why", "Insufficient evidence.")
        self.assertEqual(self.cli("context", "docs/links")["rules"], [])

    def test_unicode_context_rejects_an_impossible_budget(self):
        self.start()
        goal = "检查野外手册中的物种名称"
        self.branch("names", "物种", goal)
        self.assertEqual(self.cli("route", "核对物种名称")["node"], "names")
        self.cli("context", "names", "--budget", len(goal), reject=True)
        self.assertEqual(self.cli("context", "names")["goal"], goal)

    def test_demo_leaves_no_workspace_behind(self):
        self.cli("demo")
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()
