# Case 1 demo walkthrough

The walkthrough contains spoilers. Use local Ollama with Qwen3 4B and run commands from the repository root in the activated virtual environment.

## Prepare

Follow the [setup instructions](README.md#run-a-timeline). Start Ollama if it is not already running, then ensure `qwen3:4b` is installed. The demo starts with six documents and a filtered saved timeline. It keeps the answer key out of the demo folder.

```sh
mkdir -p runs
python -m scripts.prepare_demo runs/demo_inputs
```

Choose a new output directory if this one already exists. The preparation command refuses to overwrite it.

## Show the initial investigation

```sh
python investigate.py runs/demo_inputs/case_01 runs/demo_inputs/timeline.json --markdown runs/demo_original.md > runs/demo_original.json
```

Open `runs/demo_original.md`. With the current checks, the available evidence should leave the actor unresolved. Exit status 2 means an unresolved finding or permission decision and a report was saved.

## Add the interview and CCTV notes

```sh
python reinvestigate.py runs/demo_inputs/case_01 runs/demo_original.json cases/case_01/evidence/E02_nalin_interview.txt cases/case_01/evidence/E05_cctv_notes.txt --output runs/demo_revision
```

Open `runs/demo_revision/report.md` and `runs/demo_revision/changes.txt`. Compare the findings and inspect the cited lines. The revised case is copied under `runs/demo_revision/cases/case_01`. Each run may vary with the model and extracted events.

## Ask a follow-up

```sh
python follow_up.py runs/demo_revision/cases/case_01 runs/demo_revision/report.json "What contradicted Nalin's claim that he did not return?"
```

Look for **Inference** with the denial at `E02:17`, the earlier exit at `E05:14` and the later entry at `E05:18`. The separate dispute about leaving the office answers a different question. If the model selects that dispute, the follow-up returns **Unknown** with exit status 2. Review the revised report's conflicting accounts.

## Close the demo

Show the report's Fact, Inference and Unknown labels, its source appendix and the limits on conclusions about intent. The [historical samples](README.md#case-1-re-investigation-with-new-evidence) show an earlier run that incorrectly selected Ira before the stricter checks.

For a repeatable live regression check run `python -m unittest tests.live_regression -v`. It requires local Ollama and can take several minutes. Offline tests run with `python -m unittest discover -s tests -v` and use simulated model responses.
