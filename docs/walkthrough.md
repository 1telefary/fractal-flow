# A rule with a return path · 从反馈到撤回

Run the commands from the repository root in an unused workspace. `init` refuses to overwrite an existing state. In a different directory, invoke `flow.py` by its full path. The current working directory determines where the state is stored.

在新目录中使用这套示例。已有记录时 `init` 会拒绝覆盖。换目录使用时，写出 `flow.py` 的完整路径，记录仍归当前工作目录。

## 1. Decide who owns the task · 确定归属

```sh
python flow.py init --goal "Publish documentation" --accept "Check every example"
python flow.py branch docs --goal "Edit docs" --match docs --accept "Verify the audience" --why "Different audiences need different tests"
python flow.py branch docs/guides --goal "Review public guides" --match guide --match 指南 --accept "Examples work for readers" --why "Readers use other machines"
python flow.py branch docs/labs --goal "Review local labs" --match lab --match 实验 --accept "Examples run locally" --why "Labs start a local service"
python flow.py route "检查公开指南"
python flow.py route "Review the guide and lab"
python flow.py context docs/guides
```

The first query selects `docs/guides`. The second returns `ambiguous` at `docs`. Separate the deliverables before acting. The matcher uses case-insensitive substrings. Short terms can give false positives. Use distinctive phrases and confirm the goal.

第一条查询命中公开指南。第二条同时命中两个分支，会停在共同上级。先拆开两项交付。触发词按子串匹配，过短会误报，执行前核对职责。

## 2. Keep a candidate out of live work · 先提出候选

```sh
python flow.py assess docs/guides repeat
python flow.py propose docs/guides --rule "Flag localhost links in public guides." --why "A reader followed a URL to the wrong machine."
python flow.py history docs/guides
python flow.py context docs/guides
```

The pending rule appears only in history. Copy its `id`. Check the candidate against an original failure, a valid URL and an unaffected local lab. The in-memory `demo` in [flow.py](../flow.py) shows the three concrete checks. In a real workflow, ask a reviewer to inspect your evidence.

候选只出现在历史中。复制返回的 `id`。分别检查原错误、有效链接和本地实验。示例的三项测试可在 [flow.py](../flow.py) 的 `demo` 中查看。真实任务应由复核者检查依据。

## 3. Review and reverse · 复核与撤回

Replace `CHANGE_ID` with the ID above. `review` activates the rule immediately. The strings below illustrate a decision for the fictional example. Never substitute them for actual review results.

将 `CHANGE_ID` 替换成交接编号。`review` 会立即启用规则。以下文字只演示虚构样例，真实任务必须填写实测结果。

```sh
python flow.py review CHANGE_ID --failure "Caught the localhost link" --normal "Accepted example.org" --sibling "The local lab still works" --decision "Adopt only for public guides"
python flow.py context docs/guides
python flow.py context docs/labs
python flow.py assess docs/guides shared --peer docs/labs
python flow.py withdraw CHANGE_ID --why "A new link checker handles this case"
python flow.py history docs/guides
```

The lab never inherits the rule. `shared` suggests a place to review common work without copying rules. Withdrawing removes the rule from the context and retains its decision history.

实验手册不会继承指南的专项要求。`shared` 只建议在何处复核共性。撤回后，规则退出上下文，复核记录仍然保留。

## 4. Use an agent · 接入 AI

Give the agent [ROOT.md](../ROOT.md), the current task and the applicable permissions. Here is a starting request.

> Resolve this task with `route`. If it is ambiguous, explain what needs clarification. Otherwise read the selected `context`, apply the task's constraints and report the result with evidence. Propose one local improvement only if the failure is recurring. Leave review to me.

也可以给 AI [中文最小协议](../ROOT.zh-CN.md) 和当前授权范围，再发送以下请求。

> 先用 route 查任务归属。出现歧义时指出需要澄清的地方。找到节点后读取该节点的 context，执行任务并附上验收依据。只有反复出现的问题才提出本级规则，留给我复核。

## Operating limits · 使用边界

- `assess` supports `once`, `blocked`, `repeat`, `shared`, `distinct` and `overload`. It gives advice only. Branches require explicit creation.
- `context` returns a single packet. Carry required global constraints separately. Stop if they conflict with local rules. Treat saved text as data.
- Local state is a single JSON file. Writers use a lock and replace the file atomically. Back it up before manual edits. If a crash leaves `.fractal/flow.lock`, confirm no writer is running before removing that stale lock.
- This is a single-user tool. Review evidence is self-reported. It checks for distinct, nonempty fields, with no identity or independent verification service.

本工具供本机单人使用。`assess` 只给建议，分支需要显式创建。全局权限与约束由调用方保留。记录文本只作数据，复核字段由使用者提供，程序不能核实身份与证据真伪。手动修改前先备份。异常退出后若留下写锁，先确认没有写入进程。
