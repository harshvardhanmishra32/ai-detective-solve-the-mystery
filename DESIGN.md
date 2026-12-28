# AI Detective: Proposed Design

## What reaches the model

Python reads UTF-8 text files in the case's `evidence/` folder. It checks each document ID against its filename and keeps the original text for citation checks. The question comes separately. Only the evaluator loads `solution.json`, after the investigation. The model never receives the answer key or grading criteria.

## From documents to a timeline

Ollama receives one document at a time and returns a JSON array with one object per event. Each event has `who`, `what`, `where`, `when` and `exact_quote`, plus the evidence type and time precision. All sources use one schema. A reminder for credential records asks the model to identify the badge. A denial stays a claim. A badge grant records use of a credential. Identifying the person at the door requires other evidence.

The schema limits quotes to complete lines from that document. Python checks fields and times, verifies each quote in the original and attaches its source ID, filename and line range. Missing or ambiguous quotes go back for review. A matching quote confirms the wording. I would still check whether it supports the interpretation.

Python sorts dated events by time with their UTC offsets, keeps estimates marked and lists undated events separately. It omits interview and review timestamps from the model input to avoid confusing them with incident times. Claims need a clock reading in the quoted line to appear in the dated timeline.

## Finding and comparing evidence

BM25 ranks original lines across the case. Hyphenated IDs and clock readings stay intact. Searching only for `SF-LT-027` misses the camera and badge records. Search the room or door ID too. Each hit includes its document, filename, line number and exact text.

## How the model reasons and reports

The detector rechecks the saved timeline and asks Ollama to classify individual witness sentences. Python tests the proposed comparison against the records, retrieving clock checks and procedures where needed. It returns possible conflicts with both citations. A reviewer must check that the passages concern the same event. Additional phrasings and conflict types can be missed.

For each suspect the report would list supporting evidence, counterevidence and alternative explanations. Two statements from one witness count as one source.

I would assign high confidence when independent sources agree and alternatives are weak, medium when a key link is inferred and low when evidence is sparse or disputed. The report would explain each rating, separate observations from inferences and leave unsupported questions open. The evaluator would check individual findings against the case's `must_find` list. For later cases, I would test whether a reader needs multiple documents to reach the conclusion.
