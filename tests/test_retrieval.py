import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from retrieval import EvidenceIndex


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name)
        folder = self.case / "evidence"
        folder.mkdir()
        (self.case / "solution.json").write_text("SPOILER", encoding="utf-8")
        (folder / "X1_log.txt").write_text(
            "Document ID: X1\nSource: MetadataOnly\n\n"
            "2026-12-15T18:12:16+05:30,AB-02,Gate\n"
            "2026-12-15T18:12:18+05:30,AB-020,Gate\n", encoding="utf-8")
        (folder / "X2_note.txt").write_text(
            "Document ID: X2\nGate closed.\nGate closed.\nAB-02 arrived.\n", encoding="utf-8")
        self.index = EvidenceIndex(self.case)

    def test_identifier_and_clock_tokens(self):
        hits = self.index.search("ab-02")
        self.assertEqual({p.ref for p, _ in hits}, {"X1:4", "X2:4"})
        p, score = self.index.search("18:12:16")[0]
        self.assertGreater(score, 0)
        self.assertEqual(p.citation(), {
            "document_id": "X1", "source_filename": "X1_log.txt",
            "line_start": 4, "line_end": 4,
            "exact_quote": "2026-12-15T18:12:16+05:30,AB-02,Gate",
        })

    def test_ties_keep_distinct_source_positions(self):
        hits = self.index.search("closed")
        self.assertEqual([p.ref for p, _ in hits], ["X2:2", "X2:3"])
        self.assertEqual(self.index.search("closed", 1), hits[:1])

    def test_rare_terms_rank_and_no_answer_or_header_leaks(self):
        hits = self.index.search("gate arrived")
        self.assertEqual(hits[0][0].ref, "X2:4")
        self.assertEqual(self.index.search("SPOILER MetadataOnly"), [])
        for query, limit in [(" ", 1), ("gate", 0)]:
            with self.assertRaises(ValueError):
                self.index.search(query, limit)
