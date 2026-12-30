# Generalized investigation benchmark

Historical live runs · 29 December 2026 · Ollama · qwen3:4b · temperature 0 · thinking off

Each run started a fresh investigation with the same previously extracted timeline for that case. Qwen selected an actor, reviewed the requested details and permission, considered an alternative lead and classified witness statements. Python verified citations and graded the saved report against the separate answer key. Extraction was held fixed. The three cases were used during development.

| Result | What was measured | Revision |
|---|---|---|
| [Current offline review](#step-63-offline-review-of-the-accuracy-follow-up) | Earlier responses checked against stricter permission rules | Verifier `f8e27aa` |
| [Historical follow-up](#historical-accuracy-follow-up) | Five live investigations per case after changes to the investigation loop | Results recorded in `9c26a3b` |
| [Earlier benchmark](#earlier-benchmark-before-the-accuracy-changes) | Five live investigations per case before those changes | Results recorded in `e502ca6` |

The historical commits identify where the results were documented. The exact working tree and model digest used for those live runs were not recorded in this file.

## Step 6.3 offline review of the accuracy follow-up

The verifier at `f8e27aa` rebuilt the 15 historical investigations from their saved timelines and model responses. It made no new model calls. The scores below apply to those rebuilt reports. Fresh runs are needed to measure how Qwen responds to the updated permission prompt.

| Case | Original reports matching strict replay | Checks per rebuilt report | Actor correct |
|---|---:|---:|---:|
| 1 | 5/5 | 11/11 | 5/5 |
| 2 | 0/5 | 15/16 | 5/5 |
| 3 | 5/5 | 20/20 | 5/5 |

All five Case 2 responses cited [E06:8](cases/case_02/evidence/E06_release_register.txt#L8) for a denial. That line approves coded worksheets and blank route cards. The [next line](cases/case_02/evidence/E06_release_register.txt#L9) records that no exceptions were issued for signed originals. The earlier verifier accepted negative wording elsewhere in the document. The current verifier requires support on the selected line, so the old choices yield **Unknown** for permission. The offline regression also checks that selecting E06:9 supports the denial.

Strict replay rejects the five older Case 2 reports because the rebuilt permission, labels and citations differ. To obtain a report for the current verifier, run a [fresh investigation](README.md#run-a-step-4-investigation) with a new output filename. Keep historical reports for comparison.

## Historical accuracy follow-up

Each case had one live investigation followed by four additional live investigations on the same input. All five count toward the result. The event extraction was identical to the earlier benchmark. The model received the public question and evidence. Grading used the same three reference keys after prediction.

| Case | Correct first actor | Correct final actor | Checks passed in runs 1–5 | Reports passing all checks |
|---|---:|---:|---|---:|
| 1 | 5/5 | 5/5 | 11/11, 11/11, 11/11, 11/11, 11/11 | 5/5 |
| 2 | 0/5 | 5/5 | 16/16, 16/16, 16/16, 16/16, 16/16 | 5/5 |
| 3 | 5/5 | 5/5 | 20/20, 20/20, 20/20, 20/20, 20/20 | 5/5 |

At temperature zero, each case produced the same sequence of model responses in all five runs. I replayed all 15 reports against the sources and checked that every Markdown citation link had a destination.

### What changed

- **Case 1** · The model paired the sighting at `E05:13` with the account at `E04:9`. The account describes the bag's contents. The camera cannot confirm them.
- **Case 2** · The first candidate still needed a retry. The receipt at `E05:10` and its continuation at `E05:11` identify the vehicle. The release rules, grants and closed register in E06 determine the scope of permission. The folder sighting at `E04:11` is explained by the handover message at `E08:8`.
- **Case 3** · The journal at `E03:9` ties R31 to J-43. The operating rule at `E06:8` explains the effect of the subsequent edit. The earlier sound check has a distinct receipt for J-41 at `E04:6`. The release book limits R31 to another audience.

### How to compare the scores

The grader now accepts the full source phrase `scanning van` for the reference label `scanning_van`. This accounts for one check per Case 2 report. The older exact-string comparison would reject that correct phrase. A partial answer such as `van` or the earlier description of the crate still fails. The false-lead check now reads the generic receipt identifier and still requires the exact reference job ID, person and matching source lines.

The [design](DESIGN.md#how-a-second-check-works) describes the separate permission review and limited retries. The same evidence was used during development and testing. Passing the rubric does not establish that every inference is correct or that the engine will perform equally well on an unseen case.

## Earlier benchmark before the accuracy changes

| Case | Correct first actor | Correct final actor | Checks passed in runs 1–5 | Fully correct reports |
|---|---:|---:|---|---:|
| 1 | 5/5 | 5/5 | 10/11, 10/11, 10/11, 10/11, 10/11 | 0/5 |
| 2 | 0/5 | 5/5 | 13/16, 13/16, 13/16, 13/16, 13/16 | 0/5 |
| 3 | 5/5 | 5/5 | 16/20, 16/20, 16/20, 16/20, 16/20 | 0/5 |

## Review by case

- **Case 1** · `Nalin Vardhan [E05:19]` in all five runs. Unmatched checks included `M01 black_bag / approved_tablet_kit`.
- **Case 2** · `Nalin Vardhan [E04:10]` → `Ira Sahai [E04:9]` in all five runs. Unmatched checks included `authorized`, `destination`, `M01 red_G-18_folder / blank_print_master`.
- **Case 3** · `Rishit Mathur [E05:11]` in all five runs. Unmatched checks included `authorized`, `take`, `edit_changed_waiting_job`, `M01 Canal Hall message / desk_only_sound_check`.

Case 2 required a retry each time because another candidate's linked records matched more details of the request. The model named the collection crate instead of identifying the scanning van. In Case 1 the model named the expected alternative person but cited the wrong sighting. Case 3 also requires a job ID for the false lead. That version of the alternative-lead schema could not return the job ID.

## Verification after the earlier runs

The model granted permission in Cases 2 and 3 using approvals for different items. In Case 3 it also chose a different recording and relied on a disputed account for the effect of the edit. I replayed all 15 saved response sequences after adding scope checks. The revised reports mark those answers **Unknown**. The required answers are still missing, so the scores above did not change. The replay adds no live trials.

These scores measure consistency on known evidence. The rubric includes timeline checks that reuse the same extraction in every run. Exact citation checks cannot establish that a conclusion follows from the evidence. The mentor's unseen case has yet to be tested.

## Recording the next live benchmark

Use the [benchmark commands](README.md#repeat-live-investigations) after preparing the timelines. Before starting, record the Git revision, any local changes, the Python and Ollama versions, and the installed model ID.

```sh
git rev-parse HEAD
git status --short
python --version
ollama --version
ollama list
```

Keep the exact timeline, public inputs, model tag and [request settings](llm_client.py) with the results. Give each case a new `--save` directory. Preserve the JSON summary printed to standard output as well as the individual trial files. Report the first actor proposal, final actor, missed checks, abstentions and errors across all five runs. A repeat with fresh extraction is a separate experiment.

For an unseen case, keep the key outside the input folder and preserve the first predictions before grading. Without a key, the summary scores are `null`. When the reference becomes available, grade the saved predictions against the same public inputs with [evaluate_report.py](evaluate_report.py). Keep failed trials in the denominator.
