# Step 6.7 · Engine freeze and Case 4 review

**30 December 2026 · Ready for a blind run.** Case 4 and the mentor’s final review are pending. The annotated tag `engine-freeze-6.7` identifies commit `c9056026b5d678b6e6c57bcf6a50d2b699766c1b`. Use that commit for extraction, prompts, verification, investigation and grading. Only README.md and BENCHMARK.md changed since the [Step 6.6 live run](BENCHMARK.md#step-66-live-regression-and-benchmark).

## Readiness checks

| Offline check | Result |
|---|---|
| Python 3.14.6 and jsonschema 4.26.0 | `pip check` passed. The [requirements](requirements.txt) allow other compatible versions. |
| [Full suite](README.md#offline-setup) | 139/139 passed in the working tree and again in a clean Git archive using the same environment. |
| Case 1 | 6/6 timeline events matched. Search returned cited lines. Demo preparation produced six documents without a key. |
| Blind replay on Cases 1–3 | Using the 15 saved response sequences, the benchmark reproduced every report without keys. Scores stayed `null`. Grading separate copies with keys reproduced all three summaries. |

Step 6.7 used no new model calls. The [live benchmark](BENCHMARK.md#case-2-authorization) required an actor retry on all five Case 2 trials. Performance on unseen evidence is still unknown.

## Before opening Case 4

Use one Bash or Zsh terminal at the repository root with the [environment active](README.md#offline-setup). This exports the frozen revision to a new ignored directory without changing the working tree. Keep the printed path. Stop on a setup error.

```sh
mkdir -p runs
run=$(mktemp -d runs/heldout.XXXXXXXX)
echo "${run:?}"
mkdir "${run:?}/engine" "$run/case_04" "$run/case_04/evidence"
git archive c9056026b5d678b6e6c57bcf6a50d2b699766c1b | tar -x -C "${run:?}/engine"
python --version
python -m pip check
```

[Start local Ollama](README.md#start-ollama). Record `ollama --version` and `ollama list`. Compare the model ID with `359d7dd4bcda` and the [Step 6.6 settings](BENCHMARK.md#run-details). Document any environment difference before comparing scores.

## Predict before grading

Copy only the public [question and evidence](README.md#use-a-new-case) into `$run/case_04/`. Keep the answer key outside this folder and unread. Check the file count, UTF-8 text and document IDs. Preserve the original wording and source lines. Keep any format conversion notes with the run.

```sh
python "${run:?}/engine/timeline.py" "$run/case_04" --model qwen3:4b > "${run:?}/timeline.json"
```

Continue only on exit 0. Keep a partial timeline (exit 2) or record a failure (exit 1). Review missing documents, time adjustments and quoted lines. Preserve the first attempt and document any later corrections separately.

```sh
python "${run:?}/engine/benchmark.py" "$run/case_04" "$run/timeline.json" \
  --count 5 --model qwen3:4b --save "$run/trials" > "${run:?}/summary.json"
```

The benchmark writes the trial files after the batch. Keep `trial_1.json` as the first prediction and preserve all five files and the summary before opening the key. Check for errors even when the batch finishes. Without a key both aggregate scores must be `null`. Record interruptions and failed attempts. Use a new run directory for any repeat.

## Final review with the mentor

1. Make a separate grading copy ending in `graded/case_04/` with the same question and evidence. Add the compatible `solution.json` there only. If no compatible key exists, retain unscored predictions for manual review.
2. Run `python "$run/engine/evaluate_report.py" "$run/graded/case_04" "$run/trials/trial_1.json"` for each saved report, changing the trial number. Record errors separately. Keep all five trials in the denominator. Report first and final actor choices, authorization, missed checks and unresolved answers.
3. Check source meaning, clocks, conflicting accounts and permission scope manually. Search can return a header such as [the door label](cases/case_01/evidence/E06_access_logs.txt#L4). A header alone cannot establish an event. Review the exact decision line for the item and recipient.
4. Keep the frozen results intact. Record any later engine changes under a new revision and report follow-up runs separately.
