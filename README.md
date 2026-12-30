# AI Detective — Solve the Mystery

AI Detective explores how an AI system could reconstruct an incident from workplace records. A reviewer should be able to trace every conclusion to an exact quotation in the original document and see where the evidence leaves room for doubt.

## Quick start

1. Follow the [local setup](#run-a-timeline).
2. Run an investigation using the [Step 4 commands](#run-a-step-4-investigation).
3. Follow the [Case 1 demo walkthrough](DEMO.md) for new evidence and follow-up questions.

## Sample investigation reports

**Spoilers ahead.** These historical reports came from the earlier case-specific solver on 28 December 2026. To solve the cases yourself, start with the evidence below.

- [Case 1 — The Last Entry at Cedar Room](examples/case_01_report.md)
- [Case 2 — Two Green Covers](examples/case_02_report.md)
- [Case 3 — The Ten O’Clock Reminder](examples/case_03_report.md)

You can read these reports on GitHub without installing Ollama. Select a citation such as `E05:19` to jump to the original evidence in the report.

## Case 1 re-investigation with new evidence

On 30 December 2026, the generalized engine ran twice with local Qwen3 4B. The first run used six documents and **incorrectly identified Ira Sahai**. Adding [Nalin’s interview](cases/case_01/evidence/E02_nalin_interview.txt) and the [CCTV notes](cases/case_01/evidence/E05_cctv_notes.txt) changed the finding to Nalin Vardhan and revealed two contradictions in his account.

| Sample output | What to look for |
|---|---|
| [Original investigation report](examples/case_01_reinvestigation/original_report.md) | The first run relied on Ira’s chat message at `E07:15`. |
| [Revised investigation report](examples/case_01_reinvestigation/revised_report.md) | The camera recorded Nalin leaving Cedar with a matching laptop at `E05:19`. |
| [Before-and-after comparison](examples/case_01_reinvestigation/before_and_after.txt) | Compare the findings, confidence levels and citations, including the two statements challenged by the CCTV notes. |

## Case 1: The Last Entry at Cedar Room

On 15 December 2026, staff at Sairon Fieldworks, a fictional survey company in Lucknow, met to review field records. When the office administrator arrived to collect the company laptop that evening, the charger and meeting papers were still on the table. The laptop was missing.

**Who removed SF-LT-027 from Cedar Meeting Room, and was the removal authorized?**

### Recommended review order

1. Start with the [incident report](cases/case_01/evidence/E01_incident_report.txt) to establish what went missing and when it was discovered.
2. Use the [eight evidence documents](cases/case_01/evidence/) to build a timeline. Compare the three interviews with CCTV notes and access records. Check the team chat and email thread for equipment handovers and permissions.
3. Read [DESIGN.md](DESIGN.md) for the proposed approach to tracking sources, extracting events, finding relevant passages and checking quotations.
4. [View the Case 1 sample timeline](examples/case_01_timeline.json) to review Qwen3 4B's output without installing Ollama. Compare each event with its quoted source line.
5. Open [solution.json](cases/case_01/solution.json) last. It contains the reference answer, key clues, timeline and supporting quotations. Keeping it separate from the evidence lets reviewers reach their own conclusions before comparing findings.

## Case 2: Two Green Covers

On 10 December 2026, the records desk at Sairon Fieldworks in Lucknow received 24 coded worksheets. The filing sheet called for 24 signed consent forms. Both sets belonged to survey round G-18 and used the same green cover.

**Who handed the pouch containing the signed originals to the clerk at H1, where did it go and was that route authorized?**

Start with the [records discrepancy report](cases/case_02/evidence/E01_records_shortage.txt). Use the [eight documents](cases/case_02/evidence/) to follow each pouch from the packing bench to its destination. Keep the identity of the person who handed it over separate from the question of who chose its route. When you have a finding, compare it with the [Case 2 reference answer](cases/case_02/solution.json).

## Case 3: The Ten O’Clock Reminder

A Ward 6 volunteer calls the Lucknow office for bus directions. The venue in the recorded survey reminder differs from the one on the booking slip. The sound desk has two recordings, both starting with the same pair of chimes.

**Which recording went out to Ward 6 at ten, who armed that job, what effect did the last pad edit have and was the broadcast authorized?**

Start with the [callback book](cases/case_03/evidence/E01_callback_book.txt). Use the [nine records](cases/case_03/evidence/) to compare the jobs, their audiences and the operators' accounts. Check your reasoning against the [reference answer](cases/case_03/solution.json) last.

## Run a timeline

The commands below use Python 3.14 and [Ollama](https://ollama.com/download). Use your Python executable if it has a different name. From the repository root, create a virtual environment and install the JSON Schema validator.

```sh
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The tests use offline examples and simulated responses. For a live run, start Ollama locally. If the desktop app is already serving requests, skip this command. Otherwise, run it in a separate terminal.

```sh
OLLAMA_NO_CLOUD=1 ollama serve
```

In the project terminal, download the model once and run the extraction and evaluation separately.

```sh
ollama pull qwen3:4b
mkdir -p runs
python timeline.py cases/case_01 > runs/case_01.json
python evaluate.py runs/case_01.json --case cases/case_01
```

For Cases 2 and 3, use the same model and a separate output file for each.

```sh
python timeline.py cases/case_02 > runs/case_02.json
python evaluate.py runs/case_02.json --case cases/case_02
python timeline.py cases/case_03 > runs/case_03.json
python evaluate.py runs/case_03.json --case cases/case_03
```

[llm_client.py](llm_client.py) sends a single document per request to the local Ollama server on port 11434. The request includes the event schema, temperature zero and thinking disabled. To compare a larger model, pull `qwen3:8b` and pass `--model qwen3:8b` to the timeline command. Use a separate output filename for each run.

### Reading the result

- `timeline` orders dated events by their UTC instant and retains each original offset. Claims and approximate times keep their labels. Multiple accounts of one event remain separate.
- `undated` keeps statements without a usable time. Each accepted event links back to its source file, line numbers and verbatim passage.
- `time_reviews` shows the proposed and retained times when Python changes the precision or withholds an unsupported time for a claim, observation or machine record. For example, if the camera line says `18:14:08` and the model proposes `18:15:08`, the event goes into `undated` and the review records both values.
- `issues` identifies rejected records or documents that need review. The timeline command exits with status 2 for a partial result. Status 1 indicates a failed run.

Each evidence document needs at least one dated or undated event for investigation, except for [standing rules](#standing-rules) listed in `policy_documents`. The timeline evaluator can also read partial results with an explicit issue for each missing document. If validation flags a saved time or a missing document, check the source and regenerate the timeline with `timeline.py` before running a fresh investigation.

The schema restricts quotations to eligible lines in the current document. It excludes common metadata labels, greetings and interviewer prompts. This approach works best for short files with one statement per line. The model can still combine several actions in a long paragraph.

For timeline grading, [evaluate.py](evaluate.py) opens the answer key after extraction. It rechecks the citations and chronological order, then checks the required events against their actors, times, precision and source passages. The three cases have six, eight and ten required events respectively. Review the action text beside each match. A correct quotation can still be misinterpreted. A missing match may also mean the model cited a different passage.

### Case 1 verification

To check the saved sample after installing the Python dependencies, run `python evaluate.py examples/case_01_timeline.json`. The sample preserves the original output. In nine entries, `where` contains the string `"null"` for an unknown location.

A local run on 25 December 2026 with Ollama 0.40.25 and `qwen3:4b` processed all eight documents. It produced 29 dated and 13 undated entries. All 42 quotes matched the original source lines. The evaluator matched all six required timeline events. For example, the credential grant at 18:12:16 and the camera observation at 18:12:20 remained separate. These checks measure coverage of the selected events. They do not establish the accuracy of every extracted action.

### Case 2 verification

On 26 December 2026, the same model processed all eight Case 2 documents with the existing pipeline. It returned 24 dated and four undated entries. All 28 quotations matched their source lines and all eight required timeline events passed the evaluator. Python withheld four unsupported timestamps.

The model labelled the four camera observations in E04 as claims. It also dropped the uncertainty in one witness's recollection in E07. Read the quoted text before assessing either source. The timeline score does not check these distinctions.

The [Case 2 tests](tests/test_case_02.py) separately check the evidence trail by matching seal numbers, tickets and handover times. These checks validate the case design. They do not run during extraction or measure the model's ability to solve the mystery.

### Case 3 verification

On 28 December 2026, a local `qwen3:4b` run processed all nine documents. It produced 27 dated entries and three undated statements. All 30 quotations matched their source lines and all ten required timeline events passed the evaluator. Python discarded the midnight timestamps the model proposed for the three untimed staff accounts.

The listening sheet summaries omitted the venue names. The original quotes retain them. The operator card also contains standing instructions that do not appear as timed actions. Read those instructions alongside the timeline to assess the staff accounts.

The [Case 3 tests](tests/test_case_03.py) check the evidence trail independently of the model. Removing the journal, camera notes or dialler receipts breaks the link between the Ward 6 playback and a named operator.

## Search the evidence

[Retrieval](retrieval.py) uses BM25 to rank source lines across the evidence folder. It works offline without Ollama. Results include the exact quote, filename, document ID and line number. A higher score means a closer text match. It says nothing about the reliability of the source.

```sh
python retrieval.py cases/case_01 "Cedar BDG-104" --limit 5
python retrieval.py cases/case_03 "waiting job"
```

Hyphenated identifiers are whole tokens. A search for an asset ID can miss camera notes that describe the asset by colour. Try a person, location or clock reading as well.

## Check witness statements

Start Ollama as above. The first command uses the saved sample. For the other cases, generate the timelines first. The detector checks source lines and timestamps in the saved input and rejects timelines with extraction issues.

```sh
python contradictions.py cases/case_01 examples/case_01_timeline.json > runs/conflicts_01.json
python contradictions.py cases/case_02 runs/case_02.json > runs/conflicts_02.json
python contradictions.py cases/case_03 runs/case_03.json > runs/conflicts_03.json
python evaluate_conflicts.py cases/case_01 runs/conflicts_01.json
python evaluate_conflicts.py cases/case_02 runs/conflicts_02.json
python evaluate_conflicts.py cases/case_03 runs/conflicts_03.json
```

[The detector](contradictions.py) selects interview, statement and account documents by their type. Use `--witness E02` to choose a document explicitly and repeat the flag for additional documents. Ollama classifies the original witness sentences under a JSON schema. Use `--model` to change the local model.

[Python checks](comparisons.py) cover denied returns, departure times, relative order, destinations, denied actions and the effect of a change on a pending job. They compare extracted events and retrieve relevant instructions and clock checks from the original evidence. Each finding includes the disputed sentence, full source line, counter-evidence and a reason. A discrepancy warrants review and does not establish intent.

The departure check allows ten minutes for an estimate and one minute for a stated time. These are review thresholds. Linking a person to a device requires shared location evidence, matching seconds and a clock check. The comparisons depend on English wording, identifiable speakers and consistent event labels. Missing events, ambiguous links or other kinds of disagreement may produce no finding.

### Verification

On 28 December 2026, a live local `qwen3:4b` classification run used the three saved timelines. It checked 29, 10 and 8 witness sentences respectively. [Separate grading](evaluate_conflicts.py) matched both required witness and event citation pairs in each case, with no extra findings. It reads the answer key after detection and exits with status 2 for missing, ambiguous or unmatched pairs. Check the meaning and completeness of each explanation separately. The offline unit tests use simulated labels.

## Run a Step 4 investigation

Each case has a public `question.json` next to its evidence. Read the question before opening the generated report, which contains spoilers. Start local Ollama and prepare the timelines as above. The first command below uses the committed Case 1 sample.

```sh
mkdir -p runs
python investigate.py cases/case_01 examples/case_01_timeline.json --markdown runs/report_01.md > runs/report_01.json
python investigate.py cases/case_02 runs/case_02.json --markdown runs/report_02.md > runs/report_02.json
python investigate.py cases/case_03 runs/case_03.json --markdown runs/report_03.md > runs/report_03.json
```

Open the Markdown report to review the finding, authorization, people considered, contradictory accounts, alternative explanation and dated timeline. Each source link points to the original line in the evidence appendix. An unresolved attribution or permission decision produces a report and exit code 2. Input and model failures exit with code 1.

The [investigator](investigate.py) uses one [proposal loop](proposals.py) across cases. Qwen chooses a named actor and a line ID, copies the action, or abstains. [Python](evidence_trail.py) checks the proposed evidence before accepting it. A rejected proposal can be retried twice. Read the [design](DESIGN.md) for the checks and their limitations.

The report marks source quotations as **Fact**, interpretations as **Inference** and unresolved questions as **Unknown**. A quoted claim establishes what someone said. Its accuracy still needs checking. [Suspect tracking](suspects.py) includes interviewees, with the proposed actor and alternative added if needed. Confidence refers to the action. A disputed statement alone cannot identify the responsible person.

### Use a new case

Supply a folder containing `evidence/*.txt` with matching document IDs and a `question.json` such as the following.

```json
{
  "question": "Who turned the dial and was the adjustment authorized?",
  "details": {"relay": "Associated relay identifier"}
}
```

Only `question` is required. Use optional `details` for named fields, with a description containing the word `boolean` for a yes/no answer. The fields `basis` and `permission` are reserved. No case type, interview or answer key is needed. Use the same folder path for extraction and investigation. For an ungraded case keep the predictions before reviewing any reference answer.

### Standing rules

For a file containing only standing rules, use a descriptive type header and one rule per line. For example, `evidence/P01_dial.txt` could contain the following.

```text
Document ID: P01
Document type: Operating policy
Operators must obtain written approval before changing the dial.
```

If extraction returns `[]` for this file, the timeline lists `P01` in `policy_documents`. The original rule remains searchable and can be cited during investigation, follow-up and later revisions. A requirement for approval alone leaves the actual permission decision open.

Python checks the header and each sentence for English rule wording. Unrecognized wording, mixed records and malformed responses may need review. If the output contains `No events returned`, check the document type and source before rerunning extraction.

### Grade a report offline

```sh
python evaluate_report.py cases/case_01 runs/report_01.json
python evaluate_report.py cases/case_02 runs/report_02.json
python evaluate_report.py cases/case_03 runs/report_03.json
```

[The evaluator](evaluate_report.py) first rebuilds the report with the saved timeline, recorded model responses and current evidence. It then opens the separate key to check the actor, permission, case-specific facts, key events, conflict pairs and false lead. The false-lead check compares the person, applicable job ID, clue and supporting citations. Review the meaning of the explanation and the confidence level yourself. A citation match cannot establish that an interpretation is correct.

On 28 December 2026, local Qwen3 4B investigation runs on the saved timelines matched 11 of 11 checks for Case 1, 16 of 16 for Case 2 and 20 of 20 for Case 3. These are checks on the three authored cases. The offline unit tests use simulated model choices. The [sample investigation reports](#sample-investigation-reports) are Markdown copies from that earlier solver. Regenerate JSON reports for the new schema before grading. The JSON files used for offline grading stay in the ignored `runs/` directory.

### Repeat live investigations

[Read the benchmark and Step 6.3 offline review](BENCHMARK.md). All 15 historical follow-up investigations passed the rubric at the time. Under the stricter permission check, the five saved Case 2 response sequences each score 15/16 because the cited approval covers different items. Cases 1 and 3 retain full scores. The updated prompt still needs a fresh live benchmark.

With local Ollama running, use [benchmark.py](benchmark.py) to run five fresh investigations per saved timeline. Each trial includes actor selection and the downstream review steps when applicable. The benchmark uses the same timeline in every trial and does not repeat extraction.

```sh
python benchmark.py cases/case_01 examples/case_01_timeline.json --save runs/trials_01
python benchmark.py cases/case_02 runs/case_02.json --save runs/trials_02
python benchmark.py cases/case_03 runs/case_03.json --save runs/trials_03
```

Use a new directory for each `--save` or omit it to print just the summary. The benchmark grades predictions after all trials. It reports the actor separately from a pass on every available check. Errors and abstentions stay in the denominator. Without a key, scores are null. A minimal grading key is a `solution.json` containing `must_find.culprit`. The three authored cases include a fuller rubric.

## Project status

Steps 5.1–5.4 cover follow-up questions, re-investigation, regression checks and the [demo walkthrough](DEMO.md). The mentor’s unseen Case 4 and final review remain pending.

The regression suite includes incomplete evidence, duplicate events, partial identifiers and modified reports. Run `python -m unittest discover -s tests -v` for offline tests. With local Ollama running, `python -m unittest tests.live_regression -v` exercises Case 1 re-investigation and a cited follow-up with Qwen. The [benchmark](BENCHMARK.md) records earlier five-run results on the three development cases. These cases cannot establish accuracy on unseen evidence.
