# Independent Littleman review · 17 December 2026

## 1. Verdict

**Hold submission until the instructor can clone the reviewed revision.** The README clone failed. All 28 public cases and 39 new cases passed on the local interpreter. I found no in-bounds counterexample to a graded board.

Review scores out of 10 — interpreter **7**, graded boards **9**, harness **9**, fresh-clone reproducibility **5**, plugin and observability **7**, other rubric and defence requirements **8**.

The recorded comparison cannot establish the official pipe shift order. All 61 graded-board cases finished at identical ticks under both rules I tested.

## 2. Findings

Reviewed commit `90760ada6e203b119753ba608b257f12e37b4217`. Commands below run from `littleman/` in a disposable clone unless stated otherwise. `C=../reviews/codex-2026-12-17/cases` locates the review fixtures. After `uv sync`, I ran the CLI with `UV_OFFLINE=1` and a writable temporary uv cache. Output excerpts omit unrelated lines.

### 1. Blocker — the documented repository could not be cloned

**Where** — `README.md:26`, `littleman/runs/runner/events.jsonl:2`. The course requires the assigned repository and a fresh install from it. From an empty directory, the exact README command reached GitHub and exited 128. The recorded runner launch names a private repository under the student's account. Its remote HEAD matches the reviewed commit. A private repository can also return this error for a caller without access. [Submission and assessment](../../littleman/ai-coding-workflow-assignment.md#submission-and-assessment)

```text
$ git clone https://github.com/KSE-AI-Agentic-School/asmt2-obodnazar.git asmt2-target
remote: Repository not found.
fatal: repository 'https://github.com/KSE-AI-Agentic-School/asmt2-obodnazar.git/' not found
$ git ls-remote https://github.com/obodnazar/asmt2-obodnazar.git HEAD
90760ada6e203b119753ba608b257f12e37b4217	HEAD
```

**Impact and smallest fix** — Access precedes every grading row. Verify that the assigned repository contains this revision and that the instructor can clone it. If the instructor accepts the personal repository, give them access and use that exact URL in the README and submission. The remaining fresh-clone checks below used a clean clone of the local Git commit.

### 2. Major — the full-pipe probe cannot establish the shift order used to accept the boards

**Where** — `littleman/conformance/README.md:25`, `README.md:163`, `littleman/src/lm/machine.py:144`. The runner scans backwards so a value can enter a cell vacated during the same shift. I substituted a start-of-tick vacancy check in memory, keeping every other instruction and phase identical. The entire recorded observable result for `pipe-burst` survives the substitution. The receiver sends between reads, giving the values time to catch up. Two consecutive sends down a three-cell output pipe distinguish the rules. [Official tick order](https://icfpcontest2026.com/language-reference#fine-print) · [Review probe](cases/shift_probe.py)

```text
$ PYTHONPATH=src .venv/bin/python "$C/shift_probe.py"
cascade pipe-burst [1, 2, 3, 4] [13, 15, 17, 19] halted 19
cascade consecutive sends [1, 1] [5, 6] halted 6
cascade reverse-a-list 26/26 passed max ticks 7250
cascade memory 12/12 passed max ticks 464750
cascade matmul 23/23 passed max ticks 505899
snapshot pipe-burst [1, 2, 3, 4] [13, 15, 17, 19] halted 19
snapshot consecutive sends [1, 1] [5, 7] halted 7
snapshot reverse-a-list 26/26 passed max ticks 7250
reverse-a-list different finish ticks 0
snapshot memory 12/12 passed max ticks 464750
memory different finish ticks 0
snapshot matmul 23/23 passed max ticks 505899
matmul different finish ticks 0
```

**Impact and smallest fix** — All three graded boards store values in pipe rings. Reverse D2 explicitly relies on this probe, as does Memory's acceptance rationale. The uncertainty affects confidence in those decisions. Changing the shift rule left the verdict and finish tick identical for all 22 public and 39 new cases on the three graded boards. Amend the claim and record the second output tick for the consecutive-send board below in the official editor before treating the rule as settled. The existing pipe-timing comparison still meets the course minimum.

```text
+-----+   +-+
|@1ssH|>->|O|
+-----+   +-+
```

### 3. Major — valid pipes attached to ordinary room corners disappear or fail to load

**Where** — `littleman/src/lm/parser.py:324` discards a source on a corner. Line 285 rejects a destination on a corner. The reference's own valid-pipes illustration shows ordinary rooms joined along their top and bottom borders at the corners. The reference separately restricts corners on a display. [Official pipe examples](https://icfpcontest2026.com/language-reference#pipes)

```text
$ uv run lm run "$C/corner-source.man" --input ""
stop reason: runtime-error:no-pipe@2,11
ticks: 2
$ uv run lm run "$C/corner-dest.man" --input ""
stop reason: load-error:pipe-into-corner@3,8
```

**Impact and smallest fix** — Local runner, including other boards using the required send/receive features. All submitted pipes use side attachments. Accept ordinary corner endpoints and derive the attachment side from the departure or arrival direction so that `U` has a defined heading. Add both examples as regressions.

### 4. Major — saved verification commands lose argument boundaries

**Where** — `plugins/littleman-loop/scripts/runlog.py:560`, `littleman/runs/reverse-a-list/verify/V5.txt:1`, `littleman/runs/matmul/verify/V1.txt:1`. Joining arguments with spaces loses the quotes around a case name, an input stream, or a shell script. The command below is the literal saved Matrix Multiply V1 command. It originally passed. Replaying it fails in argument parsing. Reverse V5 has the same defect in the exact three-list run cited in the README. V11's saved `bash -c` loop also loses its enclosing quotes. [Evidence requirement](../../littleman/ai-coding-workflow-assignment.md#evidence-to-collect-during-steps-2-and-3)

```text
$ uv run lm case boards/matmul.man --task matmul --case 2x2 warm up
lm: error: unrecognized arguments: warm up
$ uv run lm case boards/matmul.man --task matmul --case '2x2 warm up'
PASS  matmul / 2x2 warm up  (1 round(s), 3179 ticks)
```

**Impact and smallest fix** — Verification reproducibility for Reverse, Memory, Matrix Multiply and the runner trace. The saved board hashes and outputs are available. Record argv as JSON and use `shlex.join(command)` for the displayed POSIX command. Supply corrected copyable commands in the README for historical examples, especially Reverse V5. Preserve the original events.

### 5. Major — invoking the workflow again mixes a new run with the accepted run

**Where** — `plugins/littleman-loop/scripts/runlog.py:478`, `:299` and `:311`. The task slug is the log directory. On a fresh clone of a finished submission, a second start appends to the historical task. The summary takes the first start and the most recent finish, even when that finish belongs to the previous run. I ran the workflow's logging entry points in the disposable clone after verifying the submitted artifacts. [Fresh-checkout workflow requirement](../../littleman/ai-coding-workflow-assignment.md#step-1-create-your-plugin-marketplace-workflow-and-skills)

```text
$ python3 ../plugins/littleman-loop/scripts/runlog.py start reverse-a-list --brief ai-coding-workflow-assignment.md --goal 'review replay'
runlog: task reverse-a-list started (E126, 20 earlier events of this session copied in); live status in runs/reverse-a-list/STATUS.md
$ python3 ../plugins/littleman-loop/scripts/runlog.py summary
runlog: trace in littleman/runs/reverse-a-list/TRACE.md
$ head -8 runs/reverse-a-list/TRACE.md
[excerpt] - Plugin: littleman-loop 0.1.3 · digest cb5b6843c48e · git 57552395…
[excerpt] **Verdict: accepted** …
```

The new start recorded version 0.1.4 and had run zero checks. On this direct CLI start, the imported prelude even included the old Matrix Multiply session (`_unassigned/E98–E117`). **Impact and smallest fix** — Plugin reproducibility and attribution on a grader rerun of any task. Allocate a fresh run directory on repeat invocation, scope prelude import to the launching session and render the verdict from that run alone.

### 6. Major — invalid room layouts can appear to execute successfully

**Where** — `littleman/src/lm/parser.py:139` skips candidate corners inside already claimed rectangles, and line 206 silently filters out a spawn outside any room. The textbook forbids nested or overlapping rooms and requires a worker to start inside a room. The outer worker in the fixture halts normally despite a complete second rectangle inside its room. [Official textbook](https://icfpcontest2026.com/textbook) · [Assignment runner requirements](../../littleman/ai-coding-workflow-assignment.md#step-2-build-a-local-littleman-runner-with-visualization)

```text
$ uv run lm run "$C/nested.man" --input ""
stop reason: halted
ticks: 2
$ PYTHONPATH=src .venv/bin/python "$C/runner_edges.py"
outside spawn: halted 1
```

**Impact and smallest fix** — Invalid-board reporting and fresh boards tested by the runner. All submitted layouts have disjoint rooms and interior spawns. Validate room intersections and the location of every spawn before constructing the machine. Return a location-bearing load error for either invalid placement.

### 7. Minor — the Matrix Multiply decision still resolves V3 to the wrong verification

**Where** — `littleman/runs/matmul/TRACE.md:28`, `plugins/littleman-loop/scripts/runlog.py:323`. The README correctly identifies the race and the V18 rerun. The historical D3 evidence lookup resolves the first V3, E71, while the file at V3 belongs to E87. The same trace's opening verdict says zero human interventions, although its human-interventions section counts E28. The notes acknowledge both discrepancies. Runner E213/E222 are likewise agent observations rendered as human observations, as the README explains. [Course trace and attribution criteria](../../littleman/ai-coding-workflow-assignment.md#how-board-scoring-works)

```text
$ rg -n 'Evidence `V3`|HUMAN: продовжуй' runs/matmul/TRACE.md
28:- Evidence `V3`: V3 tick budget: 16x16x16 …
61:- `E28` 2026-12-17T13:44:26+02:00 HUMAN: продовжуй
$ head -1 runs/matmul/verify/{V3,V18}.txt
[V3]  $ uv run lm cases boards/matmul.man --task matmul --cases cases/generated/matmul-s404.json
[V18] $ uv run lm cases boards/matmul.man --task matmul --cases cases/generated/matmul-max.json
```

**Impact and smallest fix** — Matrix Multiply observability and autonomy, runner attribution. Cite **E87 + V3.txt** for held-out, **E134 + V18.txt** for budget and **E28** for the single “continue” message. Add a linked erratum alongside the verdict, and have the renderer flag ambiguous historical IDs. The 0.1.4 exclusive-file reservation addresses future verification-ID collisions.

### 8. Minor — the advertised free-input defence example exits with a failure status

**Where** — `README.md:84`, `littleman/src/lm/harness.py:128`. The example prints the correct reversal, then waits for another count. Stall detection returns exit 4 at tick 279 with the label `tick-cap`, although the configured cap is 5,000,000. A shell using `set -e` stops here. The graded case driver correctly accepts the stream at its final expected value. [Defence requirement](../../littleman/ai-coding-workflow-assignment.md#submission-and-assessment) · [Official grading rule](https://icfpcontest2026.com/grading#test-cases)

```text
$ uv run lm run boards/reverse-a-list.man --input "3 8 -2 4"
output: 4 -2 8
output ticks: 82 158 224
stop reason: tick-cap
ticks: 279
detail: stalled: every live man is blocked and no pipe or I/O can move
```

**Impact and smallest fix** — README and live defence for streaming boards. Document the expected exit 4 beside the free run. A checked demonstration with fresh input can use the included review case. Both commands below returned zero.

```text
$ uv run lm case boards/reverse-a-list.man --task reverse-a-list --cases "$C/reverse-a-list.json" --case 'lengths 16-1'
PASS  reverse-a-list / lengths 16-1  (2 round(s), 2476 ticks)
$ uv run lm view boards/reverse-a-list.man --task reverse-a-list --cases "$C/reverse-a-list.json" --case 'lengths 16-1' -o views/review.html
PASS  reverse-a-list / lengths 16-1  (2 round(s), 2476 ticks)
wrote views/review.html (2477 frames)
```

Open the view at tick **2,381**. The last value of the first list, −845835, is still in the output pipe. Step once to see output 16 and the release of the second list, then once more to see its count enter the input pipe. This shows why testing the ring across round boundaries mattered in [Reverse D2](../../littleman/runs/reverse-a-list/TRACE.md#decisions-and-the-evidence-behind-them).

### 9. Minor — README paths and revision links need correction

**Where** — `README.md:13`, `:19`, `:41` and `:68`. Claude Code 2.1.325 wrote the local settings at the Git root. The run-log test command assumes that same root while the preceding setup leaves the reviewer in `littleman/`. The board index also says all four boards have a generator. The plugin link opens the current folder, and the version is plain text. The assignment asks for a link to the revision. [Course submission checklist](../../littleman/ai-coding-workflow-assignment.md#submission-and-assessment)

```text
$ ls -d ../.claude/settings.local.json .claude/settings.local.json
ls: .claude/settings.local.json: No such file or directory
../.claude/settings.local.json
$ python3 -m unittest discover -s plugins/littleman-loop/tests
ImportError: Start directory is not importable: 'plugins/littleman-loop/tests'
$ python3 -m unittest discover -s ../plugins/littleman-loop/tests
Ran 13 tests … OK
$ ls -1 boards/gen
matmul.py
memory.py
reverse-a-list.py
$ rg -n '/(tree|commit)/[[:xdigit:]]{7,40}' ../README.md
(no matches)
```

**Impact and smallest fix** — Plugin installation instructions and reviewer navigation. Give the observed settings location, fix the test path, and attribute generators to the three graded boards. Link the plugin version to its directory at the actual commit. Triangle's committed board runs.

### 10. Minor — two interpreter limits differ from the language

**Where** — `littleman/src/lm/parser.py:372`, `littleman/src/lm/machine.py:104`. A valid literal containing 4,301 zeros fits in either direction, yet Python's decimal conversion limit raises an uncaught exception. The live-worker cap is checked after a split but skipped at startup. A board containing 65,537 separate single-worker rooms advances a tick. [Official literal rules](https://icfpcontest2026.com/language-reference#fine-print) · [Official worker limit](https://icfpcontest2026.com/split)

```text
$ PYTHONPATH=src .venv/bin/python "$C/runner_edges.py"
4301 zeros: ValueError Exceeds the limit (4300 digits) for integer string conversion: value has 4301 digits; use sys.set_int_max_str_digits() to increase the limit
initial worker limit: 1 65537 None
```

**Impact and smallest fix** — General interpreter only. The graded boards have 2, 2 and 6 workers and short constants. Validate significant decimal digits in each direction before conversion, including the all-zero case. Enforce the live-worker limit when initializing spawns.

### 11. Minor — the Memory reference checker can approve outputs assigned to the wrong round

**Where** — `littleman/src/lm/reference.py:200`. Two rounds each read an untouched cell. Expected streams must be `[0]` and `[0]`. The checker accepts `[]` and `[0,0]` because it flattens both sides, which changes when round two unlocks. This helper checks case data. The CLI uses the supplied per-round expectations directly. [Official round boundaries](https://icfpcontest2026.com/grading#round-based)

```text
$ PYTHONPATH=src .venv/bin/python "$C/runner_edges.py"
misplaced Memory output accepted: True
```

**Impact and smallest fix** — Trust in generated Memory fixtures. Keep one 100-cell state per case and compare each round's reads to that round's expected output. The submitted public file matched the published data.

## 3. What I checked and found correct

- **Board execution.** `uv run lm report` reproduced the committed report byte for byte. Triangle passed 6/6, Reverse 8/8, Memory 7/7 and Matrix Multiply 7/7. The three graded public inputs and outputs independently matched the official JSON after normalizing integer strings and single-round wrappers. Each graded generator reproduced the committed board byte for byte. [Published Reverse](https://icfpcontest2026.com/problems/reverse-a-list) · [Memory](https://icfpcontest2026.com/problems/memory) · [Matrix Multiply](https://icfpcontest2026.com/problems/matmul)
- **Independent inputs.** I computed expected streams using list reversal, a persistent 100-element array, and row-by-column dot products, independently of `lm.reference`. To replay, run `uv run lm cases boards/$t.man --task "$t" --cases "$C/$t.json"` for each task below.

| Task | New cases | Inputs exercised | Largest observed tick |
|---|---:|---|---:|
| Reverse | 18/18 | Every length 1–16, 1–3 gated rounds, 48 values in three full lists, zero, repeats and ±1,000,000 | 7,250 |
| Memory | 5/5 | Minimum 2 tokens, 1,000-token reads and mixed operations, all addresses, reads after overwrite, negative/positive limits, zero, empty-output round followed by readback | 464,750 |
| Matrix Multiply | 16/16 | Every dimension value 2–16, rectangular shapes, mixed signs and zeros, 515-token full input, alternating output columns of −156,816 and +156,816 | 504,747 |

- **Why the boards fit.** Reverse holds at most 16 values in a ring with capacity 25. Memory maintains 100 values with capacity 121 and keeps the stored value separate from the packed opcode/address. Matrix Multiply's real B entries have magnitude at most 99, distinct from its row/end markers. Each product has magnitude at most 9,801, distinct from the ±1,000,000 control tokens. Accumulators use a separate ring. Its A and B rings have capacities 273 and 321 for maximum occupancies of 256 and 289. The independently recomputed minimum Manhattan routing margins were 4, 7 and 9 respectively, so no graded routing choice needs the tie-break. The full-size all-positive B run also reproduced the logged 517,035 ticks. As a scope check, I fed two successive 2×2 identity products to one machine: the second round produced nothing and stalled at tick 3,458. The official matrix task gives one pair of matrices per case, so this does not establish a private-case failure. Reverse explicitly requires successive lists. [Pipe targeting](https://icfpcontest2026.com/language-reference#pipe-targeting) · [Matrix input contract](https://icfpcontest2026.com/problems/matmul)
- **Interpreter.** I checked signed 64-bit wrap, floored division and signed remainder (including zero divisors), negation, bitwise and shifts, direction changes including uppercase V, sign/low-bit turns, walls, `Y` birth order and registers, same-cell/swap collisions, row/column backtick pairing, pipe length/bends/blocking, broadcast atomicity and multi-input selection. The published instruction set gives slash its division meaning and lists no mirror instruction. The shift → output/input → execute → move sequence, startup ordering on the recorded probe, 3×3 I/O direction checks and output flushing agree with the cited evidence. All 106 runner tests passed. Nearest-pipe targeting, backpack-driven loops and Matrix Multiply's backpack shifts are important dependencies beyond the ten editor observations. [Language reference](https://icfpcontest2026.com/language-reference) · [Split](https://icfpcontest2026.com/split)
- **Grading.** Each case starts fresh, comparisons occur on emission, and releases preserve machine state. A write-only final round can pass at tick zero. With the repeating `at-revisit` board, expecting `[7]` passed at tick 6, expecting `[7,6]` failed at tick 14, and a free run to tick 22 emitted `[7,7,7]`. Later output after the final match is correctly ignored. I found no more-lenient CLI pass rule for a valid task case. [Official grading](https://icfpcontest2026.com/grading#round-based)
- **Fresh clone and defence.** In a clean clone of the reviewed commit, both documented marketplace/install commands succeeded with an isolated Claude configuration. `claude plugin list` reported 0.1.4 enabled. `uv sync` succeeded, the documented “mixed sizes” case returned 828 ticks, and both documented HTML views were generated. I opened the actual Reverse HTML from disk in headless Chrome, advanced from tick 0 to 1, selected a five-cell pipe and jumped to the final output, `5 4 3 2 1 | -14 7 0 -7 |`. The seed-7 Memory README example passed 40/40 offline. The plugin tests passed 13/13 with the corrected path.
- **Trace audit.** I matched the README's cited IDs against event, decision and verification records, checked the archived board snapshots against their recorded SHA-256 values, and recomputed all five plugin digests from the recorded Git revisions. The three verifier collections contain 10, 10 and 84 distinct cases as claimed. The graded logs record the workflow and the named verifier being invoked. Reverse and Memory have zero recorded human interventions after launch. Matrix Multiply records one human continuation. Runner E152/E155 describe the same approval, and the later README approval exists at unassigned E22. The IDs exist. The interpretation and replay exceptions are above. [Saved runs](../../littleman/runs/)

## 4. What I could not check

- I read the official language reference, textbook, grading page, split rules and public task constraints from their first-party page text and JSON. No finding depends solely on the repository's language summary. I did not load the official editor or download its binary. The course's eight private cases per graded task and the official results for these boards remain unverified.
- The historical editor evidence gives selected values, output ticks and stop observations. It does not establish full internal-state agreement on every tick. In particular, `littleman/conformance/README.md:28` compares a pause at 64 with a local cap at 30, line 55 acknowledges that swaps and halted-worker contact were not probed, and the literal example observes the final load rather than all intermediate registers. The conformance headline should describe the observations actually compared. [Saved comparison](../../littleman/conformance/README.md)
- I verified the local plugin install and exercised its logging commands. A new model-driven workflow would require an inference session, excluded by the review's no-paid-API constraint. The prior workflow invocations are visible in the event logs. I could verify the personal remote's HEAD, but not instructor access to the assigned URL.
