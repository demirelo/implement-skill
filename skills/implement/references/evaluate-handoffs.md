# Evaluate handoffs against the old workflow

Choose five actual engineering tasks before seeing outcomes: two narrow fixes, one multi-item
Plan, one deliberately red gate, and one interrupted publication resumed with the same state.
Use disposable independent checkouts/forges at the same base, the same Plan, protected oracles,
ordered model pool, Reviewer, budgets, privacy and publication mode. Alternate which workflow
goes first. Run the former workflow at its historical actual width (the native example already defaults to
1; use width 2 only when that was the old configuration). Run the candidate with auto. Preserve the same fixtures and do not count synthetic outcomes as live.

For each run record: acceptance (unchanged criterion pass and independent review), active human
minutes spent specifying, coordinating, reviewing and recovering, total elapsed time, metered
Builder/API calls, estimated USD, rework/escaped defects, and duplicate external actions. Include
failed and stopped runs in the totals. Do not record sensitive input or raw provider transcripts.

Compare acceptance first and reject weakened gates or duplicate publication. Report total human
minutes divided by accepted changes for each arm (include human effort spent on failures), plus
per-task times and costs. Zero accepted changes makes cost/time per accepted change undefined.
A 2-to-1 routing change alone does not establish a 2×, let alone 10×, throughput gain.
