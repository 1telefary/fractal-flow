# What the size experiment tests

**Question.** If an unrelated branch grows, do its new instructions enter the selected node's context?

Run `python measure.py` from the repository root. [The experiment](../measure.py) constructs a new in-memory tree each time. It does not read local task history or call a model.

```text
.                         three starting nodes
├── guide                 selected leaf
└── labs                  intentionally wide parent
    ├── exercise-0003
    ├── exercise-0004
    └── ...
```

1. Save the exact bytes of `context("guide")` before growing the tree.
2. Add children under `labs` until the tree has 10, 100 and 1,000 nodes. Each child has its own goal, acceptance check, phrase and rationale.
3. At each checkpoint, compare the selected packet byte for byte with the original. Measure the whole state and both packets as compact UTF-8 JSON plus one newline.
4. Request the `labs` packet again under the default 2,048-byte budget. The wide node must explicitly fail when its complete packet no longer fits.

## What would falsify the claim?

Any new exercise appearing in the selected leaf, any change to that packet's bytes, or any silent truncation of the oversized packet fails the check. A direct child added to `guide` **should** change its packet. So should a new active local rule.

## What remains untested?

A constant packet does not imply constant cost. The implementation loads one JSON file, scans all routing phrases for a query and keeps decision history on disk. It does not count model tokens, prompts, tool responses, retries or retrieval. It does not compare human effort, routing quality or success rates.

For a model evaluation, replay the same tasks with a flat rule list and a scoped tree. Keep the model version, tools, task order and acceptance checks fixed. Record both successes and failures, full input tokens, review time and regressions on unrelated tasks. Publish the task fixtures and raw results alongside any comparison.

## 中文摘要

脚本从三个节点开始，只向 `labs` 增加直接子节点。每次检查 `guide` 输出是否连一个字节都没变，同时验证过宽的 `labs` 会明确报告超限。给 `guide` 本身增加子项或生效规则，会合理地改变输出。这项实验验证局部隔离和预算处理。若要判断实际节省多少 Token、是否提高成功率，还需要用相同模型和任务进行对照实验。
