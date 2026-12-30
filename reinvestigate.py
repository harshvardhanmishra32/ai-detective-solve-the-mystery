"""Add new .txt evidence to an isolated copy and compare a fresh investigation."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_report import replay
from evidence_update import extend_timeline, snapshot
from investigate import investigate, markdown
from investigation_changes import compare, summary
from llm_client import Ollama


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def reinvestigate(case, saved, additions, output, generate):
    """Publish a new revision only after validating both reports and all new evidence."""
    case = case.resolve()
    if output.exists() or output.is_symlink():
        raise ValueError("Use a new output directory for each revision")
    output = output.resolve()
    if output.is_relative_to(case):
        raise ValueError("Keep revision outputs outside the original case")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / "revision"
        cases = staged / "cases"
        cases.mkdir(parents=True)
        updated, documents, added = snapshot(case, saved, additions, cases)
        timeline = extend_timeline(updated, saved["events"], documents, added, generate)
        report = investigate(updated, timeline, generate)
        model = getattr(generate, "model", None)
        if isinstance(model, str):
            report["model"] = model
        replay(updated, report)
        delta = compare(saved, report)
        delta["previous_model"] = saved.get("model")
        delta["new_model"] = report.get("model")
        delta["new_sources"] = {doc.document_id: doc.filename for doc in added}
        write_json(staged / "timeline.json", timeline)
        write_json(staged / "report.json", report)
        write_json(staged / "changes.json", delta)
        (staged / "report.md").write_text(markdown(report), encoding="utf-8")
        (staged / "changes.txt").write_text(summary(delta) + "\n", encoding="utf-8")
        if output.exists() or output.is_symlink():
            raise ValueError("Output appeared during investigation, refusing to replace it")
        staged.rename(output)
    return report, delta


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=("Example: python reinvestigate.py cases/case_01 runs/accuracy_01.json "
                "incoming/E09_note.txt --output runs/revision_01. "
                "Keep new files outside the case until this command runs. "
                "Use the revised case and report.json for follow-ups or later revisions. "
                "Exit status 2 means the report was saved with an unresolved actor or permission."),
    )
    parser.add_argument("case", type=Path, help="Existing case folder before adding evidence")
    parser.add_argument("report", type=Path, help="Original JSON report from investigate.py")
    parser.add_argument("evidence", nargs="+", type=Path, help="New .txt files with unique document IDs")
    parser.add_argument("--output", type=Path, required=True, help="New revision directory outside the case")
    parser.add_argument("--model", default=Ollama.model)
    args = parser.parse_args()
    try:
        saved = json.loads(args.report.read_text(encoding="utf-8"))
        report, delta = reinvestigate(args.case, saved, args.evidence, args.output, Ollama(args.model))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        parser.exit(1, f"Re-investigation failed: {exc}\n")
    print(summary(delta))
    print(f"Revised report · {args.output / 'report.md'}")
    print(f"Case for follow-up questions · {args.output / 'cases' / report['case_id']}")
    return 0 if report["finding"] and report["permission"]["authorized"] is not None else 2


if __name__ == "__main__":
    raise SystemExit(main())
