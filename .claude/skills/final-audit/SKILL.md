---
name: final-audit
description: Audit a passing Harbor task's final instruction, verifier and trajectory evidence for material ambiguities and hidden requirements. Use as the last pipeline gate or when a final contract audit is requested; do not repair the task.
---

# Final contract audit

Audit the enclosing task after its validation and trajectory review.
If the target is the inner task/ directory, use its parent for reports and trajectories. Review the
contract independently: an earlier PASS or successful reference route is not
proof that a solver can derive every accepted outcome from the public inputs.
This is a focused contract audit, not another difficulty or full-rubric review.

Read the complete instruction.md and tests/test_outputs.py (including helpers
and fixtures), the public specifications they reference, the trajectory review
and its supporting submitted answers/failing assertions. Inspect solution code
and fixture builders where needed to understand private preprocessing. Read
existing verifier probes; successful routes sharing the same assumption do not
establish that alternatives are accepted.

Check the following against the actual shipped data:

- **No undisclosed data-corruption traps or silent-override penalties.** Inspect
  the shipped input files, private metadata/notes (`task.toml`,
  `solution/process.md`), `solve.py`, `tests/test_outputs.py`, and failing
  rollouts for deliberately injected and undisclosed data corruption (such as
  swapped or transposed column headers, shuffled sample IDs or timestamps,
  falsified unit headers, or silently remapped labels). FAIL if the reference
  solution or verifier relies on silently overriding or relabeling input files
  without explicit authorization in `instruction.md`, or if the verifier penalizes
  faithful reporting or a stated fallback (`incompatible`, `undetermined`,
  `investigate`) in favor of silent unauthorized relabeling. Specifically check
  failing rollouts for agents that detect the anomaly, compute or note the
  counterfactual science in prose, and decline to silently remap inputs without
  permission — that pattern is a confirmed contract defect, never genuine
  scientific difficulty. Private author intent or a better fit after relabeling
  never justifies an undisclosed override.
- Apply `well_specified`, `structured_data_schema` and `test_instruction_alignment`
  from the root `task_implementation.toml`. Check explicit filenames in
  `instruction.md` and the exact schema in that instruction or a clearly
  referenced public specification. Examples alone are insufficient.
- For numbers graded directly against a reference, the instruction must give
  the matching acceptance tolerance or required precision. Distinguish these
  from solver settings, verdict-only quantities and the private accuracy
  cutoff allowed for time-budgeted optimization.
- Missingness, domain masks, coordinate provenance, checker trust and other
  data-generation assumptions needed to identify the result are supplied or
  uniquely established by evidence. A plausible inference is not automatically
  a uniquely established fact.
- Competent readings of outcome phrases converge within acceptance, or the
  verifier accepts their family. Examine sampling populations, uncertainty,
  thresholds, topology conventions, statistical estimands and latent identity.
- Reference filtering, normalization, non-default tool settings and private
  masks do not silently select a materially different problem. Trace the
  literal public configuration through the verifier.
- The verifier accepts scientifically valid alternatives, null/degenerate
  outcomes where supported, and improved quality in the appropriate direction.
  It must not silently substitute one estimator for an unidentifiable target.
- Trajectory failures are attributable to wrong science rather than a contract
  defect. Revisit the review's convergence reasoning; do not simply repeat its
  verdict or equate raw matching, placeholder inference, faithful refusal to
  silently override undisclosed corrupted inputs, or a failed control with an
  established scientific conclusion.

Use a proportional researcher standard. Do not demand a recipe, the expected
answer, every conventional cutoff, or every detail of method selection. Missing
ordinary expertise is not a defect. A defect must affect an accepted result or
prevent a supported answer. Missing required schema or direct grading
tolerances leave the acceptance contract unresolved even if a trial guessed correctly. Distinguish confirmed mismatches, material unresolved
assumptions and optional clarity improvements. A warning alone does not fail.
When a suspected material ambiguity cannot be resolved from the supplied files,
record the precise missing evidence and fail the gate; do not invent a
counterexample or claim an alternative has passed a verifier you did not run.

Do not edit task/, trajectories/, prior reports or the status file. Do not run
Harbor, the oracle or the verifier. Small independent diagnostic calculations
are allowed. State what was and was not executed. Do not ask other agents to
perform the audit.

Return the report as final Markdown; the wrapper saves it. Start with exactly
**Status:** PASS or **Status:** FAIL. Include these headings:

## Contract audit

State the task identity and the precise scope reviewed.

## Findings

For each material issue give: affected output; instruction and verifier
file:line evidence; the differing interpretations or missing input; quantified
acceptance impact when available; trajectory-review implication; and the
smallest repair. Identify whether it is confirmed or requires clarification.
If there are none, say no material issue was found. List optional advisories
separately and do not count them as failures.

## Repair scope

For FAIL, prescribe only the minimal change needed to restore a fair outcome
contract. Prefer accepting the defensible family, correcting a fixture, shipping
missing data/configuration, or a short outcome-level clarification. Preserve
scientific scope and difficulty. Do not add an unrelated challenge, inject undisclosed
data-corruption traps (such as swapped headers, shuffled labels/timestamps, or
falsified units), require silent unauthorized input relabeling, tighten a
tolerance, disclose the answer, or prescribe the solution procedure. When an
undisclosed data-corruption trap is found, prescribe fixing the corrupted input
data (or explicitly authorizing remediation and accepting faithful reporting /
stated fallbacks) rather than keeping the trap. Existing validation, Harbor and
trajectory gates must run again after the repair.

## Evidence and limits

Name the files/trajectory evidence examined and any diagnostic calculations.
Explicitly state any remaining evidence limitation. A PASS means no material
contract issue was found in this review, not proof of universal correctness.
