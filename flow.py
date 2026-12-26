"""Fractal Flow. A local workflow tree with explicit review and bounded context."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Iterator
from uuid import uuid4

ROOT = "."
STATE = Path(".fractal/flow.json")
BUDGET = 2048
SLUG = re.compile(r"[a-z][a-z0-9-]*")
WRITES = {"init", "branch", "propose", "review", "withdraw"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def field(value: str) -> str:
    value = value.strip()
    require(value and value.casefold() not in {"-", "todo", "tbd", "?"}, "Supply actual text.")
    return value


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def encode(data) -> bytes:
    """The context budget includes the final newline on every platform."""
    return (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def parent(path: str) -> str:
    return path.rpartition("/")[0] or ROOT


def common(paths: list[str]) -> str:
    prefix = paths[0].split("/")
    for path in paths[1:]:
        parts = path.split("/")
        while prefix and prefix != parts[:len(prefix)]:
            prefix.pop()
    return "/".join(prefix) or ROOT


def new_node(goal: str, accept: str, match: list[str], why: str) -> dict:
    return {"goal": field(goal), "accept": field(accept), "match": match,
            "why": field(why), "children": [], "rules": []}


class Flow:
    def __init__(self, data: dict):
        require(isinstance(data, dict) and data.get("format") == 1, "Unknown state format.")
        self.data = data
        self.nodes = data["nodes"]
        self.changes = data["changes"]
        self.node(ROOT)

    @classmethod
    def seed(cls, goal: str, accept: str) -> Flow:
        root = new_node(goal, accept, [], "Initial goal")
        return cls({"format": 1, "nodes": {ROOT: root}, "changes": {}})

    def node(self, path: str) -> dict:
        require(path in self.nodes, f"Unknown node: {path}")
        return self.nodes[path]

    def branch(self, path: str, goal: str, accept: str, match: list[str], why: str) -> dict:
        require(all(SLUG.fullmatch(p) for p in path.split("/")), "Use lowercase path slugs.")
        require(path not in self.nodes, "This node already exists.")
        owner = self.node(parent(path))
        terms = sorted({field(term).casefold() for term in match})
        require(terms, "Provide at least one routing phrase.")
        require(field(accept) != owner["accept"], "Explain the distinct acceptance check.")
        self.nodes[path] = new_node(goal, accept, terms, why)
        owner["children"].append(path)
        return {"node": path, "parent": parent(path)}

    def route(self, query: str) -> dict:
        """Resolve nested matches. Never guess between unrelated branches."""
        text = field(query).casefold()
        hits = {path for path, item in self.nodes.items()
                if any(term in text for term in item["match"])}
        if not hits:
            return {"status": "unmatched", "node": ROOT}
        leaves = hits.copy()
        for path in hits:
            while path != ROOT:
                path = parent(path)
                leaves.discard(path)
        choices = sorted(leaves)
        if len(choices) == 1:
            return {"status": "matched", "node": choices[0]}
        return {"status": "ambiguous", "node": common(choices), "candidates": choices}

    def context(self, path: str, budget: int = BUDGET) -> dict:
        """No recursive expansion, unrelated rules, or unreviewed text."""
        item = self.node(path)
        rules = [self.changes[key]["rule"] for key in item["rules"]
                 if self.changes[key]["status"] == "active"]
        result = {"node": path, "goal": item["goal"], "accept": item["accept"],
                  "children": sorted(item["children"]), "rules": rules}
        size = len(encode(result))
        require(size <= budget, f"Context needs {size} UTF-8 bytes. Budget is {budget}. "
                "Review local rules and child count, or raise --budget explicitly.")
        return result

    def propose(self, path: str, rule: str, why: str) -> dict:
        item = self.node(path)
        rule = field(rule)
        for key in item["rules"]:
            other = self.changes[key]
            require(other["status"] == "withdrawn" or other["rule"].casefold() != rule.casefold(),
                    "Already proposed or active here.")
        key = uuid4().hex
        record = {"id": key, "node": path, "rule": rule, "status": "pending",
                  "why": field(why), "proposed_at": timestamp()}
        self.changes[key] = record
        item["rules"].append(key)
        return {"id": key, "node": path, "status": "pending"}

    def change(self, key: str) -> dict:
        require(key in self.changes, "Unknown change ID.")
        return self.changes[key]

    def review(self, key: str, failure: str, normal: str, sibling: str, decision: str) -> dict:
        record = self.change(key)
        require(record["status"] == "pending", "Only pending changes can be reviewed.")
        evidence = {"failure": field(failure), "normal": field(normal), "sibling": field(sibling)}
        require(len({v.casefold() for v in evidence.values()}) == 3, "Record three distinct checks.")
        record.update(status="active", evidence=evidence, decision=field(decision),
                      reviewed_at=timestamp())
        return {"id": key, "node": record["node"], "status": "active"}

    def withdraw(self, key: str, why: str) -> dict:
        record = self.change(key)
        require(record["status"] in {"pending", "active"}, "Already withdrawn.")
        record.update(status="withdrawn", withdrawal=field(why), withdrawn_at=timestamp())
        return {"id": key, "node": record["node"], "status": "withdrawn"}

    def history(self, path: str) -> dict:
        return {"node": path, "changes": [self.change(k) for k in self.node(path)["rules"]]}

    def assess(self, path: str, signal: str, peer: str | None = None) -> dict:
        self.node(path)
        target = path
        if signal == "shared":
            require(peer and peer != path, "Give a distinct node with --peer.")
            self.node(peer)
            target = common([path, peer])
        else:
            require(peer is None, "Use --peer only with shared.")
        action = {
            "once": "Keep a case note. Reuse the current node.",
            "blocked": "Stop dependent work. Ask for the missing input or authority.",
            "repeat": "Propose one local rule. Replay the failure, a normal case and a sibling.",
            "shared": "Compare both branches at this ancestor before sharing any rule.",
            "distinct": "Check for an existing owner. Branch only for a distinct acceptance check.",
            "overload": "Inspect the local context. Remove obsolete rules or refine the scope.",
        }
        return {"node": path, "signal": signal, "review_at": target, "advice": action[signal]}


@contextmanager
def writer() -> Iterator[None]:
    """Serialize local writers. Uncommitted edits never replace a working state."""
    STATE.parent.mkdir(exist_ok=True)
    lock = STATE.with_suffix(".lock")
    try:
        handle = lock.open("x", encoding="utf-8")
    except FileExistsError:
        raise ValueError(f"Writer lock exists: {lock}. Check other processes first.") from None
    try:
        with handle:
            handle.write(str(os.getpid()))
        yield
    finally:
        lock.unlink()


def persist(flow: Flow) -> None:
    with tempfile.NamedTemporaryFile(dir=STATE.parent, delete=False) as file:
        tmp = Path(file.name)
        try:
            file.write(encode(flow.data))
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            file.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, STATE)
    finally:
        tmp.unlink(missing_ok=True)


def demo() -> dict:
    """A scripted reviewer and a tiny policy adapter. No network or disk state."""
    flow = Flow.seed("Edit documentation", "Check every example.")
    flow.branch("docs", "Review docs", "Verify the audience.", ["docs"], "Two audiences")
    flow.branch("docs/guides", "Review public guides", "Examples work for readers.",
                ["guide"], "Public audience")
    flow.branch("docs/labs", "Review local labs", "Examples run locally.",
                ["lab"], "Local audience")
    path = flow.route("Review a public guide")["node"]
    rule = "Flag localhost links in public guides."
    before = flow.context(path)
    neighbor = flow.context("docs/labs")
    key = flow.propose(path, rule, "A public link only worked on the author's machine.")["id"]
    require(flow.context(path) == before, "Pending rule leaked.")

    # In production a reviewer would run domain-specific checks on the candidate.
    def flagged(url: str, rules: list[str]) -> bool:
        from urllib.parse import urlsplit
        return rule in rules and urlsplit(url).hostname == "localhost"

    candidate = [rule]
    local = "http://localhost:8000/start"
    require(flagged(local, candidate), "Original failure missed.")
    require(not flagged("https://example.org/start", candidate), "Normal case regressed.")
    require(not flagged(local, neighbor["rules"]), "Local lab changed.")
    flow.review(key, "Detected the local guide link.", "Accepted the public URL.",
                "Local lab still accepts localhost.", "Demo reviewer accepts this scope.")
    after = flow.context(path)
    require(flagged(local, after["rules"]) and neighbor == flow.context("docs/labs"),
            "Scope check failed.")
    flow.withdraw(key, "Exercise rollback.")
    require(flow.context(path) == before, "Rollback failed.")
    return {"route": path, "pending_visible": False, "active": after["rules"],
            "sibling_unchanged": True, "rollback_restored": True}


def parse():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Replay a complete feedback loop in memory.")
    init = commands.add_parser("init", help="Create .fractal/flow.json in this directory.")
    branch = commands.add_parser("branch", help="Register a specialization under an existing path.")
    branch.add_argument("path")
    for parser in (init, branch):
        parser.add_argument("--goal", required=True)
        parser.add_argument("--accept", required=True)
    branch.add_argument("--match", action="append", required=True)
    branch.add_argument("--why", required=True)
    commands.add_parser("route", help="Find a node by phrase.").add_argument("query")
    context = commands.add_parser("context", help="Print a byte-bounded local context.")
    context.add_argument("path")
    context.add_argument("--budget", type=int, default=BUDGET)
    assess = commands.add_parser("assess", help="Suggest a next step without changing state.")
    assess.add_argument("path")
    assess.add_argument("signal", choices=("once", "blocked", "repeat", "shared", "distinct", "overload"))
    assess.add_argument("--peer")
    propose = commands.add_parser("propose", help="Record a pending rule.")
    propose.add_argument("path")
    propose.add_argument("--rule", required=True)
    propose.add_argument("--why", required=True)
    review = commands.add_parser("review", help="Activate after independent verification.")
    review.add_argument("key")
    for name in ("failure", "normal", "sibling", "decision"):
        review.add_argument("--" + name, required=True)
    withdraw = commands.add_parser("withdraw", help="Withdraw a pending or active rule.")
    withdraw.add_argument("key")
    withdraw.add_argument("--why", required=True)
    commands.add_parser("history", help="Inspect a node's changes.").add_argument("path")
    return vars(cli.parse_args())


def execute(command, **args):
    if command == "demo":
        return demo()
    require(not STATE.parent.is_symlink() and not STATE.is_symlink(), "Use a local state path.")
    if command == "init":
        require(not STATE.exists(), "Already initialized.")
        flow = Flow.seed(**args)
        result = {"node": ROOT, "state": STATE.as_posix()}
    else:
        require(STATE.is_file(), "Run init first.")
        flow = Flow(json.loads(STATE.read_text(encoding="utf-8")))
        result = getattr(flow, command)(**args)
    if command in WRITES:
        persist(flow)
    return result


def main():
    args = parse()
    try:
        if args["command"] in WRITES:
            require(not STATE.parent.is_symlink(), "Use a local state directory.")
            with writer():
                result = execute(**args)
        else:
            result = execute(**args)
        sys.stdout.buffer.write(encode(result))
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as error:
        print(f"flow: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
