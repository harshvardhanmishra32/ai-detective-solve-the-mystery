# AI Detective · Investigation design

## From evidence to a report

```mermaid
flowchart TD
    E["Evidence files"] --> T["Extract and validate events"]
    E --> I["Index original lines"]
    T --> A["Investigate with local Qwen"]
    I --> A
    Q["Public question"] --> A
    A --> R["Verify proposals and build a cited report"]
    R --> F["Replay report for follow-up questions"]
    R --> U["Replay report and add new evidence to a copy"]
    U --> N["Extract additions and merge verified events"]
    U --> I
    N --> A
    R --> G["Grade saved predictions offline"]
    K["Separate answer key"] --> G
```

Start with the [demo](DEMO.md) to trace one finding. The [investigator](investigate.py) saves the timeline and model choices needed for replay in the JSON report. The Markdown report is the reading copy.

## What reaches the model

Python reads UTF-8 text files in the case's `evidence/` folder. It checks each document ID against its filename and keeps the original text for citation checks. A public `question.json` supplies the question and optional descriptions of details to extract. Only grading code loads `solution.json` after the investigation. The model never receives the answer key or grading criteria.

## From documents to a timeline

Ollama receives one document at a time and returns a JSON array with one object per event. Each event has `who`, `what`, `where`, `when` and `exact_quote`, plus the evidence type and time precision. All sources use one schema. A reminder for credential records asks the model to identify the badge. A denial stays a claim. A badge grant records use of a credential. Identifying the person at the door requires other evidence.

The schema limits quotes to complete lines from that document. Python checks fields and times, verifies each quote in the original and attaches its source ID, filename and line range. Missing or ambiguous quotes go back for review. A matching quote confirms the wording. A reviewer still needs to check whether it supports the interpretation.

Python sorts dated events by time with their UTC offsets, keeps estimates marked and lists undated events separately. It omits interview and review timestamps from the model input to avoid confusing them with incident times.

Every dated event needs a matching clock reading in the quoted line. A timestamp at the start of a row takes precedence over later times mentioned in the text. Python checks the local clock, including seconds, and any date and offset in the ISO timestamp. For rows beginning with a clock alone, it also checks a single recognized `Date`, `Footage date` or `Footage reviewed` header and treats IST as UTC+05:30. Without that context a clock alone cannot establish the date or offset.

Fresh extraction keeps an event with an unsupported time as undated and logs the change in `time_reviews`. Replay rejects a saved timestamp that fails the same check. It also rechecks complete source lines. An investigation requires at least one dated or undated event per document, with the standing rules exception below. Individual omissions within a document still need separate review.

A valid empty extraction can identify a document as containing only standing rules. [Python](extraction.py) checks for a single document type ending in policy, rules, instructions, procedure, guidelines or a recognized variant. It requires eligible text, rule wording in every sentence and no sentence beginning with a clock. This heuristic can miss a rule or misread an account. The timeline records qualifying IDs in `policy_documents`. [Validation](timeline.py) rechecks each ID against the current source and rejects duplicates, unknown IDs and overlap with events or issues. [Re-investigation](evidence_update.py) carries these IDs forward and applies the same check to new evidence.

## Finding and comparing evidence

BM25 ranks original lines across the case. Hyphenated IDs and clock readings stay intact. Searching only for `SF-LT-027` misses the camera and badge records. Search the room or door ID too. Each hit includes its document, filename, line number and exact text.

## How the model reasons and reports

### One investigation loop

1. Validate the timeline and build a searchable index of original evidence lines. A candidate must be named in an observation or in a claim that shares an exact second and a term beyond the name and clock with a machine record from another document. With no eligible candidate, the finding stays unknown. This can miss a valid account when the records lack precise timestamps.
2. Connect lines by exact instants recorded to the second and identifiers that occur on at most four lines. BM25 retrieves additional passages. These connections suggest possible relationships. Co-occurrence does not prove causation.
3. Ask Qwen for an actor paired with a source line ID and a verbatim action, or an explicit abstention. Python checks the JSON schema, the quote against the cited line, the name, competing candidates' question-term coverage and links to another document. The model can correct a quotation or reconsider a rejected candidate in at most three calls. An explicit abstention stops the loop.
4. Extract the requested details from the action and its linked records. Ask Qwen a separate authorization question using retrieved policies and event evidence. Check source IDs, require literal text for string values and treat booleans as inferences.
5. Look for a plausible alternative involving another person. Each choice contains a sighting and its supporting source IDs. Qwen can select the pair or abstain.
6. When interview evidence exists, classify witness sentences and compare them with retrieved records. The existing English conflict predicates are supplemental. An interview is optional and a contradiction alone cannot select the actor.
7. Withhold details supported by a disputed source line or a competing serial number from the same identifier family at the selected instant. Flag approval if a different serial is cited or another passage in the policy document covers more of the question. These conservative checks can withhold a valid answer. An unresolved permission decision is distinct from a documented denial.

### How a second check works

[Detail review](detail_review.py) allows one extra model call per eligible string field. If a proposed serial conflicts with an ID at the action time, the retry is limited to identifiers from a single relevant record. For an empty value, a single continuation line can supply a short literal phrase. Continuations must share at least two terms with the previous line and introduce no unrelated set of IDs. Several possible sources prevent a retry. The model can return null. A literal phrase can still describe the wrong thing.

The [authorization prompt](proposals.py) includes the selected actor, original action line, linked records and relevant continuation lines. It asks whether a single grant covers the action, item and recipient. The model can cite an exclusion, including a closed register that explicitly records no relevant exceptions.

The [verifier](evidence_trail.py) checks the selected decision line for relevant grant or denial language. Other lines from the same document provide context. An exclusive grant can support exclusion when an identifier links the item to the action and the records indicate a different requested recipient. [Scope checks](scope_checks.py) withhold either decision if the cited line is disputed or a serial conflicts with the action or question. Inconclusive evidence yields **Unknown**. These checks depend on English wording and term overlap. Reviewers should still verify the item, recipient and policy scope against the full evidence.

[Alternative leads](lead_evidence.py) use shared terms across documents, with priority for timed observations and accounts supported by machine records. Linking a receipt requires an observation synchronized with a device record, one shared identifier, and a later record in the same minute as the account. Multiple possible paths leave the identifier unresolved. A minute-level match cannot establish which event happened first within that minute. The resulting explanation remains an inference.

### Report and review

A **Fact** quotes a record or identifies its source. A witness's words establish what the account says. **Inference** marks attribution, authorization, summaries of actions, conflicts, confidence and other interpretations. **Unknown** marks unresolved questions, including intent. The JSON report keeps labels, source lines, model responses and rejection reasons for inspection. The Markdown version links statements to those sources.

Confidence is high for a direct observation with supporting sources, medium for indirect attribution and low for weak links. Repeated source names count once. Source names only approximate independence. The evaluator replays the model's saved choices and compares individual findings with `must_find`. It cannot verify the reasoning solely from matching IDs.

## Replay and follow-up questions

[Replay](evaluate_report.py) rebuilds the investigation from its saved events and recorded responses against the current evidence. Missing or extra responses and differences in the rebuilt report stop the operation. The comparison ignores the optional model tag. Replay checks consistency with the current verifier and does not repeat event extraction.

After replay, [follow_up.py](follow_up.py) offers the model a choice of cited findings, a source lookup or abstention. A finding returns **Inference** with its supporting passages. A lookup returns **Fact** with a single original line and excludes disputed witness lines. Requested identifiers must appear in the selected evidence. If no answer survives, the result is **Unknown** with no citations.

For a contradiction, Python compares the model's choice with the disputed sentences and conflict types, using recognized names and requested times to narrow the matches. Scoring the individual sentence keeps separate disputes on a single witness line distinct. A unique best match must agree with the model choice. A supported answer cites the account and the counter-evidence together. The check relies on English terms and can miss paraphrases.

## Re-investigation with new evidence

1. [Stage a copy](evidence_update.py) of the public question and existing evidence. Replay the saved investigation against that copy before making new model calls.
2. Check the added text files for duplicate names, IDs and repeated content. Extract only the additions. Merge their events with the verified timeline, keeping the original offsets and document order for ties.
3. [Run the investigation again](reinvestigate.py) against the expanded case and replay the new report. [Compare](investigation_changes.py) the conclusions, citations and conflicts. A new source can change the supporting evidence even if the answer stays the same.
4. Publish the revised case, timeline, reports and comparison in a fresh directory after validation succeeds. Use the revised case and its own JSON report together for subsequent questions or revisions. The original inputs remain available.

## Testing a new case

Use the [frozen revision and Case 4 procedure](FREEZE.md) before reading the held-out case. Extract one timeline from public evidence and run five fresh investigations with the public question and fixed model settings. Save the first prediction and the entire batch before opening any answer key. Count unresolved answers and failures, and report both actor and full-check results. Repeating this experiment measures consistency conditional on extraction. Evidence coverage, interpretation and held-out performance need separate review.
