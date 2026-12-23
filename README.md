# AI Detective — Solve the Mystery

AI Detective explores how an AI system could reconstruct an incident from workplace records. A reviewer should be able to trace every conclusion to an exact quotation in the original document and see where the evidence leaves room for doubt.

## Case 1: The Last Entry at Cedar Room

On 15 December 2026, staff at Sairon Fieldworks, a fictional survey company in Lucknow, met to review field records. When the office administrator arrived to collect the company laptop that evening, the charger and meeting papers were still on the table. The laptop was missing.

**Who removed SF-LT-027 from Cedar Meeting Room, and was the removal authorized?**

## Recommended review order

1. Start with the [incident report](cases/case_01/evidence/E01_incident_report.txt) to establish what went missing and when it was discovered.
2. Use the [eight evidence documents](cases/case_01/evidence/) to build a timeline. Compare the three interviews with CCTV notes and access records. Check the team chat and email thread for equipment handovers and permissions.
3. Read [DESIGN.md](DESIGN.md) for the proposed approach to tracking sources, extracting events, finding relevant passages and checking quotations.
4. Open [solution.json](cases/case_01/solution.json) last. It contains the reference answer, key clues, timeline and supporting quotations. Keeping it separate from the evidence lets reviewers reach their own conclusions before comparing findings.

## Project status

Step 3 is in progress. [extraction.py](extraction.py) loads evidence, defines the event format for a language model and checks returned fields, timestamps and verbatim quotes. Python attaches the source filename and line numbers. The tests use simulated model responses. Live model integration and timeline generation are pending.

Run the offline checks from the project root with Python 3.10 or later.

```sh
python3 -B -m unittest discover -s tests -v
```

The reference checks verify the `must_find` entries and citations in the answer key. They do not measure a model's accuracy.
