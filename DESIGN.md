# AI Detective: Proposed Design

## What reaches the model

Python reads UTF-8 text files in the case's `evidence/` folder. It checks each document ID against its filename and keeps the original text for citation checks. The question comes separately. Only the evaluator loads `solution.json`, after the investigation. The model never receives the answer key or grading criteria.

## From documents to a timeline

Ollama receives one document at a time and returns a JSON array with one object per event. Each event has `who`, `what`, `where`, `when` and `exact_quote`, plus the evidence type and time precision. All sources use one schema. A reminder for credential records asks the model to identify the badge. A denial stays a claim. A badge grant records use of a credential. Identifying the person at the door requires other evidence.

The schema limits quotes to complete lines from that document. Python checks fields and times, verifies each quote in the original and attaches its source ID, filename and line range. Missing or ambiguous quotes go back for review. A matching quote confirms the wording. I would still check whether it supports the interpretation.

Python sorts dated events by time with their UTC offsets, keeps estimates marked and lists undated events separately. It omits interview and review timestamps from the model input to avoid confusing them with incident times. Claims need a clock reading in the quoted line to appear in the dated timeline.

## Finding and comparing evidence

I would use BM25 to rank passages and search for exact identifiers. Searching only for `SF-LT-027` misses both the camera notes and the badge log. Searching for the room and door ID helps recover those records. I would check all eight documents for conflicting accounts.

## How the model reasons and reports

The model would group claims about the same person, action and place, compare times and flag incompatible statements with both citations. For each suspect it would list supporting evidence, counterevidence and alternative explanations. Two statements from one witness count as one source.

I would assign high confidence when independent sources agree and alternatives are weak, medium when a key link is inferred and low when evidence is sparse or disputed. The report would explain each rating, separate observations from inferences and leave unsupported questions open. The evaluator would check individual findings against the case's `must_find` list. For later cases, I would test whether a reader needs multiple documents to reach the conclusion.
