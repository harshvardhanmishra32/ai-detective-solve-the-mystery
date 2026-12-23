# AI Detective: Proposed Design

## What reaches the model

Python reads UTF-8 text files in the case's `evidence/` folder. It checks each document ID against its filename and keeps the original text for citation checks. The question comes separately. Only the evaluator loads `solution.json`, after the investigation. The model never receives the answer key or grading criteria.

## From documents to a timeline

I would give the language model one document at a time and request one JSON object per event. Each event has `who`, `what`, `where`, `when` and `exact_quote`, plus the evidence type and time precision. The same instructions apply to interviews, log exports and unfamiliar formats. A denial stays a claim. A badge grant records use of a credential. Identifying the person at the door requires other evidence.

Python checks the fields and timestamp, finds the quotation verbatim and attaches the source ID, filename and line range. Missing or ambiguous quotes go back for review. A matching quote confirms the wording. I would still check whether it supports the interpretation.

I would sort dated events by time with their UTC offsets, keep estimates marked and list undated events separately. The footage date determines when a movement happened. The review date tells us when someone wrote the notes.

## Finding and comparing evidence

I would use BM25 to rank passages and search for exact identifiers. Searching only for `SF-LT-027` misses both the camera notes and the badge log. Searching for the room and door ID helps recover those records. I would check all eight documents for conflicting accounts.

## How the model reasons and reports

The model would group claims about the same person, action and place, compare times and flag incompatible statements with both citations. For each suspect it would list supporting evidence, counterevidence and alternative explanations. Two statements from one witness count as one source.

I would assign high confidence when independent sources agree and alternatives are weak, medium when a key link is inferred and low when evidence is sparse or disputed. The report would explain each rating, separate observations from inferences and leave unsupported questions open. The evaluator would check individual findings against the case's `must_find` list. For later cases, I would test whether a reader needs multiple documents to reach the conclusion.
