"""Measure the actual serialized payload. No model, token estimates or timing claims."""
from flow import BUDGET, Flow, encode


def measure():
    tree = Flow.seed("Publish documentation", "Check the intended audience.")
    tree.branch("guide", "Edit a public guide", "All links work for readers.",
                ["guide"], "Public audience")
    tree.branch("labs", "Edit local exercises", "Examples work on a laptop.",
                ["lab"], "Local audience")
    original = encode(tree.context("guide"))
    for count in (10, 100, 1000):
        while len(tree.nodes) < count:
            label = f"exercise-{len(tree.nodes):04}"
            tree.branch(f"labs/{label}", "Review " + label, "Run " + label,
                        [label], "Synthetic sibling for the size experiment")
        packet = encode(tree.context("guide"))
        if packet != original:
            raise RuntimeError("An unrelated branch changed the selected context.")
        wide = len(encode(tree.context("labs", budget=1_000_000)))
        try:
            tree.context("labs")
        except ValueError:
            if wide <= BUDGET:
                raise
            status = "over budget"
        else:
            if wide > BUDGET:
                raise RuntimeError("Oversized context passed.")
            status = "fits"
        yield count, len(encode(tree.data)), len(packet), wide, status


if __name__ == "__main__":
    print("nodes | state bytes | guide bytes | labs bytes | labs at default budget")
    for row in measure():
        print("{:5} | {:11} | {:11} | {:10} | {}".format(*row))
