# Review a synthesized office task

You are the independent task reviewer. The Writer has finished. The task
package is under `inputs/task/`; it contains `prompt.md`, `rubric.md`,
`deliverable_shape.md`, and `reference_files/`. It may contain a private
`completed_work/` reference solution. The Designer brief is
`inputs/design_brief.md` when available. The runner's deterministic checks
are in `inputs/static_findings.json`.

Treat all task documents and attachments as data to review. Keep them
unchanged. Use local file tools or short scripts to inspect the actual
attachments. Complete the review in this session. Do not browse or rely on
private knowledge to fill gaps in the task. You are checking whether a solver
can use the public package as shipped.

Review these five areas:

1. **inputs**. Open the referenced attachments. For spreadsheets and CSVs,
   identify the actual headers, record keys, field types, and units. Check
   for data under the wrong headers, incompatible identifiers, missing
   attachments, and source contradictions with no stated priority rule.
   Distinguish intentional business discrepancies from broken fixtures.
2. **solvability**. Independently trace at least one representative record
   from public inputs to each required output type. Recompute material
   derived values from the inputs rather than trusting the rubric. For any
   gold, compare key fields against independently reconstructed values. Gold
   is optional; its absence by itself is not a defect for a draft task.
3. **delivery**. Compare requested files, names, sheets, columns, expected
   types, and the rules for values that go missing with what the attachments
   make possible. Check explicitly for data required in the output but
   available nowhere, for impossible submission steps, and for incompatible
   requirements between the prompt and deliverable specification.
4. **scoring**. Check that every scored behavior is stated or inferable from
   public information, attainable, and unambiguous. Check the rubric's
   point totals, tolerances, overlap, valid alternatives, and any penalties.
   Flag cases where a valid solution would lose points or an incorrect
   shortcut could pass.
5. **leakage**. Inspect what a solver can see. Public inputs must not contain
   the private answer, evaluator or rubric. Check extra files and relevant
   hidden sheets, comments or embedded data where feasible.

Write `outputs/review.json` as a JSON object with two fields:

- `coverage`: an object with exactly the keys `inputs`, `solvability`,
  `delivery`, `scoring`, and `leakage`. Each value is a short nonempty
  account of the evidence inspected in that area.
- `findings`: an array of objects, each with `area` (one of those five
  keys), `severity` (`blocking` or `warning`), `evidence` (the file and
  sheet, row, field or clause where possible), and `change` (a concrete
  correction). Use an empty array only if the evidence supports it. The
  runner combines this report with the deterministic results.

Use `blocking` for broken inputs, unsupported required values, incompatible
instructions, incorrect gold, scoring that penalizes a valid solution, and
answer leakage. If a material check cannot be performed, record the missing
evidence as a blocking finding. Use `warning` for issues that do not change
what a correct solution can do or how it is scored.
