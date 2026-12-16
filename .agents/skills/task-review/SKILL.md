---
name: task-review
description: Review a Harbor task folder against every criterion in the
  repository rubric and produce an evidence-backed PASS / FAIL / N/A report
  with totals and prioritized fixes. Use when the user asks to "review this
  task", "score this task", "grade the task instructions", "task scorecard",
  or points the skill at a task folder for evaluation against the rubric.
---

Review only the criteria declared in the repository rubric. Do not add separate
deployment gates, client-policy checks, holistic requirements, or extra verdict
rows. Cite file paths and line numbers for every criterion verdict.

Use a proportional, researcher-centered standard. The instruction should read
like a natural prompt from a researcher: it should state the scientific goal,
relevant inputs, meaningful constraints, and useful outputs or decision. Assume
the agent can make a reasonable choice of method, numerical routine, library,
and routine output representation from that context. Do not fail a task merely
because the instruction omits a conventional implementation detail.

Review the public contract and verifier together. Material outcome-level
requirements should be visible in `instruction.md`, but do not require the
prompt to repeat every numerical verifier constant. "Inferable" has a test,
the convergence test: an exact acceptance threshold or category boundary may
stay a private operationalization of a stated decision only when every
competent reading of the instruction's outcome phrase gives the same graded
result on the shipped data, or the verifier accepts every reading. When
competent readings diverge and only one is accepted, the threshold is a hidden
requirement, whatever the reviewer's own preferred reading. The repair is the
smallest outcome-level scope statement ("in every represented indication") or
a verifier that accepts the family, never a method. A compact reference to the
task's stated acceptance criteria or evaluation rules is enough; do not
require every criterion label to be listed. Private fixtures, independent
recomputation, and reasonable tolerances are not hidden requirements by
themselves, but the tolerance on a directly graded number is part of the
contract: the instruction states it, and it equals the verifier's. Prefer
tests that execute the agent's work and accept scientifically defensible
methods over tests that reproduce one reference algorithm or exact
intermediate values.

A shortcut and a literal reading are different things. A shortcut skips a
check the data demand; it must fail. A literal reading obeys every premise and
configuration the instruction states and keeps unnamed tool defaults; it must
pass. When the two coincide, the instruction is the defect.

Mark `FAIL` only for a clear, material violation of a rubric criterion. Treat
rough guides and examples proportionately; do not turn normal scientific
discretion, an inferable output convention, or a reasonable method choice into
a failure. Keep security and anti-cheating findings concrete and strict.

When suggesting repairs, use the smallest useful change:

- If `instruction.md` spoon-feeds the answer, expected value, model choice, or
  reference procedure, remove that leakage while retaining the scientific
  context, objective, inputs, necessary definitions, constraints, and
  deliverables.
- If tests enforce a hidden material requirement or one method, simplify them
  to execute the output and verify the shared scientific outcome or essential
  invariants. Accept reasonable alternative methods and representations.
- If a genuinely required outcome or deliverable is absent from the instruction,
  state that outcome clearly without adding a step-by-step recipe. Do not
  recommend copying verifier-only calibration constants into a concise
  contract when the corresponding domain decision is already named. If a
  conventional implementation detail is inferable, leave it to the agent.

Docker may be inspected when it is useful evidence for a rubric criterion such
as resource configuration, environment hygiene, or reproducibility. If Docker
evidence is unavailable, explain that limitation in the relevant row; do not
create a separate deployment verdict.

The submission sandbox runs the agent and verifier in the same runtime image.
Treat `tests/Dockerfile` as an optional local two-image fixture, not a task
prerequisite, and do not fail a task or require a second image solely because
that optional file is absent.

## Inputs

- **Rubric**: `task_implementation.toml` at the repo root. Read every
  `[[criteria]]` entry (`name`, `description`, and `guidance`).
- **Target**: the canonical `task/` directory inside the enclosing task folder
  supplied by the wrapper. The enclosing folder may be nested anywhere under
  the repository; the expected layout inside `task/` is:
  - `task.toml`
  - `instruction.md`
  - `environment/` (Dockerfile, data, supporting assets)
  - `solution/` (`solve.sh`, `solve.py` or equivalent)
  - `tests/` (`test.sh`, `test_outputs.py` or equivalent)
  - optional `README.md`

If the folder doesn't have this layout, stop and report what's missing — do not invent verdicts.

## Canonical path and logical task name

Keep these two names separate:

- `task/` is the fixed inner directory used by the scaffold and the submission
  package. Do not rename it to make the task look more specific.
- `[task].name` in `<enclosing>/task/task.toml` is the Harbor task's logical
  identity. Use that value when judging a rubric criterion about the task's
  name or whether the task is meaningfully identified. Cite
  `<enclosing>/task/task.toml`; do not judge the
  basename `task` as though it were the logical name.

The rubric's `task_name` row uses the older phrase "task folder name." In this
scaffold, interpret that row as the descriptive portion of `[task].name` after
the required namespace prefix (for example, `aligned/kinase-pocket-ranking`:
judge `kinase-pocket-ranking`). Apply the row's concise kebab-case rules to
that portion, then suggest a correction to `[task].name` if needed. Never satisfy this row by
renaming the outer `task/` directory.

Run `./scripts/run-task-review.sh task` from the repository root.
The wrapper records `Target | task` and writes `skill-reports/task-review.md`.

## Applying the upstream rubric to Doozer

- For `category_and_tags`, interpret the legacy TB-Science classification
  terms using the allowed fields in `task_toml_schema`. Check that
  `[metadata].category` is `physical-sciences/materials-science` and the
  tags describe the actual task. Do not request `domain`, `field` or
  `subfield` keys. They are unsupported under `task_toml_schema`.
- For `resource_configuration`, evaluate feasibility within the fixed
  3600-second agent budget and the declared resources. The example template
  values in the rubric are illustrative. Assess the actual workload.
- Score `difficult` from expert judgment and scientific work. The eight-trial
  Neon gate belongs to trajectory review and adds no scorecard row.

## Procedure

1. **Load the rubric.** Read the rubric file identified in Inputs fully and list
   every criterion `name` in order. Do not skip any. If a new criterion is
   added, score it too — never hardcode the list.
2. **Survey the task.** Read, at minimum:
   - `task.toml` (metadata, timeouts, resources)
   - `instruction.md` (the contract presented to the agent)
   - `solution/solve.sh` and the script(s) it invokes (`solve.py`, etc.)
   - `solution/process.md` for the substantive workflow required by `instruction_minimality`
   - `tests/test.sh` and the verifier (`test_outputs.py`, etc.)
   - `environment/Dockerfile` and a directory listing of `environment/`
   - any recent oracle logs for this task under `jobs/oracle-batch/` if they
     already exist
   - `README.md` if present
   - `<enclosing>/skill-reports/verifier-probes.md` and
     `<enclosing>/skill-reports/task-design-preflight.json` when present: the
     Docker stage's executed probe results (reference, null, swapped, random,
     half-tolerance, better-quality, and author route outputs graded by the
     real verifier) and the author's declared bands, bounds, forks, and
     degenerate cases. Treat probe results as evidence, not as a verdict.
   Read whole files when they're small enough; for larger files, read the sections needed to evaluate each criterion. Do not delegate this to a subagent if you can read the files directly — you need the contents in scope to cite line numbers.
   If the repository provides `scripts/validate_scaffold.py`, run its
   dependency-free static check against the selected enclosing task folder
   (for example, `python3 <repo>/scripts/validate_scaffold.py --root
   <enclosing-folder>`). Treat its findings as evidence for the existing rubric
   rows; do not invent a separate deployment criterion from a warning.
   Before scoring any criterion that says "task name" or "task folder name",
   resolve it against `[task].name` in `<enclosing>/task/task.toml`. The literal `task/`
   wrapper is intentionally not required to have a descriptive basename.
3. **Audit verifier self-consistency.** Build an assertion inventory before
   scoring. For every assertion that can affect pass/fail, including assertions
   in helpers, fixtures, parametrized cases, and `test.sh`, record its file/line, the
   output or input it constrains, the predicate it applies, and four more
   columns: whether the constrained quantity is a quality metric (error, loss,
   fit, accuracy) or a value, and which direction the bound rejects; whether
   the assertion applies to one class of records or cases only; the tolerance
   it uses and whether the instruction states that tolerance; and whether it
   is a direct test of a disclosed outcome or a proxy for a property another
   assertion already tests. Compare the
   inventory for contradictions in required methods, output schemas, filenames,
   units, ranges, tolerances, labels, and decision rules. The conjunction of
   assertions must be satisfiable, and satisfiable by every defensible route
   the design preflight lists, not only by the reference. Flag cases such as one test requiring Method
   A's output format while another rejects the same output unless Method B was
   used, mutually exclusive keys, incompatible units, overlapping bounds
   that leave no valid result, a quality bound that rejects the better
   direction, or an exclusion of a legitimate value as a proxy. A private fixture or independent recomputation
   is not a contradiction by itself. Carry any finding into the relevant
   existing criterion (usually `test_instruction_alignment`,
   `functional_verification`, `verifier_robustness`, or `outcome_verified`) with citations; do not add
   a new scorecard row.
4. **Audit the literal route, corruption traps, and outcome forks.** Write the literal
   reading of the instruction in two or three sentences: every explicit premise,
   configuration, constraint, input label, and output meaning obeyed. The literal
   reading must produce an accepted output. Do not allow deliberately injected,
   undisclosed data-corruption traps — such as swapped or transposed column headers,
   shuffled sample IDs or timestamps, falsified unit headers, or corrupted labels —
   that require silently overriding or relabeling input files without explicit
   authorization in `instruction.md`. If a task intentionally involves an input
   anomaly or data-quality failure, `instruction.md` must authorize remediation or
   define an explicit reporting/fallback outcome, and the verifier must accept
   faithful reporting or the stated fallback (such as `incompatible`, `undetermined`,
   or `investigate`) rather than penalizing it in favor of silent unauthorized
   relabeling. Private author intent or a better fit after silent relabeling never
   justifies rejecting faithful reporting; any such trap is a `literal_solvability`
   (and `scientifically_grounded` / `essential_difficulty`) FAIL.
   For every graded closed-set or categorical key, list the competent readings
   of its defining phrase, decide whether they converge on the shipped data,
   and classify the key as convergent, scoped by the instruction, accepted as
   a family, or forked. A forked key is a `literal_solvability` FAIL with the
   scope sentence or verifier widening as the fix.
   Labels may be defined by scientific meaning. Do not demand thresholds, diagnostic
   branches, or a precedence algorithm merely to make their grading unique. Use
   independent findings or accept a family when several labels apply; require an
   outcome-level priority only when the requested decision needs one exclusive result.
   Four checks are easy to skip and are where delivered tasks came back; do
   each against the files, not from the author's notes, and name what you
   checked in the `literal_solvability` Notes cell:
   - **Undisclosed data-corruption traps.** Inspect the shipped input files,
     `solution/` scripts, `tests/test_outputs.py`, and any private metadata or
     notes (`task.toml` explanations, `solution/process.md`) for deliberately
     injected and undisclosed corruption — swapped/transposed column headers,
     shuffled sample IDs or timestamps, falsified unit headers, or silently
     remapped labels. Confirm that `solve.py` does not silently override or
     relabel input files without explicit authorization in `instruction.md`, and
     that the verifier does not penalize faithful reporting or a stated fallback
     (`incompatible`, `undetermined`, `investigate`) in order to reward silent
     unauthorized relabeling. Any undisclosed corruption trap is a
     `literal_solvability` FAIL; the repair is to fix the corrupted input data
     (or explicitly authorize handling and accept faithful reporting/fallbacks),
     never to add a hidden relabeling requirement.
   - **Rules about records.** For every rule the instruction states for
     handling records ("verbatim", "invent nothing", "use the most specific
     term the records support", "treat X as Y"), search the shipped data for
     records on which the rule yields no valid output: missing or placeholder
     values (`--`, `NA`, empty), values outside the allowed vocabulary, or a
     class the rule does not cover. Count them. The verifier must accept the
     literal handling of exactly those records; a verifier that accepts only
     a value the rule forbids inventing, or that applies the rule to one
     record class and not another, is a FAIL. When the spec or codebook
     defines an explicit unknown or not-available token, the literal handling
     of a placeholder is that token: a verifier that rejects the token for one
     field (a format regex, for example) while accepting it for another, or
     that accepts only a value inferred from context (the project, the cohort,
     a sibling record), fails this check, and the fix is to accept the token
     or to state the inference rule at outcome level.
   - **Fixtures and envelopes.** When an assertion compares against a
     fixture, envelope, or reference that `solve.py` or a builder script
     produced, read how it was built. Establish whether each preprocessing,
     normalisation, standardisation, or filtering step follows from the public
     objective and stated inputs without hidden relabeling or undisclosed
     corruption remediation. An arbitrary private convention or unauthorized
     input relabeling must not decide acceptance.
     Exercise defensible alternatives; agreement among routes sharing the same
     unsupported assumption does not validate that assumption.
   - **Tool parameters.** List every parameter the reference passes to an
     external tool, simulator, or library (config files it writes, command
     line flags, XML or JSON attributes, API keyword arguments) whose value
     differs from the tool's default, and for each name where a solver learns
     it: a shipped config, the instruction, or a band that covers the
     default. An undocumented non-default that moves a graded value past its
     tolerance is a FAIL.
   Record these findings under `literal_solvability`.
5. **Audit degenerate inputs and null answers.** For each graded statistic,
   name the degenerate input the task's own data or model can produce (zero
   variance, an empty set, one group, all ties, zero discoveries), write down
   what the standard estimators return for it (a zero-width interval at the
   point estimate for zero variance; an empty or undefined value for an empty
   set or one group), and trace that exact value through every assertion in
   the branch that handles it. The presence of a branch is not handling: a
   branch that exists and then rejects the standard output (for example a
   strict `ci[1] > ci[0]` on a zero-width interval) is a `verifier_robustness`
   FAIL, and an alternative construction the author prefers (a conservative
   bound) does not excuse rejecting the standard one. Name the degenerate
   inputs you traced in the Notes cell. Read `verifier-probes.md` when
   present and carry rejected `unchanged`, `half_tolerance_*`,
   `better_quality`, or `route-*` cases and accepted `untouched`, `nulls`,
   `trivial`, `constant`, `swapped`, or `random_*` cases into
   `verifier_robustness` or `literal_solvability` with the probe case cited.
   When the probe report is absent, say so in the Notes cell and judge from
   the verifier code alone.
6. **Compare contract and verifier.** For each material test assertion, ask
   whether the outcome or deliverable is visible in `instruction.md`. Check
   both directions: do the tests verify the important deliverables, and do they
   introduce a contradictory outcome, an undisclosed deliverable, or a method
   that a reasonable researcher could not infer? Do not require the prompt to
   restate every exact domain-specific cutoff when it names the corresponding
   decision. For a field described with a superlative or target value, a finite,
   valid value satisfying the relevant domain constraint may be a sufficient
   operationalization. Do not fail alignment solely because the verifier does
   not prove global maximality or optimality unless optimization itself is the
   stated objective or changes the decision. Apply `outcome_verified` to
   reject tests that require one tool or procedure even when a competent
   solver might naturally choose it.
7. **Consider the real workflow.** For scientific criteria, identify the likely
   researcher, setting, decision, and meaningful judgment from the task files.
   Use that context as evidence for the rubric criterion, but do not create a
   separate practitioner score or fail a task merely because its data are
   synthetic or its analysis has one coherent method. Under
   `deterministic_reproducible`, check that synthetic observations are
   deterministic and the author documents why suitable real data is unavailable.
8. **Score each criterion.** For each rubric entry, decide one of:
   - `PASS` — meets the guidance.
   - `FAIL` — clearly violates the guidance in a material way. Quote the
     relevant guidance clause and explain the smallest useful fix.
   - `N/A` — only when the guidance explicitly permits N/A (e.g. `structured_data_schema` when no structured output is expected, `task_readme` when no README is present).
   Do not add `UNKNOWN`, deployment gates, or extra criteria. If evidence is
   unavailable, state that limitation in the relevant Notes cell and do not
   claim a failure that the available evidence does not support.
9. **Cite evidence.** Every verdict needs at least one citation in
   `path/to/file:line` form. For `FAIL`, include a one-sentence fix suggestion.
   For `PASS`, a brief justification is enough.
10. **Write the scorecard.** Start with `**Status:** PASS` when no rubric
   criterion is `FAIL`; otherwise start with `**Status:** FAIL`. Report the
   total number of criteria and separate PASS, FAIL, and N/A counts. Produce
   the complete scorecard in Markdown, not only a summary or a file path. The
   wrapper saves the scorecard as `<enclosing>/skill-reports/task-review.md`
   with `Target | task`.

## Scorecard format

```
**Status:** <PASS|FAIL>

# Task review: <task-folder-path>

**Total:** <N> criteria reviewed — PASS: <P> | FAIL: <F> | N/A: <A>.

**Summary:** <one-line assessment of the task against the rubric>.

## Verdicts

| # | Criterion | Verdict | Evidence | Notes |
|---|-----------|---------|----------|-------|
| 1 | verifiable | PASS | tests/test_outputs.py:14-260 | Deterministic numeric tolerances, no LLM judge. |
| 2 | well_specified | FAIL | tests/test_outputs.py:42 | The verifier requires an outcome not stated in the instruction; expose the outcome or simplify the assertion. |
| ...

## Top fixes (ordered by impact)

1. **<criterion>** — <one-line action>. Evidence: <path:line>.
2. ...

## Out of scope / N/A

- `task_readme` — no README present (allowed).
- `structured_data_schema` — N/A: ...
```

Keep the table rows one line each where possible; spill into "Notes" only when
needed. The Top fixes list should call out the 3–7 most consequential failures
so the author knows where to start. If there are no failures, write
`No fixes required.` Do not add deployment-gate rows or a separate holistic
score.

## Applying the criteria

Treat each criterion's `guidance` as the intended standard, but apply its
examples and rough guides proportionately. A criterion is not a license to add
hidden implementation requirements. Mark `FAIL` only when the evidence shows a
clear, material violation; otherwise give credit for a natural, solvable task.

- **Verifiable and functional verification**: Prefer tests that execute the
  agent's output and check concrete scientific results or invariants. Reject
  source-keyword checks, subjective prose grading, brittle reference-only
  comparisons, and undisclosed scientific-content gates. A verifier must not
  require a literature reference, author name, paper title, citation, or
  domain-specific term unless `instruction.md` explicitly requests it as an
  evaluated output or fact. Private reference fixtures and independently
  recomputed values are fine when they check an outcome the instruction asks
  for. Record a content-gating defect under the existing functional or
  instruction-alignment criterion; do not create a separate row.
- **Well specified, aligned, and structured output**: Require the goal,
  relevant inputs, material constraints, outcome-level decisions, and
  deliverables to be understandable to a reasonable researcher. Every material
  pass/fail assertion should map to an outcome in the instruction, but do not
  require the prompt to spell out each operational cutoff, solver tolerance,
  integration routine, uncertainty algorithm, library, or routine
  serialization choice. Under `structured_data_schema`, require the exact
  schema in `instruction.md` or a clearly referenced public specification.
  Examples and inferred conventions cannot replace that schema. Require
  output filenames explicitly in `instruction.md`. Directly graded numerical
  values need matching acceptance tolerances or precision in the instruction.
  If a test forces one method, a contradictory outcome,
  an undisclosed deliverable, or a non-inferable field, fail the relevant
  criterion and suggest simplifying the test or stating the needed outcome
  explicitly.
- **Solvable, solution quality, and reviewability**: Confirm that the supplied
  solution genuinely derives the result, dependencies and data are available,
  and the files give enough scientific context to understand the work. Do not
  require additional artifacts beyond the task and rubric.
- **Outcome verification**: Grade the end state and decision, not the route.
  Accept scientifically defensible alternatives whose intermediate values
  differ within the task's legitimate variation.
- **Literal solvability and verifier robustness**: These two criteria are
  where the tasks that came back from delivery failed, so apply them with the
  evidence from steps 3 to 5 and cite the assertion and the instruction
  sentence together. For a FAIL, suggest the repair in this order and stop at
  the first that works: fix the verifier (accept the family, make the quality
  bound one-sided, handle the degenerate case, remove the proxy); fix the data
  or the shipped config (put the parameter in the file); remove the false or
  binding premise from the instruction; add the smallest outcome-level
  disclosure (scope, the closed set including an undecided outcome, the
  tolerance). Never suggest adding a method, a check, or a decision rule, and
  never suggest hardening a task by injecting undisclosed data-corruption traps,
  swapping headers or labels, or requiring silent input overrides.
- **Determinism, hygiene, security, and anti-cheating**: Check the concrete
  criterion requirements, including reproducibility, dependency behavior,
  runtime-image boundaries, hardcoded answers, malicious code, and obvious
  shortcuts. Keep security findings strict, but do not turn normal scientific
  implementation choices into security findings.
- **Difficulty, novelty, agentic work, and scientific grounding**: Ask whether
  a real researcher could plausibly give this prompt to an agent and use the
  result. Credit meaningful domain judgment, interpretation, validation, and
  iteration. Do not require a particular number of tools, branches, or a
  fabricated level of complexity; do fail textbook, clerical, purely mechanical
  tasks, or tasks that manufacture difficulty through deliberately injected
  undisclosed data-corruption traps (swapped headers, shuffled labels/timestamps,
  falsified units) when the criterion clearly calls for genuine science.
- **Instruction clarity and minimality**: Keep the prompt natural, concise, and
  fair. Necessary domain facts, outcome-level definitions, units, principal
  decision criteria, and output requirements are not spoonfeeding. Remove the
  expected answer and reference-solution recipe, but do not punish a task for
  keeping operational cutoffs private when competent readings converge or
  the verifier accepts them all. Apply `well_specified` for time-budgeted
  optimization objectives and directly graded values. Do not punish an agent for making a
  reasonable choice of method or routine output details.
- **Metadata, resources, explanations, names, and optional README**: Check the
  specific rubric language and judge whether the values are plausible and
  useful. Treat optional material as N/A when the rubric permits it; do not add
  deployment policies or requirements from outside the rubric.

For `expert_time_estimate`, make the plausibility judgment in the review itself:
assess the number from the scientific scope, required judgment, data and
validation burden, and reference-solution workflow. Treat it as a human-only
estimate.
When completed Harbor or quick-trial results exist, use their recorded
timestamps as supporting evidence, report model/agent elapsed time separately
from verifier and total trial time when possible, identify timeout-censored
runs, and use those observations only to assess agent timeout behavior,
infrastructure problems, and reproducibility. Never compare agent elapsed time
with the human estimate or infer human duration from it. Do not replace this
judgment with a heuristic duration test.

## What to do, not do

- **Do** quote specific lines as evidence. `instruction.md:14` is useful; "the instructions are unclear" is not.
- **Do** be willing to FAIL a task. A scorecard that says PASS for everything is useless.
- **Do not** edit any task files. This is a review skill, not a repair skill. Mechanical repairs live in the `task-fixer` skill.
- **Do not** invoke the oracle or run the verifier. If you need to know whether the verifier passes, say so in the scorecard — running it is the user's call.
- **Do not** leave Docker containers or task-test images behind if the user
  explicitly asks for Docker validation during review. Clean up every container
  and image you create, including failed runs.
- **Do not** invent criteria or deployment gates. Score exactly what's in the
  selected repository rubric file.
- **Do not** offer to "rewrite the instruction" unsolicited. If the user asks for fixes after the scorecard, that's a separate request.
