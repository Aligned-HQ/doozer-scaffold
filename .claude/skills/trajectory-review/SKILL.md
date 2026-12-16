---
name: trajectory-review
description: Review eight Gemini 4 Neon High trials for scientific failures, structural defects and correct work rejected by the verifier. Require at least six genuine scientific failures and at most two passes.
---

# Trajectory Review

Review a Harbor Gemini 4 Neon High run for a task. The goal is not to fix the task; it is
to decide whether the agents failed because their science or reasoning was
wrong. That is the only failure the benchmark wants. A reward of 0 that came
from anything else is noise, and your job is to say which is which.

Two things get mistaken for scientific failure. Separate both out before
judging:

- **Missing offline evidence.** Tasks run with `network_mode = "no-network"`.
  A trial that needs a scientific HTTP lookup, remote database, model download,
  or runtime package fetch exposes a structural task defect. A provider API or
  platform contact failure outside the task container remains an ignored
  agent/platform error.
- **Correct work the verifier rejected.** If the trajectory shows the agent did
  the science correctly, or followed a defensible alternative method that a
  researcher in the field would accept, the failure is not genuine no matter
  what the test asserted.

A verifier may check scientific outcomes based on threshold concepts,
statistical properties or domain conventions that are
not spelled out line-by-line in `instruction.md` if a competent researcher in
the task's field could reasonably infer them from the problem, data,
references, and stated scientific objective. Do not fail a task only because
the verifier rewards such reasonable domain-inferable work. "Inferable" has a
test, the convergence test: a requirement is inferable only when every
competent reading of the instruction's phrase converges on the same graded
result for the shipped data. When two competent readings diverge and the
verifier accepts one, an agent whose work matches the other reading did
defensible science, and its failure is non-genuine, whichever reading you
would have chosen yourself.

Six shapes of non-genuine failure came back from delivered tasks and are
easy to misread as scientific failure. Check for each before classifying a
failing trial as genuine:

- **Literal compliance**: the agent obeyed a premise, configuration, input label,
  or constraint the instruction states ("use the scenario as configured",
  "verbatim", "invent nothing") — or emitted a stated fallback outcome such as
  `incompatible` or `undetermined` — and the grade rewards departing from it or
  silently overriding inputs without permission.
- **Undisclosed data-corruption trap / silent-override penalty**: the shipped
  inputs contain deliberately injected, undisclosed corruption (such as swapped
  or transposed column headers, shuffled sample IDs or timestamps, or falsified
  unit headers) that `instruction.md` never authorizes the solver to relabel. A
  telltale signature is rollouts that detect the exact anomaly, compute or note
  the counterfactual scientific answer in prose, and decline to silently remap
  input labels in the graded output (or faithfully select a stated fallback like
  `incompatible`), scoring 0 because the verifier rewards silent unauthorized
  relabeling. Classify every such trial as non-genuine AND flag the undisclosed
  corruption trap as a fatal task/contract defect (`**Status:** FAIL`) — never
  as genuine scientific difficulty.
- **Default parameter**: the agent left a tool, simulator, or library
  parameter at its default because nothing in the instruction or the shipped
  files set it, and the band does not cover the default.
- **Better than the reference**: the agent's quality metric (error, loss,
  fit, accuracy) is better than the reference's and a bound rejects it.
- **Degenerate case**: the task's own data produced a degenerate input (zero
  variance, an empty set, one group) and the agent reported its standard
  output, which the verifier rejects.
- **Proxy assertion**: the agent's answer failed an assertion that forbids a
  legitimate value as a stand-in for a property another test checks directly.

Apply `well_specified`, `structured_data_schema` and `test_instruction_alignment`
from the root `task_implementation.toml` to the evidence in step 6. Check the
scientific outcome without prescribing a solution method.

Ignore trial failures caused by agent/platform problems that are not related to
the task itself. Examples include model policy refusals, unavailable agent
credentials, agent process startup crashes, Modal sandbox startup failures,
transient provider/API failures, agent CLI installation problems, or tooling
failures before the agent has a meaningful chance to inspect or solve the task.
Report these separately as ignored trials; do not count them as task failures.

## Doozer trial profile

Review exactly eight Gemini 4 Neon High trials via Antigravity. Workbench
records the agent ID as `gemini-4-neon`. Exclude the Oracle. Return
INCONCLUSIVE and include `Harbor rerun required: yes` for incomplete or
wrong-model evidence. No other model is required or eligible.

More than two raw PASS verdicts is a difficulty FAIL. Require at least six
genuine scientific failures out of eight. Ignored errors and non-genuine
failures never count toward six or reduce the denominator. If more than two
trials are ignored, return INCONCLUSIVE and include `Harbor rerun required: yes`.
Structural defects, rejected correct science and exceeding the pass cap
still take precedence and require FAIL. Meeting the numerical gate never
overrides the contract checks below.

## Submission paths and exception records

Use the enclosing task folder's fixed roots for the final runs:

- `task-review` and `task-fixer` target `<enclosing>/task`;
- `trajectory-review` targets `<enclosing>/trajectories` and finds the latest
  run inside it.

The wrapper's `Target` field is a path contract, not the Harbor task's logical
identity. Keep `Target | task` for task-fixer and task-review, and
`Target | trajectories` for this review. The logical identity belongs in
`[task].name` in `<enclosing>/task/task.toml`; cite that file when discussing
the task name. Do not rename the inner `task/` directory or point a run at a
different task's outputs.

Treat `summary.json` as a per-trial evidence ledger, not as a requirement that
the exception count be zero. A finished trial may legitimately have
`verdict: EXCEPTION`, a numeric reward (normally `0`), and archived trajectory
evidence. Keep that record intact and inspect the trial before classifying it:

- an agent that spent meaningful time on an incorrect scientific path and then
  hit its timeout is a genuine scientific failure and is compatible with a
  passing trajectory review;
- an exception before meaningful task work, such as an agent startup failure,
  provider failure, or unrelated platform outage, is ignored noise;
- correct science rejected by the verifier is non-genuine.

Do not turn an exception into `PASS`, delete it, or fabricate a zero-exception
summary merely to satisfy a soft check. Report the exception classification and
the evidence. The summary still must be internally consistent: every included
trial needs a finished status, a valid verdict and numeric reward, and any
trajectory reference must resolve to archived evidence.

## Inputs

- A set of completed trajectories.
- The canonical target is `<enclosing>/trajectories`. Typical completed run
  layout: `trajectories/summary.md`, `trajectories/oracle/`, and one direct
  Antigravity folder at `trajectories/antigravity/`.

## Workflow

1. **Find the latest relevant Gemini 4 Neon High run.**
   - Inspect the selected `<enclosing>/trajectories/` folder

2. **Read the job-level summary first.**
   - Read `summary.md` when present.
   - Read each agent job `result.json` and note:
     - number of trials,
     - rewards,
     - errored trials,
     - exception stats,
     - pass@k when present.
   - Map failed trial ids from `reward_stats["0.0"]` and exception stats to
     their trial directories.

3. **Collect failure evidence from each failed trial.**
   - Read `trial.log`, `result.json`, `verifier/pytest.log`,
     `verifier/test-stdout.txt`, `verifier/reward.txt`, and artifact
     `manifest.json` when present.
   - Read only the relevant parts of agent trajectories:
     `agent/*.txt`, `agent/*.jsonl`, or `agent/trajectory.json`. Search for the
     output filenames, failed keys, exception messages, and final commands
     before loading large traces.
   - Read enough of the trajectory to see what the agent actually did
     scientifically, not just what the verifier printed. A failed assertion tells
     you the answer differed; only the trajectory tells you whether the reasoning
     behind it was wrong.
   - Grep the trial and agent logs for contact evidence before anything else:
     connection refused/reset, timeout, `Temporary failure in name resolution`,
     TLS/certificate errors, HTTP 429, HTTP 5xx, empty or truncated payloads
     from an external service, and retry storms against one host.
   - Compare failed trial artifacts with at least one passing trial artifact
     from the same run when available.

### Mandatory extra check for an all-failure campaign

   If the ledger reports 0/8 PASS verdicts or all eight rewards are zero, perform an
   explicit hidden-requirement audit before concluding the task is difficult. Check actual
   rewards and exception causes; an EXCEPTION can carry reward 1. Compare substantive work
   from each agent, especially a shared first failing assertion, with an independent valid
   route. Map each outcome-deciding test to the instruction, visible task data, or a clearly
   justified domain-inferable invariant. Check undisclosed output structure, populations,
   priors, thresholds, conventions, source versions, rounding and tolerance assumptions,
   including bounds that reject more accurate results. The Oracle passing is insufficient
   evidence that other correct methods are accepted. Explicitly report any requirement
   absent from the instruction and why it is or is not inferable from the visible task.
   Include an **All-failure hidden-requirement audit** section in the report, with findings,
   supporting paths and remaining evidence gaps. Do not count false failures toward the
   aggregate gate; missing evidence makes the audit inconclusive. Do not demand that all
   methods be spelled out, or weaken valid tests when all eight analyses are truly wrong.

4. **Classify each failure.** The first two categories decide the review; work
   through them before reaching for any of the others.

   - **Genuine scientific failure**: the trajectory shows the agent's science or
     reasoning was wrong — wrong model selection, poor fit, nonphysical result,
     incorrect uncertainty, inadequate validation, a misread of the data, a
     shortcut that skipped the analysis, or an unsupported scientific claim.
     This is the outcome the task wants, and it is compatible with PASS.
   - **Non-genuine failure**: the trajectory shows the agent did the science
     correctly, or followed an alternative method a researcher in the field would
     accept, and the verifier still scored it 0. Typical shapes: the verifier
     accepts one implementation path, one estimator, one rounding, one ordering,
     or one key spelling; the tolerance is tighter than the method's own
     variability; the required structure was never stated (step 6). Say plainly
     that the agent's work was correct, quote the evidence, and do not count the
     trial toward the difficulty gate. The remedy is almost always to loosen the
     verifier so it accepts the alternative — not to add more specification to
     `instruction.md`.
   - **Structural task bug**: missing runtime data, Docker build/copy failure,
     missing dependencies, wrong user/permissions, missing output artifacts,
     reward-file problems, no trial result, task not loaded into `lock.json`,
     missing runtime or verifier-overlay files, or agent could not run the
     provided tools. Also structural, and each fatal at submission: a verifier
     dependency installed only in an optional local verifier image, since the
     submission sandbox runs one container; a dependency or cache staged under `/tmp` at build time, which
     the sandbox wipes with a fresh tmpfs; a run-time package install, which the
     task must not need because `network_mode = "no-network"` and all data and
     dependencies must be shipped in the runtime image;
     a verifier that passes without the agent having
     produced anything, which fails validation as trivially solvable; and a
     verifier whose second run disagrees with its first because it left state
     behind.
   - **Ignored agent/platform error**: an error unrelated to the task contract
     or scientific work, such as Modal/Harbor startup problems, agent CLI
     boot failures, missing provider credentials, transient API/provider
     outages, policy refusals, content-filter blocks, or agent runtime crashes
     before meaningful task work began. Exclude these from pass/fail evidence
     unless the logs show the task caused the error.
   - **Required scientific network access** is a structural FAIL under
     `deterministic_reproducible`. The shipped task must be solvable offline.
     If the agent tried an optional lookup despite sufficient local evidence,
     evaluate its actual reasoning. A connection error alone never establishes
     a scientific failure. Keep provider outages separate.
   - **Domain-inferable outcome**: apply the convergence test to the graded
     result. Under `outcome_verified`, a test cannot require a particular
     method, tool or procedure when a defensible alternative meets the goal.
   - **Undisclosed output structure** is a contract defect. If correct work
     was rejected for missing a required filename or undocumented schema,
     classify the failure as non-genuine. Apply step 6 even if a trial
     happened to guess the structure correctly.
   - **Prompt-test mismatch**: the verifier requires a hidden assumption,
     external source, exact algorithm, config value, or nonstandard convention
     that is not disclosed in `instruction.md`, visible data, or ordinary domain
     knowledge, and that the agent could not have inferred. Reserve this for
     requirements that were genuinely unknowable, not for wording you would have
     phrased differently.
   - **Tolerance failure**: values are scientifically reasonable and align with
     task wording, but tests use overly tight absolute/relative thresholds,
     brittle seeds, exact optimizer path expectations, or unstable ordering.
     Non-genuine: the verifier is measuring implementation luck, not science.
   - **Clerical failure** on a documented field is agent-side. A clerical
     mistake alone does not establish a genuine scientific failure.
   - **Literal-compliance, undisclosed data-corruption trap / silent-override,
     default-parameter, better-than-reference, degenerate-case, and proxy
     failures** (defined above): non-genuine. Quote the instruction sentence or
     the shipped file the agent relied on, the agent's value (and prose
     diagnosis when an agent caught an undisclosed corruption trap), and the
     assertion that rejected it. If the task relies on an undisclosed
     data-corruption trap, flag the task as FAIL and recommend fixing the
     corrupted input data (or explicitly authorizing handling and accepting
     faithful reporting / stated fallbacks). Otherwise the remedy is the
     verifier or the premise, in that order: accept the family or the better
     direction, handle the degenerate case, remove the proxy, put the
     parameter in the shipped config, or remove the binding sentence. Do not
     recommend describing the method or the parameter in `instruction.md`, and
     never recommend hardening a task by injecting undisclosed data corruption
     or requiring silent input overrides.

5. **Use cross-trial evidence.**
   - Exclude ignored agent/platform errors and provider contact issues from scientific
     evidence when comparing pass/fail patterns. Report them separately, but
     keep the difficulty gate at 6 genuine failures out of the planned 8 trials;
     do not lower the threshold because some trials were ignored.
   - If some trials pass and others fail, inspect whether the failing agent simply
     made a scientific mistake or whether tests reward one narrow formatting
     path.
   - If different trials fail on different formatting details while their
     numbers agree, that is the verifier being narrow, not independent
     scientific failures.
   - If all meaningful trials fail similarly, strongly suspect structural bug,
     clear prompt-test mismatch, excessive tolerance, missing data, or an
     underspecified task. Still check whether the shared failure is a
     legitimate scientific mistake against a domain-inferable standard.
   - If most trials pass except rare stochastic failures, check for brittle
     randomness or tolerance issues before calling the task robust.
   - Passing peer trials are evidence that the task can be solved, but they do
     not by themselves prove the failed trial is scientific; still compare the
     failure mode against the prompt and verifier.

### Mandatory shared-failing-assertion audit before any PASS

   The all-failure audit above runs only when every trial fails. Tasks that
   met the gate and still came back from delivery failed on one assertion
   that several trials shared. So, on every campaign, before counting the
   failures of a gated model toward the gate: group its failing trials by the
   first assertion that rejected them. For every assertion shared by two or
   more failing trials, answer in the report: which instruction sentence or
   shipped file the assertion enforces; whether the failing trials' values
   agree with each other (an identical wrong value across trials means the
   task turns on one step, which is fine only if that step is a professional
   check identifiable from the data); whether the failing trials' work is the
   literal reading of the instruction, a faithful refusal to silently override an
   undisclosed data-corruption trap (or a stated fallback after catching one), a
   tool default, a competent divergent reading of an outcome phrase, a better
   quality metric, or a degenerate case; and whether the assertion is a proxy
   for a property tested
   elsewhere. If any of those holds, those trials are non-genuine and the
   assertion is the defect. Include a **Shared failing assertions** section
   with one entry per shared assertion, or the line `Shared failing
   assertions: none` when no assertion is shared. A PASS without this section
   is incomplete.

6. **Check the graded output contract.**

   - Require explicit output filenames in `instruction.md`. Check the exact
     schema, including graded keys, nesting, columns and units, against the
     instruction or a clearly referenced public specification. Examples alone
     are insufficient.
   - For each number graded directly against a reference, check that the
     instruction states the same acceptance tolerance or precision as the
     verifier. An internal solver tolerance or a number used only to reach a
     verdict needs no such disclosure. Apply the convergence test for decision
     boundaries. For time-budgeted optimization, the stated metric and
     objective can leave the verifier's accuracy cutoff private.
   - The structure must not give away the method. Keys should name what is
     reported, not how to compute it: `binding_affinity_kcal_per_mol` is a
     result, `docking_score_vina_exhaustiveness_16` is a recipe. Flag answer
     leakage under `instruction_minimality` for renewed task review. A test
     that enforces one recipe and rejects valid alternatives is a defect.
   - Preserve freedom of method wherever the stated outcome allows it.
   - Do not accept tests that grade prose wording, section names, keywords, word
     counts, tone, or report text instead of scientific evidence.

7. **Decide the disposition.**
   - Apply the Doozer trial profile above. A PASS requires at least six
     genuine scientific failures and at most two passes in eight trials.
   - **PASS trajectory review** only when the gate is met and the review
     finds no structural or material contract defect.
   - Ignore agent/platform errors and provider contact issues when deciding PASS or FAIL.
     List them in the report as ignored, not as failed task evidence.
   - **FAIL trajectory review** when the run does not show genuine scientific
     failure: structural task breakage, a verifier that rejects correct science
     or a defensible alternative, a brittle tolerance, an output structure the
     instruction never disclosed, or a requirement the agent could not have
     known. In short, fail the task for blocking correct science, not for an
     imperfect contract.
   - **INCONCLUSIVE** when full trial logs/artifacts are missing. State exactly
     which missing paths are needed.

## Output Format

Return the complete trajectory review as Markdown. Start with exactly one of
these status lines so the project wrapper can extract the report and update the
shared skill status file:

- `**Status:** PASS` only when all conditions in step 7 hold.
- `**Status:** FAIL` for a failed difficulty gate or a task defect.
- `**Status:** INCONCLUSIVE` for insufficient evidence under the Doozer profile.

Then include:

- A `Run reviewed:` field (or `## Run Reviewed` heading) with the run path and timestamp.
- Per-agent pass/fail table with trial ids and rewards.
- `Genuine scientific failures (gemini-4-neon): X/8`, raw passes out of
  eight, gate disposition and separate ignored/non-genuine counts.
- Failure classification for each failed trial, and for each one a plain
  statement of whether the agent's science was wrong.
- **Non-genuine failures**, if any: trial id, what the agent got right, and the
  verifier assertion that rejected it. Exclude these trials from the aggregate
  genuine-failure count.
- Ignored agent/platform errors and provider contact issues, if any, with trial ids and
  the log evidence showing they are unrelated to the science.
- A **Shared failing assertions** section (or `Shared failing assertions:
  none`) as described above.
- Evidence with file paths and concise line/log references.

Recommendations, when you make them, target the verifier or the output
structure the instruction owes the agent. Apply this order and stop at the
first repair that works: fix the verifier (accept the defensible family, make
a quality bound one-sided, handle the degenerate case, remove the proxy); fix
the data or shipped config (put the parameter in the file); remove a false or
binding premise from the instruction; add the smallest outcome-level
disclosure (scope such as "in every represented indication", the closed set
including an undecided outcome, the acceptance tolerance). Do not recommend
adding method, parameter, or threshold detail to `instruction.md` to make it
match the tests, and never recommend hardening a task by injecting undisclosed
data-corruption traps, swapping headers or labels, or penalizing faithful
reporting.

When run through `scripts/run-trajectory-review.sh`, the wrapper saves this
complete Markdown result as `<enclosing>/skill-reports/trajectory-review.md`
and updates `<enclosing>/skill-status.md`. Do not write to either file
directly, and do not return only a summary or a file path.

Keep the report focused on failure evidence. Do not modify files during this review.
