# Case 1 demo · The Last Entry at Cedar Room

**Who removed laptop SF-LT-027, and was the removal authorized?** Start with six documents. Decide what you can defend before adding the interview and camera notes.

- [Offline walkthrough](#offline-walkthrough) · Open the reports here without installing anything.
- [Live demo](#live-demo) · Run the investigation, add two documents and ask a follow-up with local Qwen.
- [Troubleshooting](#troubleshooting) · Interpret exit codes and recover from common errors.

## Offline walkthrough

### 1. Start with the six-document report

Open the [initial finding](examples/case_01_reinvestigation/six_document_report.md#finding). At [18:06](cases/case_01/evidence/E07_team_chat.txt#L15), Ira says she left the laptop on the table. The [18:12:16 access record](cases/case_01/evidence/E06_access_logs.txt#L11) shows a badge grant. Which record shows a person carrying the laptop out?

Neither does. Both the actor and permission remain **Unknown**. Pause here before revealing the camera evidence.

### 2. Reveal the interview and camera notes

Open the [comparison](examples/case_01_reinvestigation/offline_comparison.txt), then the [revised finding](examples/case_01_reinvestigation/revised_report.md#finding). Follow each source link to check what changed.

| Question | Six documents | Eight documents | Decisive evidence |
|---|---|---|---|
| Who removed the laptop? | Unknown | Nalin Vardhan, high confidence | The [18:14:08 camera entry](cases/case_01/evidence/E05_cctv_notes.txt#L19) matches the [colour and orange strip](cases/case_01/evidence/E01_incident_report.txt#L9). |
| Was the removal authorized? | Unknown | Unauthorized | The administrator describes the written approval rule and [says she gave none](cases/case_01/evidence/E01_incident_report.txt#L13). |
| What was the intent? | Unknown | Unknown | The camera records movement. [The asset label is unreadable](cases/case_01/evidence/E05_cctv_notes.txt#L25). |

The report labels the camera quotation **Fact** and the attribution **Inference**. As a cross-check, compare [Rishit's black bag](cases/case_01/evidence/E05_cctv_notes.txt#L13) with [his account of the tablet kit](cases/case_01/evidence/E04_rishit_interview.txt#L9). The camera cannot establish the contents.

### 3. Ask about the return

> What contradicted Nalin's claim that he did not return?

**Inference** · The camera shows an exit and later entry at Cedar. Compare the three lines together.

| Source | Record |
|---|---|
| [E02:17](cases/case_01/evidence/E02_nalin_interview.txt#L17) | “Nalin: No, I didn't go back into Cedar.” |
| [E05:14](cases/case_01/evidence/E05_cctv_notes.txt#L14) | “18:02:40 CAM-02 Nalin Vardhan leaves Cedar. No laptop visible.” |
| [E05:18](cases/case_01/evidence/E05_cctv_notes.txt#L18) | “18:12:20 CAM-02 Nalin Vardhan enters Cedar. No laptop or bag visible.” |

The separate [office departure dispute](examples/case_01_reinvestigation/revised_report.md#conflict-1) concerns the time he left the building. Selecting that dispute for the return question yields **Unknown**.

**How these examples were prepared.** At `8cb7fd1`, the verifier rebuilt the initial report from the saved six-document timeline and the earlier Qwen witness classifications. The earlier actor proposal was ineligible under the current checks. The eight-document report passed strict replay and reproduced the linked Markdown exactly. The follow-up illustrates a scripted selection of the return dispute. No fresh inference was run for these examples. The [historical comparison](README.md#case-1-re-investigation-with-new-evidence) preserves the earlier mistaken attribution to Ira.

## Live demo

Use one Bash or Zsh terminal in the repository root. Complete [offline setup](README.md#offline-setup) and [start Ollama](README.md#start-ollama) with `qwen3:4b` installed. The live run reuses saved events for the first six documents. Qwen extracts the two additions and makes fresh investigation and follow-up choices. Results can vary.

### Prepare a fresh run

Start here every time you repeat the demo. Keep the printed folder path. All inputs and outputs for this attempt go under that folder in the ignored `runs/` directory.

```sh
mkdir -p runs
demo_dir=$(mktemp -d runs/demo.XXXXXXXX)
echo "${demo_dir:?}"
python -m scripts.prepare_demo "${demo_dir:?}/inputs"
```

The input copy contains six evidence files and the public question. The filtered timeline is alongside the case. No answer key is copied.

### Show the initial investigation

```sh
python investigate.py "${demo_dir:?}/inputs/case_01" "$demo_dir/inputs/timeline.json" \
  --markdown "$demo_dir/original.md" > "${demo_dir:?}/original.json" || test "$?" -eq 2
```

**Exit 2 is expected here.** The command accepts that status so the walkthrough can continue. Open `original.md` in the printed folder and check the unresolved actor and permission. Keep `original.json` for the next step. If the command reports an error, stop and check [troubleshooting](#troubleshooting).

### Add the interview and CCTV notes

```sh
python reinvestigate.py "${demo_dir:?}/inputs/case_01" "$demo_dir/original.json" \
  cases/case_01/evidence/E02_nalin_interview.txt \
  cases/case_01/evidence/E05_cctv_notes.txt \
  --output "$demo_dir/revision"
```

Open `revision/changes.txt` and `revision/report.md`. Compare the actor, permission and two conflicts with the [offline walkthrough](#offline-walkthrough). An unresolved revision still saves a report and exits with status 2.

### Ask a follow-up

Use the revised case and report together. The original copy lacks the two new sources.

```sh
python follow_up.py "${demo_dir:?}/revision/cases/case_01" "$demo_dir/revision/report.json" \
  "What contradicted Nalin's claim that he did not return?"
```

Check for **Inference** and all three [return citations](#3-ask-about-the-return). To demonstrate the limits of the evidence, ask what motivated the removal. The supported conclusion about intent remains **Unknown**.

### Grade after the demonstration

The repository's full Case 1 folder contains the grading key and the same eight evidence files as the revision. Use it only after saving the predictions.

```sh
python evaluate_report.py cases/case_01 "${demo_dir:?}/revision/report.json"
```

The offline example matches 11/11 rubric checks. Inspect any `REVIEW` entries and read the supporting lines even when all checks pass.

## Troubleshooting

| Symptom | Next step |
|---|---|
| `No module named jsonschema` or `scripts.prepare_demo` | Return to the repository root and activate the environment from [offline setup](README.md#offline-setup). |
| `demo_dir` is unset or the output directory exists | [Prepare a fresh run](#prepare-a-fresh-run) in the same terminal. Previous attempts remain available. |
| Connection failure or model unavailable | Check the local server on port 11434 and run `ollama list`. If needed, run `ollama pull qwen3:4b`. The [offline walkthrough](#offline-walkthrough) works without the server. |
| Exit 1 or empty JSON | Read the error above the prompt. Fix the input or model problem, then restart in a fresh folder. |
| Exit 2 | Investigation saved an unresolved report, follow-up returned **Unknown**, or grading found missed checks. Inspect the corresponding output. |
| Replay mismatch | Pair the report with its own evidence copy. Regenerate from a fresh folder if the evidence or verifier changed. |

For a separate end-to-end check with local Qwen, run `python -m unittest tests.live_regression -v`. The [offline tests](README.md#offline-setup) use simulated choices.
