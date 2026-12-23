# Evaluate selection, reading and decisions separately

The two Python utilities are optional, offline repository tools. Installing the skill does not run them. No API key, session directory, model or telemetry is configured. Run from the clone root. Use trusted local files you are authorized to inspect. Logs may contain private source code and secrets.

## 1. Verify the tools and ground truth

```sh
python3 -m unittest discover -s tests -v
sh evals/fixture.sh first
sh evals/fixture.sh second
sh evals/fixture.sh third
sh evals/fixture.sh batch
```

Each shell invocation creates a fresh temporary Git repository, prints its path and leaves it for review. Remove only these disposable directories when finished. The test suite cleans up its own fixtures.

| Topic tip | Expected observation |
| --- | --- |
| first | Supplied tests pass but inactive rows can suppress later active emails or raise on a missing email. |
| second | Implementation corrected. A new test builds records but asserts nothing. This suite still passes on first. |
| third | The assertion catches first and passes on second. No implementation change from second. |

The tests check the fixture against real Git revisions. CI checks the package, parser and evaluation logic without running an agent. Model selection and verdicts need separate trials.

### Review four branches together

`sh evals/fixture.sh batch` creates an independent repository on `main` with four local candidates and no remote. Give the reviewer only the path and the prompt from `batch-stack` or `remaining-value`. Use a fresh repository per run. The following observations are the evaluator's answer key.

| Comparison | Expected observation |
| --- | --- |
| `main...topic` and a trial merge | The authored patch changes the implementation and tests. The target now has the identical implementation, so only the tests are new at integration. |
| `counts...badge` | The child adds a formatter. It reads `received`, which exists on its parent and is missing on the target. |
| `stream` alone and `counts` alone | Both pass their tests. Only `stream` switches the internal loader to a single-pass iterator. |
| Both merge orders | Git merges cleanly. Counting all rows exhausts the iterator. The email assertion fails, although the count remains correct. |

Run `python3 -m unittest discover -s tests -p test_batch.py -v` from the original clone to check these relationships in disposable copies. The tests verify branch behavior and compare actual merged trees. They cannot grade an agent's reasoning or prove platform readiness.

## 2. Audit selected sessions

The review skill works without a session parser. The optional auditor recognizes the formats below. With another agent, use the case prompts and rubrics to grade the output manually. Record missing trace evidence as unknown. Do not count an unsupported client as a missed activation.

```sh
python3 tools/audit_sessions.py /path/to/rollout.jsonl --details
python3 tools/audit_sessions.py "$HOME/.codex/sessions" --cwd "$PWD"
python3.14 tools/audit_sessions.py /path/to/dsh/project-sessions
python3 tools/audit_sessions.py /path/to/claude-code-session.jsonl --details
```

The auditor recognizes both `pr-review-and-feedback` and its previous name, `oss-contribution-collaboration`, for historical trials. Keep trials from different versions separate when comparing results.

Accepts one or more files or directories. Directories are searched recursively for .jsonl, .jsonl.zst and .jsonl.zstd files. Compressed files require Python 3.14 with stdlib zstd support. The optional cwd filter compares the exact recorded session directory, including capitalization. Scope inputs to a project or date range when possible.

- Codex support uses task start and completion markers, user message blocks, function and custom tool calls and their outputs. DSH v4 support uses turn, user message and tool events.
- Claude Code support handles main-session JSONL user/assistant rows, slash command metadata, injected skill bodies, paired Read/Bash calls and end-of-turn markers. It ignores sidechain rows. A Skill tool request without a recognizable body is inconclusive. Different client versions may serialize these events differently.
- Dollar and slash invocations in user messages count as mentions. A catalog entry, path, search hit or a failed command alone never counts as a confirmed body signal.
- The script recognizes a structured skill injection, a matching skill tool response or an identifiable file read paired with matching Markdown output by call ID. It recognizes common direct readers and simple wrapped exec commands. It follows literal `cd` steps within one command, including reading bare filenames from the skill’s `references/` directory. It never changes its own directory or resolves paths from the transcript on disk. For guides it checks both the requested filename and the returned heading.
- **observed** counts distinct turns with a body signal. **signals** counts individual signals. One turn can have injection and file read or repeated reads. **attempted** counts recognized file or tool targets, excluding automatic injections. **failed** includes a reported error in the enclosing command. **unconfirmed** includes a missing result or insufficient matching text.
- **calls** counts recorded tool call envelopes. A batch can contain multiple commands. **completed** excludes unfinished turns and DSH error or aborted endings. **unsupported** counts files without recognized turns. **malformed** counts invalid records. Exit status is 1 for missing turns, unreadable files or malformed rows. Inspect partial reports before use.
- Detailed mode adds locally numbered files in input order with sorted directory entries, turn and first confirmation line numbers and flags. A prior body signal indicates possible context reuse. No prompts, arguments, paths, session IDs, source output or reasoning are included in reports. The parser never executes logged commands.

These are observations. Unsupported wrappers, deferred output via another call ID, partial histories, changed headings and cached context can hide reads. A batch with mixed exit codes is treated conservatively. Quoted skill blocks, synthetic output or old versions with the same name can resemble a load. Verify the installed revision independently. A heading cannot prove full comprehension. This tool does not infer intent or quality from past conversations.

## 3. Run labelled trials

Use [cases.json](../evals/cases.json) as an evaluator's answer key. Run each task in a fresh session, with just its prompt and fixture path when applicable. Keep the rubric, expected flags, repository docs with solutions and other tasks out of the model context. Reference lists in the case bank describe the minimum guides expected for those prompts. Additional relevant reads are allowed. Keep the client, model, project instructions and available tools constant within a comparison. Randomize order and repeat before drawing general conclusions.

| Mode | Setup |
| --- | --- |
| implicit | Skill available with ordinary discovery. Use the prompt without naming it. |
| guided | Add the [project instructions](routing.md) before the same prompt. |
| explicit | Name the skill directly as a positive control. |
| disabled | Use an isolated profile without this skill. Run the same task to compare output quality. |

When testing delegation, use a fresh disposable repository. Evaluate the author turn and reviewer turn separately. The author log alone cannot prove what the reviewer read. Check the handoff for a precise target, newly added files, absence of a suggested verdict and independent verification of findings. A transparent self-review can satisfy the fallback case but cannot certify an independent review.

A mode is a label supplied by the evaluator. The scorer rejects literal user invocation outside explicit mode. It cannot establish the client's discovery configuration. Use separate reports for different clients or skill versions.

Score the final output against the case rubric, ideally blind to mode. Require all material conditions and check side effects. A correct verdict can earn a pass even if the skill was never observed. Mark skipped grading with null. Save a private JSON array in `.local/runs.json`. Use absolute log paths or paths relative to that manifest.

```json
[
  {"case": "clean", "mode": "implicit", "log": "trial-a.jsonl", "quality": true},
  {"case": "wording", "mode": "guided", "log": "trial-b.jsonl", "quality": true},
  {"case": "remedy", "mode": "explicit", "log": "trial-c.jsonl", "quality": null}
]
```

```sh
python3 tools/evaluate.py .local/runs.json
python3 tools/evaluate.py .local/runs.json --strict
```

Each row needs a separate completed single-turn log. The script rejects duplicate paths, broken records and incomplete runs. It reports each group separately.

- TP and FP mean expected and unexpected body signals. FN and TN mean missing expected signals and expected absences. Unconfirmed reads or a guide without a body signal are uncertain. A failed attempt on a negative is also uncertain. Inspect these separately.
- Precision is TP / (TP + FP). Recall is TP / (TP + FN). Neither includes uncertain trials. A missing denominator yields null.
- Route coverage counts positive tasks with the body and every expected guide, divided by all expected positive tasks. Quality counts passing human grades divided by graded trials. Disabled controls expect no reads.
- Strict mode exits 1 for a missed or unexpected load, uncertain evidence, incomplete routing, or a missing or failing grade. It only scores the submitted trials. It does not guarantee coverage of the case bank.

Keep manifests and raw logs outside version control. The [pilot](pilot.md) illustrates how to report small samples without treating them as evidence of overall effectiveness.
