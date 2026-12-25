"""Write, or check, the distances the public demo uses instead of ChromaDB.

    python tests/tools/demo_neighbours.py            # compare with the file
    python tests/tools/demo_neighbours.py --write    # write the file

Runs a real ChromaDB in a temporary folder, so it needs the embedding model (the
first run downloads it) and is not part of the test suite. Run it after a change
to sample_bugs_en.json, to ChromaDB or to pattern_detector's queries;
tests/test_demo_mode.py goes red when the bugs no longer match the file.

The check compares what the user sees too: the patterns, and the duplicates of
every bug, from both stores.
"""

import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from defect_risk_analyzer import pattern_detector  # noqa: E402
from defect_risk_analyzer.adapters.demo_index import NEIGHBOURS_FILE, DemoIndex  # noqa: E402
from defect_risk_analyzer.adapters.vector_store import VectorStore, build_document  # noqa: E402
from defect_risk_analyzer.component_classifier import classify_bugs  # noqa: E402

COMMENT = "Written by tests/tools/demo_neighbours.py. Do not edit by hand."


def demo_bugs() -> list[dict]:
    """The demo's bugs, classified the way a load does it."""
    bugs = json.loads(NEIGHBOURS_FILE.with_name("sample_bugs_en.json").read_text(encoding="utf-8"))
    classify_bugs(bugs)
    return bugs


def fingerprint(bugs: list[dict]) -> str:
    """A hash of everything the distances depend on in the bug file."""
    texts = [[bug["key"], bug["component"], build_document(bug)] for bug in bugs]
    return hashlib.sha256(json.dumps(texts, ensure_ascii=False).encode("utf-8")).hexdigest()


def measure(store, bugs: list[dict]) -> dict:
    """The file's content, from a real store."""
    neighbours = {}
    for bug in bugs:
        found = store.collection.query(
            query_texts=[f"{bug.get('summary', '')} {bug.get('description', '')}"],
            n_results=min(len(bugs), 10),
            where={"component": bug["component"]},
            include=["metadatas", "distances"],
        )
        neighbours[bug["key"]] = [
            [metadata["key"], round(distance, 6)]
            for metadata, distance in zip(
                found["metadatas"][0], found["distances"][0], strict=True
            )
        ]
    return {"_comment": COMMENT, "bugs_sha256": fingerprint(bugs), "neighbours": neighbours}


def as_text(measured: dict) -> str:
    """The file, one bug to a line."""
    lines = [f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in measured["neighbours"].items()]
    head = "".join(f' "{k}": {json.dumps(measured[k])},\n' for k in ("_comment", "bugs_sha256"))
    return "{\n" + head + ' "neighbours": {\n' + ",\n".join(lines) + "\n }\n}\n"


def shown(store, bugs: list[dict]) -> tuple:
    """What the Bugs page gets: patterns at the service's threshold, duplicates."""
    return (
        pattern_detector.detect_patterns(bugs, store.collection, 0.35),
        {bug["key"]: pattern_detector.find_duplicates(bug, store.collection) for bug in bugs},
    )


def main() -> int:
    """Exit code 0 when the file and the real store agree, or after a write."""
    bugs = demo_bugs()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = VectorStore(db_path=folder)
        store.upsert_bugs(bugs)
        measured = measure(store, bugs)
        if "--write" in sys.argv[1:]:
            NEIGHBOURS_FILE.write_text(as_text(measured), encoding="utf-8", newline="\n")
            print(f"Wrote {NEIGHBOURS_FILE.name}: {len(bugs)} bugs.")
        same_file = json.loads(NEIGHBOURS_FILE.read_text(encoding="utf-8")) == measured
        demo = DemoIndex()
        demo.upsert_bugs(bugs)
        real, stored = shown(store, bugs), shown(demo, bugs)
    print(f"file == real store: {same_file}")
    print(f"patterns equal: {real[0] == stored[0]} ({len(real[0])})")
    print(f"duplicates equal: {real[1] == stored[1]} ({sum(map(len, real[1].values()))})")
    return 0 if same_file and real == stored else 1


if __name__ == "__main__":
    raise SystemExit(main())
