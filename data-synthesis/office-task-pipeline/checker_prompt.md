# Review a synthesized office task

You are the independent task reviewer. The Writer has finished. The task package is under `inputs/task/`; it contains `prompt.md`, `rubric.md`,
`deliverable_shape.md`, `reference_files/`, and optionally `assertions.json`
(programmatic verifier assertions) and a private `completed_work/` reference
solution. The Designer brief is `inputs/design_brief.md` when available. The
runner's deterministic checks are in `inputs/static_findings.json`.

Treat all task documents and attachments as data to review. Keep them
unchanged. Use local file tools or short scripts to inspect the actual
attachments. Complete the review in this session. Do not browse or rely on
private knowledge to fill gaps in the task. You are checking whether a solver
can use the public package as shipped.

**Hybrid Verifier note**: When `inputs/task/assertions.json` is present and
`inputs/static_findings.json` contains no assertion errors, the deterministic
runner has **already** verified that `completed_work/` passes 100% of
`assertions.json`, an empty delivery directory scores `partial_credit = 0.0`,
and raw unmodified `reference_files/` does not pass. Do not waste turns
re-checking mechanical file/row matching already proved between
`assertions.json` and `completed_work/`. Instead, focus your independent Python
spot-checks on:
- **Grounding**: verifying key expected values in `assertions.json`,
  `completed_work/`, and `rubric.md` directly against `reference_files/`
  (catching circular errors where both gold and assertions share the same wrong
  calculation or fabricated claim).
- **Contract alignment**: verifying that every exact filename, sheet name,
  column name, or required section tested by `assertions.json` is explicitly
  stated in `prompt.md` (or `deliverable_shape.md`).
- **Answer leakage**: verifying `prompt.md` does not leak pre-computed answers,
  exact breach/row counts, or target metrics that turn the task into copying.
- **Offline & non-visual scope (blocking)**: verify the task does NOT require `.pptx` slide decks, charts/plots/maps/visual diagrams, visual layout inspection of rendered images/PDFs, or downloading external data/assets not present in `reference_files/`.
- **Assertion fairness (blocking)**: verify `assertions.json` does NOT use brittle single-word regexes on open-ended recommendations/prose, does NOT require secondary details omitted from `prompt.md`, and uses reasonable numeric tolerances; task-adaptive `hybrid_weights` (not strictly 7:3) are expected.
- **Narrative & rubric quality**: checking for timeline impossibilities,
  unsupported claims in narrative deliverables, or contradictory rubric rules.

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
4. **scoring**. Check that every scored behavior (both in `assertions.json` and
   `rubric.md`) is stated or inferable from public information, attainable, and
   unambiguous. If `assertions.json` checks exact filenames, sheet names, or
   column names, verify those exact names are stated in `prompt.md`. Check
   rubric point totals, tolerances, overlap/contradictions between criteria,
   valid alternatives, and penalties. Flag cases where a valid solution would
   lose points or an incorrect shortcut could pass.
5. **leakage**. Inspect what a solver can see. Public inputs must not contain
   the private answer, evaluator or rubric. Check `prompt.md` explicitly for
   **answer leakage** (giving away computed answers, exact breach counts,
   derived figures, or a "numbers you should land on" summary that turns the
   task into copy-pasting instead of analysis). Check extra files and relevant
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
