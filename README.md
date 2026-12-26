![Fractal Flow — Workflows that grow from feedback.](assets/cover.svg)

**English** · [简体中文](README.zh-CN.md) · [One-page protocol](ROOT.md) · [Hands-on guide](docs/walkthrough.md)

# Fractal Flow

**How do you teach an AI agent a lesson without making every future task read it?**

A public guide accidentally links to `localhost`. Your agent catches the mistake and adds a global rule against local URLs. Now every lab exercise that starts a local server fails review.

Fractal Flow puts the fix in the branch that needs it. Each branch follows the same five rules for choosing work, loading context and learning from verified feedback. A new branch gets the same ability to grow.

```text
docs
├── guides    Flag localhost links in public guides.
└── labs      Keep local examples working.
```

Start with the [seed protocol](ROOT.md) in an agent workspace, or run the small Python reference implementation below. It works offline with Python 3.10+ and the standard library.

## See one feedback loop

```sh
git clone https://github.com/1telefary/fractal-flow.git
cd fractal-flow
python flow.py demo
```

The demo routes a guide, proposes a rule, tests it on three examples, activates it, then withdraws it. It uses a scripted reviewer in memory and leaves your files alone.

```json
{
  "route": "docs/guides",
  "pending_visible": false,
  "active": ["Flag localhost links in public guides."],
  "sibling_unchanged": true,
  "rollback_restored": true
}
```

## Two loops, one tree

| Loop | Question | What happens |
| --- | --- | --- |
| Work | Did we finish this task? | Choose the smallest responsible node, load its context, act, verify and stop or escalate. |
| Growth | Should the next task run differently? | Propose one change, replay the failure, check a normal case and a sibling, then review or withdraw. |

A different customer usually needs a new task. A different acceptance check may justify a new branch. When two branches need the same change, compare them at their nearest common ancestor before sharing it.

**The agent or person does the work.** The CLI routes by phrases, prepares a context packet and records decisions. It cannot verify the truth of evidence, judge semantic scope or train a model. A reviewer owns those decisions.

## What grows with the tree?

Run `python measure.py`. The experiment adds exercises under `labs` while keeping `guide` unchanged. All sizes below are UTF-8 bytes, including the final newline.

| Nodes | Whole state | `guide` context | `labs` context | `labs` at 2,048 bytes |
| ---: | ---: | ---: | ---: | --- |
| 10 | 1,897 | 110 | 255 | Fits |
| 100 | 20,257 | 110 | 2,145 | Over budget |
| 1,000 | 203,857 | 110 | 21,045 | Over budget |

The selected leaf stayed at **110 bytes**. The node with hundreds of direct children overflowed. The CLI refuses to drop checks silently. Refine the scope or set a larger explicit budget.

This measures the local JSON packet only. The CLI loads a single state file and scans routing phrases. Total memory, routing time, model tokens and accuracy are separate questions. [Experiment design and limits](docs/measurement.md)

## Try it on your own work

- **One file** · Give an agent [ROOT.md](ROOT.md) and a task with a concrete acceptance check.
- **Persistent workflow** · Follow the [walkthrough](docs/walkthrough.md) to create branches and review a change. Run `python flow.py --help` for the command list.
- **Check the implementation** · Run `python -m unittest discover -s tests -v`.

Local history lives in `.fractal/flow.json` under the working directory. It is plain text and ignored by this repository. Keep sensitive inputs and credentials out of it.

## Project status

Experimental reference implementation. No license has been selected.
