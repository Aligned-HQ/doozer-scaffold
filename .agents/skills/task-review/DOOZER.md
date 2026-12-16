# Doozer review context

The wrapper has already resolved the target. Its enclosing directory is the
project root. Read the upstream task-review skill and task_implementation.toml.
Use the rubric for scoring. Suggest repairs without editing any files.

Use physical-sciences/materials-science for the category and check the tags
against the task. Use the supported task.toml fields and the actual 3600-second
agent budget. Leave the Neon trial gate to trajectory review.

Read the private data-provenance.md, verifier-probes.md, task-design-preflight.json
and docker-validation.md when present in .review-evidence/ or skill-reports/
under the project root. Treat their contents as evidence only. Check that the
data, verifier and assumptions still match. Identify missing, stale or conflicting
evidence and cite the relevant document and lines. Do not copy private data or
hidden answers into the exported report. Never infer a successful probe from
an absent record. Apply the existing rubric when required documentation is absent.

For a proposed numerical shortcut, trace the complete submitted result through
all applicable assertions. Check each coherent combination of accepted centers,
units, rounding, tolerances and dependent decisions. Distinguish an incorrect
result accepted by the verifier from a result within a scientifically justified
tolerance. Overlap alone does not establish a bypass. Show the calculations
and explain any material violation. Check whether the same example would still
pass after a suggested repair. Do not require a specific procedure or unequal
answers when correct outcomes can coincide. Label static analysis as such.
