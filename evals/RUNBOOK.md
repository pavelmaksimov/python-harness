# Harness evaluation runbook

Agent-facing workflow for the backend-neutral evaluation core in `evals/`. Read
this before testing a harness, module, provider, or repeating an experiment.

All commands run from the repository root:

```bash
uv --cache-dir "$HOME/.cache/uv" run --no-project python -m evals.core.cli <command> ...
```

The core is standard-library only; `--no-project` keeps the repository
`pyproject.toml` out of the way. `--cache-dir` points uv at the machine's
pre-warmed cache, which sandboxes that mount it read-only otherwise reject. Backends are discovered by scanning
`evals/backends/*/backend.py` for a `BACKEND` export, so this file never names a
backend-specific command; each backend documents its own prerequisites in
`evals/backends/<name>/README.md`.

## 1. Turn the request into a plan

```bash
... python -m evals.core.cli plan --module <alias> --subject-profile <alias> \
    --judge-profile <alias> --include '1-6,25-26' --exclude 2
```

`--include` / `--exclude` accept numbers, ranges, `всё`, `всё стандартное`,
`кроме` and `исключи`. The command prints one line with the source numbers and
the fully expanded catalog IDs, then the resolved task and profiles.

Completion criterion: the printed line lists exactly the requested numbers plus
the closed-over companions; `needs_human_choice` is empty.

Stop and explain the dependency instead of running when the output reports:

- a required companion was explicitly excluded (dependency conflict);
- a requested harness has no probe yet, or the probe does not cover the
  selected IDs (`нужно отдельное ограниченное задание`) — propose that narrower
  task instead of widening this one. `всё стандартное` therefore means every
  non-optional harness that a current probe can exercise.

Numbering and the "number → catalog ID" mapping live only in
`evals/HARNESS_MATRIX.md`.

## 2. Resolve the model profile

A profile is a verified `provider/model` + `variant` pair, stored per alias in
`evals/knowledge/providers/<alias>.json`.

```bash
... python -m evals.core.cli profiles                 # already verified profiles
... python -m evals.core.cli profiles --provider openrouter
```

With no verified profile the discovery command prints 2–5 candidates and
nothing runs yet: ask the human to pick one, then run a smoke experiment and
record the profile with `--record` and the required success proof
(`verification.status: success`, matching run id, provider, model, variant,
opencode version, `human_selected: true`). Never substitute a model silently.
The judge is a separate fixed profile; when it is missing, the same selection
process applies to it. A judge profile may also name a `fallback`: another
verified judge profile in the same directory. That pair is the fixed answer to a
provider whose quota window is closed — the run judges with the fallback and the
manifest records which profile produced the scorecard — while without the
declaration a closed judge provider ends the run and a backend that owns run
lifecycle refuses the next one until the window reopens.

Completion criterion: `plan` reports a resolved subject and judge profile, and
each was recorded only after a successful run.

## 3. Run the experiment

```bash
... python -m evals.core.cli run --backend <name> --task <id> \
    --subject-profile <subject> --judge-profile <judge> --include ... --exclude ...
```

Prerequisites, in order:

1. `... python -m evals.core.cli doctor --backend <name>` reports readiness
   (`doctor --repair` only applies safe, documented remedies).
2. The Git checkout is clean — a run refuses to start otherwise.
3. The backend supports the required isolation on this host. If a backend
   cannot enforce its isolation (no user namespaces, no sandbox helper), the
   run fails closed; record that as a prerequisite in the backend README rather
   than running with weakened isolation.

The run materializes an isolated workspace from `evals/_fixtures/base-project`,
the task fixture and the task's `materialize` entries, executes the subject,
runs the task's deterministic `checks`, then a read-only judge. The subject works
in the materialized workspace under the per-role OpenCode policy — no command
allowlist, no path gating inside the workspace, no denied tools —
and the backend adds the boundary its host can provide; the judge never writes.
The CLI puts run artifacts in
`evals/history/<task>/<run-id>/`
(git-ignored, never committed); a backend passes its own name, version and IDs
to `execute_experiment(..., backend=...)` so the manifest names the producer.

Completion criterion: the process prints `HARNESS_EVAL_ARTIFACT=<run dir>` and
the run directory holds `manifest.json`, `result.patch`, `report.md` and
`status.json`. Failed and timed-out runs also produce artifacts — keep them as
diagnostic history.

## 4. Read the evidence

```bash
... python -m evals.core.cli validate <run dir>/manifest.json
```

Then read `manifest.json` for selection, profiles, attempts, checks and metrics,
`result.patch` for the produced diff, and `report.md` for the judge scorecard
(0–4 with per-file evidence). A refused or unscored run keeps its own evidence
next to those: `judge-response.txt` holds every raw judge reply (that is where a
rejected scorecard is read), and `provider-quota.json` holds the provider's own
quota answer with the reset it stated; the manifest's `artifacts` map names
whichever of them exist. Run history for real experiments lives in
`evals/history/<task>/<run-id>/`; generated knowledge index:
`evals/knowledge/INDEX.md`.

`metrics` is the run's cost and size. For each role (`subject`, `judge`) it
records the input, output, reasoning and cache read/write tokens, their
`total_tokens`, the number of provider `requests`, `cost` and `duration_ms`;
`totals` adds both roles; `code` counts the python modules and lines of the
delivered workspace and of the patch itself. `status.json` repeats the same
`metrics` next to the terminal status, so one run's numbers are readable without
the manifest.

Completion criterion: the manifest validates, and every check has evidence.

## 5. Compare runs

```bash
... python -m evals.core.cli compare <run-a> <run-b>
```

Comparison reads only normalized manifests, never backend storage, and refuses
when task or rubric hashes differ. It reports selection, source commits,
profiles, backend and version, checks, structural metrics, judge score, attempt
and repair counts, wall time and patch differences. Any pairing works — the
backend names come from the manifests themselves.

Completion criterion: the report names the differing dimensions (harness,
model, knowledge revision) explicitly instead of a bare score delta.

## 6. Reuse accumulated experience

After a failure, look up the incident by stage, symptom and OpenCode version in
`evals/knowledge/incidents/<fingerprint>.json`; apply the verified remedy and
skip the recorded dead ends. Record an incident only after a later run
succeeded, with the confirmation proof. With no record, make at most three
distinct safe diagnostic attempts, then stop and ask.

Two failure classes follow their own rule instead of a diagnostic attempt:

- **Provider quota.** A `429` that carries the provider's own quota wording
  (`usage limit`, `quota`) is a wait, not a defect: no remedy is retried, and the
  provider's sentence with the reset it states stays in the run's
  `provider-quota.json`. A fallback declared on the judge profile is used for that
  scorecard and the manifest names the profile that judged
  (`judge_profile`, `metrics.judge_fallback`); without one the run ends as `error`
  and a backend that owns run lifecycle refuses the next run until the window
  reopens (`custom` documents its hold and how to clear it early). The next
  successful run stores the remedy it actually proved — the wait or the fallback —
  as a verified incident, and changing the fixed profiles is a human decision.
- **A rejected scorecard.** The core asks the judge exactly once more with an
  explicit only-a-JSON-object instruction and keeps every reply in
  `judge-response.txt`; a second rejection is needs-human, diagnosed from those
  words. A second fixed judge profile is a human choice, and it answers a provider
  quota only once it is verified *and* declared as the judge's `fallback`.

Records are written through the core API only (`record_incident`,
`record_provider_profile`, `record_backend_health`) so sanitization always runs:
tokens, absolute home paths and environment contents never reach tracked files.
Knowledge never enters the subject prompt.

Completion criterion: a repeated failure with a known fingerprint costs one
remedy attempt, not a fresh investigation.

## 7. Re-check after a harness change

```bash
... python -m evals.core.cli select --changed-from <ref>
```

Lists the probes whose materialized harness sources changed, so only the
affected probes are re-run.

Completion criterion: each listed probe has a fresh run, or a stated reason it
is unaffected.

## task.json contract

`evals/tasks/<id>/task.json` is the probe definition the core consumes; keys:

| Key | Meaning |
|---|---|
| `id` | Probe ID; must equal the directory name. |
| `aliases` | Words a request may use instead of the ID. |
| `covered_numbers` | Matrix numbers this probe actually exercises. |
| `base_fixture` | Fixture copied first; defaults to `evals/_fixtures/base-project`. |
| `fixture` | Probe fixture copied over the base. |
| `materialize` | `{kind: rule\|skill\|template, from, to, harness_id?}` — repository source → workspace destination; `from` must exist in the repository. Rule bodies aggregate into the workspace `AGENTS.md`; skills must land under `.opencode/skills`; destinations cannot overlap protected configuration (`.cursor`, `.git`, `.opencode` config, agent instruction files). |
| `prompt` / `prompt_file` | Subject instruction: inline text or a repository file path. |
| `rubric` / `rubric_file` | Judge criteria as JSON — `{"criteria": [{"id", "description", "evidence"?}]}` or a plain list; criterion IDs are fixed and the judge scorecard must match them exactly. |
| `checks` | `{id, kind: 'shell', command, timeout_seconds?, on_fixture?}` run in the workspace root with no network; a check passes when the command exits 0. `on_fixture: 'fail'\|'pass'` declares the outcome required on the pristine fixture; the core runs these self-checks before the subject and refuses the run when a probe is broken. |
| `subject_timeout_seconds`, `check_timeout_seconds`, `judge_timeout_seconds` | Per-stage overrides. |

Numbers come only from `evals/HARNESS_MATRIX.md`; a probe declares which of them
it covers, and `validate` enforces the number→probe mapping in both directions.
