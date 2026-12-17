# Independent review brief · Codex (Astra) · 17 Dec 2026

You are reviewing a finished course assignment that is about to be submitted. A Claude Code agent produced most of it: an interpreter for the esoteric 2D language **Littleman**, and three graded boards (programs) written in that language. The agent worked through a plugin, and that plugin is part of what is graded too. Your job is to find what is **wrong or will cost points** before the instructor does. Claude has already reviewed this work, so do not rely on its conclusions. Form your own view from the code, the spec and what you can run.

## Ground truth, in this order

1. The brief: [`littleman/ai-coding-workflow-assignment.md`](../../littleman/ai-coding-workflow-assignment.md), with its HTML version [`littleman/littleman-assignment.html`](../../littleman/littleman-assignment.html). Read the grading table and the defence requirements.
2. The official Littleman pages: <https://icfpcontest2026.com/language-reference>, <https://icfpcontest2026.com/textbook> and <https://icfpcontest2026.com/grading>. Reading them is allowed. Do **not** download `littleman.wasm` or any other binary.
3. Only if you have no network: our own summary, [`plugins/littleman-loop/skills/spec-check/reference/language.md`](../../plugins/littleman-loop/skills/spec-check/reference/language.md). Mark every finding that rests on this summary alone, because the summary itself may be wrong.

`~/Desktop/Second Brain/AGENTS.md` belongs to a different course. Ignore it for this review.

## Why this matters

The instructor runs the three boards in the **official reference interpreter**, on the public cases and 8 **private** cases per task. For each task, 20 of its 25 points unlock only if the board passes *every* case. Every check in this repo ran on **our own** interpreter, which the agent wrote. Ten small probe boards were compared tick by tick with the official editor; see [`littleman/conformance/README.md`](../../littleman/conformance/README.md). No graded board has been run in the official interpreter. The most expensive possible mistake is therefore a rule where our interpreter and the official one disagree, and a board that depends on it.

## What to review, most important first

1. **Interpreter against the spec**, in `littleman/src/lm/`, mainly `machine.py` and `parser.py`. Read the official language reference yourself and look for any divergence:
   - integer semantics: 64-bit wrap, how `/` and `%` handle negatives, `N`, `&`, `|`, `~`;
   - movement and turns: `> < ^ v V X`, mirrors and splits (`Y`, `S`/`R`/`U`, `x`), what happens at walls;
   - backtick literals;
   - pipes: how a pipe is recognised, minimum length, the nearest-pipe rule and its tie-break, the shift order of a full run, blocking `r`/`s`;
   - the tick order: pipes shift, then I/O, then execute in creation order, then move;
   - spawn order, collisions, halting, and the 3×3 I/O rooms;
   - rounds and withheld input, and the "first complete correct output" pass rule.

   For each divergence, say which boards it could break.
2. **Each graded board against its task constraints**: `littleman/boards/{reverse-a-list,memory,matmul}.man`, each produced by `littleman/boards/gen/*.py`. Do they rely on anything the editor comparison did not confirm? Check every input edge the brief allows: sizes, value ranges, negatives, zeros, maximum totals, and multiple rounds. Try to break them with `uv run lm cases <board> --task <task> --cases <your.json>` or `uv run lm run <board> --input "..."`, from `littleman/`.
3. **The harness**, in `littleman/src/lm/harness.py` and `reference.py`. Does it decide pass or fail exactly as the official grading page does, including withheld input across rounds, extra output, and output after the expected values? A harness that is more lenient than the official one would hide failures.
4. **Reproducibility from a fresh clone.** Follow the root `README.md` exactly: install the plugin, run a board, open the visualizer, and reproduce `uv run lm report`. Note any command that fails or any README claim that is not true.
5. **Plugin and observability**, in `plugins/littleman-loop/`: the skills, `agents/board-verifier.md`, `hooks/hooks.json` and `scripts/runlog.py`. Do the "Review the agent runs" sections in the README match what `littleman/runs/<task>/TRACE.md` and `events.jsonl` actually show? Is anything mislabeled, such as agent work counted as human work or the reverse? Is any evidence id cited in the README missing or wrong?
6. Anything else that would lose points under the grading table.

## Rules

- **Read-only for the work itself.** Do not edit anything under `littleman/` (boards, generators, interpreter, runs or cases) or under `plugins/`. A manual edit to a board or to a run log would contaminate the graded agent trace. If you want to propose a fix, describe it in the review.
- Put scratch files, such as your own case JSON, under `reviews/codex-2026-12-17/cases/`.
- Write the review to `reviews/codex-2026-12-17/REVIEW.md`. Commit only the files in `reviews/codex-2026-12-17/`, locally. **Do not push.**
- Install nothing beyond `uv sync` in `littleman/`. Spend no money and use no paid API.

## Format of REVIEW.md

1. **Verdict, at most 5 lines:** would you submit this as it is? Give a score out of 10 for each of the six areas above.
2. **Findings**, most severe first. Each one has:
   - **Severity:** blocker (may fail a public or private case, or the grader cannot reproduce something), major (costs points), or minor.
   - **Where:** `file:line`.
   - **What is wrong**, with evidence: the spec quote or URL, plus the exact command you ran and its output.
   - **Which boards or grading rows it affects.**
   - **The smallest fix you would suggest.**
3. **What you checked and found correct**, briefly, so we know what was covered.
4. **What you could not check**, and why (for example, no network or no official interpreter).
