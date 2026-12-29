# Generalized investigation benchmark

29 December 2026 · Ollama · qwen3:4b · temperature 0 · thinking off

Each run started a fresh investigation with the same previously extracted timeline for that case. Qwen selected an actor, reviewed the requested details and permission, considered an alternative lead and classified witness statements. Python verified citations and graded the saved report against the separate answer key. Extraction was held fixed. The three cases were used during development.

## Live results

| Case | Correct first actor | Correct final actor | Checks passed in runs 1–5 | Fully correct reports |
|---|---:|---:|---|---:|
| 1 | 5/5 | 5/5 | 10/11, 10/11, 10/11, 10/11, 10/11 | 0/5 |
| 2 | 0/5 | 5/5 | 13/16, 13/16, 13/16, 13/16, 13/16 | 0/5 |
| 3 | 5/5 | 5/5 | 16/20, 16/20, 16/20, 16/20, 16/20 | 0/5 |

## Review by case

- **Case 1** · `Nalin Vardhan [E05:19]` in all five runs. Unmatched checks included `M01 black_bag / approved_tablet_kit`.
- **Case 2** · `Nalin Vardhan [E04:10]` → `Ira Sahai [E04:9]` in all five runs. Unmatched checks included `authorized`, `destination`, `M01 red_G-18_folder / blank_print_master`.
- **Case 3** · `Rishit Mathur [E05:11]` in all five runs. Unmatched checks included `authorized`, `take`, `edit_changed_waiting_job`, `M01 Canal Hall message / desk_only_sound_check`.

Case 2 required a retry each time because another candidate's linked records matched more details of the request. The model named the collection crate instead of identifying the scanning van. In Case 1 the model named the expected alternative person but cited the wrong sighting. Case 3 also requires a job ID for the false lead. The current alternative-lead schema does not return that field.

## Verification after the live runs

The model granted permission in Cases 2 and 3 using approvals for different items. In Case 3 it also chose a different recording and relied on a disputed account for the effect of the edit. I replayed all 15 saved response sequences after adding scope checks. The revised reports mark those answers **Unknown**. The required answers are still missing, so the scores above did not change. The replay adds no live trials.

These scores measure consistency on known evidence. The rubric includes timeline checks that reuse the same extraction in every run. Exact citation checks cannot establish that a conclusion follows from the evidence. The mentor's unseen case has yet to be tested.

See the [benchmark instructions](README.md#repeat-live-investigations) for a fresh run with the current verifier.
