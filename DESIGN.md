# AI Detective: Proposed Design

## Evidence storage and source tracking

For Case 1 of *AI Detective — Solve the Mystery*, I plan to keep the eight original UTF-8 text files in `cases/case_01/evidence/`. A Python loader would read only those files and check that each document ID matches its filename. Each passage would retain the document ID, source, document type, date and original line range so a reviewer could locate the quoted text.

The investigation would receive the question separately. Only the evaluator would read `solution.json`, after the investigation report is complete. This keeps the answer out of the search index and the model's input.

## Extracting people, places, events and times

Interview headers, chat messages and email headers provide an initial list of names. I would match short forms only when the context is clear, as with “Cedar” and “Cedar Meeting Room”. If these rules miss people or places, I would test spaCy's named entity recognition.

Python's CSV reader would parse access records after the metadata lines. Regular expressions would identify badge IDs, asset IDs and timestamps in text. Each event would link an action to its participants, location, time and source, distinguishing witness statements from recorded observations. I would compare times in IST (UTC+05:30) and preserve estimates as approximate. For CCTV, the footage date determines when movements occurred. The review date belongs to the notes.

## Finding relevant evidence

I would keep interview questions with their answers and split chats, emails and logs into messages or records. BM25 would rank passages by keyword relevance. I would also search for exact identifiers such as `SF-LT-027`.

That asset ID appears in neither the CCTV notes nor the access log. To check who entered Cedar Meeting Room, I would search for “Cedar” and `CEDAR-01`, then compare badge times with camera observations. A badge record alone cannot identify the person at the door. Since keyword searches can miss paraphrases, I would check all eight files for conflicting evidence.

## Verifying claims and preventing invented evidence

Each factual claim from the language model would need a source quotation. For an inference spanning several documents, the model would have to cite each supporting passage. Python would check the document ID, filename and line range, then reject any quotation that does not appear verbatim in that passage.

A genuine interview quote can still describe an inaccurate departure time. I would compare it with recorded movements, flag contradictions and withhold unsupported claims. If the evidence cannot distinguish between explanations, the report would say so. The evaluator would compare the findings, timeline and citations with the ground truth.
