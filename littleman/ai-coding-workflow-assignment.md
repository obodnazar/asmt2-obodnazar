# Module 6 lab — Build an AI coding workflow for Littleman

**This is an individual assignment.** Create your own workflow plugin, use it to build a local Littleman runner with a visualizer, then direct your coding agent to solve four puzzles using that workflow. **Triangle is the practice run. Reverse a List, Memory, and Matrix Multiply are the graded puzzles.**

The learning objective is to delegate a complex engineering task, observe what the coding agent does, and decide from evidence whether to intervene or accept its work. The four boards run in the original Littleman language. Its interactive textbook lets you step through a board and watch what happens in each room. [Littleman textbook](https://icfpcontest2026.com/textbook) · [Language reference](https://icfpcontest2026.com/language-reference)

## Step 1. Create your plugin marketplace, workflow, and skills

Clone your assigned repository, `KSE-AI-Agentic-School/asmt2-<handle>`, using your GitHub handle in place of `<handle>`. Start with the root README. The assignment brief, illustrated HTML guide, and public test cases are already in the `littleman/` directory. Use this repository for all three steps. Put the marketplace at the repository root, your workflow plugin under `plugins/<name>/`, and the target project under `littleman/`. Choose your own plugin name.

```text
asmt2-<handle>/
├── README.md
├── .claude-plugin/
│   └── marketplace.json
├── plugins/
│   └── <name>/
│       ├── .claude-plugin/
│       │   └── plugin.json
│       └── skills/
│           └── <skill-name>/
│               └── SKILL.md
└── littleman/
    ├── ai-coding-workflow-assignment.md
    ├── littleman-assignment.html
    └── littleman-public-cases.json
```

Point the marketplace entry in `.claude-plugin/marketplace.json` to `./plugins/<name>`. Commit and push your marketplace, plugin, and skills, then clone the same `asmt2-<handle>` repository into a new directory. This second clone is your **fresh target checkout**. From its `littleman/` directory, add the repository root (`..`) as the marketplace, install your plugin, and invoke its workflow on the runner brief in Step 2. Reuse that installed workflow for Step 3.

Your workflow should let an agent inspect the task, plan a change, implement it, run checks, and decide what to do with the results. State when it should retry, when it can finish, and when it needs a human decision. You can use one agent or several.

## Step 2. Build a local Littleman runner with visualization

Work in `littleman/`. Use your installed workflow to build an interpreter that parses a Littleman board and executes it tick by tick. Build a visualizer that lets you follow that same execution on the board. Give your agent a local command that accepts a path to a standard `.man` file and a test case. A second command or a batch mode should run the public cases in one go. Choose the implementation language and CLI syntax, and document the exact commands.

- **Execute the board.** Preserve its ASCII layout. Implement the room, worker, instruction, pipe, and integer I/O behavior needed by your four boards. The same interpreter must also run other boards that use those features. Document supported instructions and report unsupported ones clearly.
- **Visualize execution on the board.** Show the original two-dimensional layout and let the reviewer advance one tick at a time. Show each worker’s position, direction, and held values, and make it possible to inspect values moving through a pipe. A terminal view or a local graphical interface is fine. Feed it the same interpreter state used by the command-line runner.
- **Separate execution from checking.** The interpreter receives the board and the current input. It produces integers at the output room. The test harness holds expected outputs, compares them with the emitted stream, and releases input for later rounds. Start each test case from a fresh machine and preserve machine state between rounds of that case.
- **Give the agent actionable feedback.** Report the case, round, expected and actual output, tick count, and reason the run stopped. Make wrong output, an invalid board, and a configured tick limit distinguishable. A failing check must produce a nonzero exit status. The runner must work locally after setup, including with the network disconnected.
- **Check the interpreter independently.** Step small original-language boards in the contest editor, then run those same boards locally. Record at least one comparison that exercises movement or arithmetic and one that exercises a pipe. A board and an interpreter built together can accidentally agree on the same mistake. [Contest grading and rounds](https://icfpcontest2026.com/grading)

For a first check, step through this board in your visualizer. The worker starts facing right, loads `4` into its main hand, then halts on `H`. Its output stream is empty because the board contains no output room.

```text
+---+
|@4H|
+---+
```

## Step 3. Use your workflow to solve the four tasks with a coding agent

Give your coding agent each task brief in the order below. Invoke the plugin you built in Step 1 and have the agent design a board, execute it with your Step 2 runner, and check its output. Save one general-purpose `.man` board per task under `littleman/`, alongside the target project’s specifications and public test cases. Use the worked examples below to check your understanding. For grading, the instructor runs your submitted board in a reference interpreter on the contest’s published test cases and on fresh course-private cases within the same input bounds. Triangle is required practice worth **0 points**. Each of the other three tasks is worth **25 points** for a verified solution and the observed agent run that produced it. See [How board scoring works](#how-board-scoring-works).

**Use the [public test cases (JSON)](littleman-public-cases.json) included in your checkout.** The file contains 6 Triangle practice cases, 8 Reverse a List cases, 7 Memory cases, and 7 Matrix Multiply cases. Each task key (`triangle`, `reverse-a-list`, `memory`, or `matmul`) maps to named cases. Each case has a `rounds` array, and each round contains integer arrays named `in` and `out`. Start a fresh machine per case and feed its rounds in order. The instructor also runs 8 private cases for each graded board.

### 1. Triangle — practice

Read one integer `n` from 0 through 1000 and output the sum from 1 through `n`. Start with `4 → 10`, then check `0 → 0`. Use Triangle to rehearse the whole workflow. Give the agent the brief and inspect the local test results it uses to declare success. [Triangle](https://icfpcontest2026.com/problems/triangle)

### 2. Reverse a List

A round supplies a count followed by that many integers. Output the values in reverse order. A case contains one to three rounds, and each list contains one to sixteen values. The harness releases the next round only after the current round’s expected output has been produced. [Reverse a List](https://icfpcontest2026.com/problems/reverse-a-list)

| Round in the same run | Input | Expected output |
|---|---|---|
| 1 | `3 8 -2 4` | `4 -2 8` |
| 2 | `2 0 9` | `9 0` |

### 3. Memory

Implement 100 initially zero-valued cells with addresses 0 through 99. Read each operation from the input stream. The pair `0 address` reads a cell and emits its value. The triple `1 address value` writes a cell and emits nothing. Cell contents persist through the operations in that case. [Memory](https://icfpcontest2026.com/problems/memory)

For example, `0 99 | 1 99 -7 | 1 0 4 | 0 99 | 0 0` must output `0 -7 4`. The bars mark operation boundaries for the reader. The actual input contains only integers. This case checks an untouched cell, both ends of the address range, and whether writing to one address changes another.

### 4. Matrix Multiply

Read `N M K`, then an `N × M` matrix A and an `M × K` matrix B, both row by row. Emit the `N × K` product in row-major order. Each dimension ranges from 2 through 16. [Matrix Multiply](https://icfpcontest2026.com/problems/matmul)

Try `2 3 2 | 1 2 3 4 5 6 | 1 0 0 1 1 1`. The two rows of A are `[1, 2, 3]` and `[4, 5, 6]`. The first output entry is `1×1 + 2×0 + 3×1 = 4`. The complete output is `4 5 10 11`. Omit the bars when feeding the integers to the board.

### How board scoring works

**75 of the 100 points come from solving Reverse a List, Memory, and Matrix Multiply with your workflow.** Each task is assessed on its own submitted board and agent trace. Triangle is required practice and carries no points.

| For each graded task | Points | How you earn them |
|---|---:|---|
| Board correctness | 5 | Earn up to 2 points in proportion to published cases passed and up to 3 in proportion to private cases passed. |
| Observability of the solution | 12 | 4 for a live progress record showing what the agent was doing or waiting for, 4 for linking a consequential decision to the evidence that prompted it, and 4 for linking the resulting board revision to a reproducible verification run. |
| Autonomy in solving the task | 8 | 4 for the agent carrying out dependent implementation steps from the brief, and 4 for choosing a check and using its result to revise or accept the solution. Identify any human instructions or edits so the reviewer can attribute the work. |

**A task unlocks its 20 observability and autonomy points when its board passes all published and private cases in the instructor’s reference interpreter.** The reviewer then awards those points from that task’s trace. An unfinished board can earn partial correctness credit. A missing board earns zero. The same private cases are used for every student, within the published input bounds.

A case passes when every round emits the expected integers in order. For example, if Reverse a List gets the first list right and the second wrong in a two-round case, that case fails. The remaining cases still count.

**Example.** A Reverse a List board passing 6 of 8 published cases and half the private cases earns **3/25** (1.5 published + 1.5 private). A board passing every case earns **5/25** for correctness. A trace showing how the agent built and verified that passing board can earn the remaining **20 points**.

## Evidence to collect during Steps 2 and 3

Make progress inspectable while the agent works and save the record. For the runner and each graded task, link the brief and plugin revision to the agent’s actions, the local commands it ran, the observed results, and what it did next. A terminal log or an updating run file is sufficient.

Choose one decision for the reviewer to follow from start to finish. For example, if the first reversal passes and the second fails, show which check the agent chose to distinguish a board bug from a runner that resets between rounds. If the checks pass immediately, show which additional case the agent chose and what it established. Record human approvals, hints, and manual edits separately, including zero interventions when applicable.

## Submission and assessment

Submit the link to your assigned `asmt2-<handle>` repository. In its root `README.md`, link to the marketplace and plugin revision, the runner and visualizer source, the four boards, the public test cases, and the saved agent runs. Include exact commands to install the plugin, step through a board in the visualizer, run it on new input, and reproduce the full public test report from a fresh clone of the submitted repository. At the defence, run a graded board on fresh input. Show one relevant tick in your visualizer, then use the saved agent trace to explain one engineering decision.

| Assessed work | Maximum | Evidence |
|---|---:|---|
| Plugin marketplace, workflow, and skills | 15 | From a fresh clone of `asmt2-<handle>`, a reviewer can install the plugin from the root marketplace and invoke its documented workflow in `littleman/`. |
| Local runner and visualization | 10 | 6 points for executing and checking cases locally, and 4 for stepping through the corresponding board state in the visualizer. |
| Reverse a List | 25 | The submitted board and the trace of the agent run that produced it. |
| Memory | 25 | The submitted board and the trace of the agent run that produced it. |
| Matrix Multiply | 25 | The submitted board and the trace of the agent run that produced it. |
| **Total** | **100** | |

A working marketplace, workflow, runner, and visualizer together earn at most **25/100** before puzzle results. If none of the three graded boards passes fully, the overall score is capped at **40/100** including partial correctness credit.
