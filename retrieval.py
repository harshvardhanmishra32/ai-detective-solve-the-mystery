"""Search evidence passages locally with BM25. No model or answer key required."""

import argparse
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from extraction import METADATA, load_evidence


# Keep a clock reading and a hyphenated identifier intact. Split ISO timestamps
# at the date/time boundary so a clock query can find a machine log.
TOKEN = re.compile(r"\d{2}:\d{2}(?::\d{2})?|\w+(?:-\w+)*")


def tokens(text):
    text = re.sub(r"(?<=\d)T(?=\d\d:)", " ", text)
    return TOKEN.findall(text.casefold())


@dataclass(frozen=True)
class Passage:
    document_id: str
    source_filename: str
    line: int
    text: str

    @property
    def ref(self):
        return f"{self.document_id}:{self.line}"

    def citation(self):
        return {
            "document_id": self.document_id, "source_filename": self.source_filename,
            "line_start": self.line, "line_end": self.line, "exact_quote": self.text,
        }


class EvidenceIndex:
    """One passage per source line, in stable document and line order."""

    def __init__(self, case: Path):
        self.passages = {}
        self.frequencies = {}
        self.df = Counter()
        for doc in load_evidence(case):
            for n, line in enumerate(doc.text.splitlines(), 1):
                if not line.strip() or METADATA.match(line):
                    continue
                p = Passage(doc.document_id, doc.filename, n, line)
                counts = Counter(tokens(line))
                if counts:
                    self.passages[p.ref] = p
                    self.frequencies[p.ref] = counts
                    self.df.update(counts.keys())
        if not self.passages:
            raise ValueError("No searchable evidence")
        self.avg_length = sum(c.total() for c in self.frequencies.values()) / len(self.passages)

    def search(self, query, limit=10):
        if limit < 1:
            raise ValueError("Limit must be positive")
        terms = dict.fromkeys(tokens(query))
        if not terms:
            raise ValueError("Enter a word, identifier or time")
        n = len(self.passages)
        idf = {t: math.log1p((n - self.df[t] + 0.5) / (self.df[t] + 0.5)) for t in terms}
        hits = []
        k1, b = 1.2, 0.75
        for ref, counts in self.frequencies.items():
            norm = k1 * (1 - b + b * counts.total() / self.avg_length)
            score = sum(weight * counts[t] * (k1 + 1) / (counts[t] + norm)
                        for t, weight in idf.items() if counts[t])
            if score:
                hits.append((self.passages[ref], score))
        return sorted(hits, key=lambda hit: -hit[1])[:limit]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("query")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    try:
        hits = EvidenceIndex(args.case).search(args.query, args.limit)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Search failed: {exc}\n")
    print(json.dumps([p.citation() | {"score": round(score, 6)} for p, score in hits],
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
