"""The public demo's stand-in for the vector store.

Pattern detection asks the ChromaDB collection two things: how many bugs it
holds, and which bugs of the same module are nearest to one bug. The demo's bugs
never change, so the second answer is a file: the distances the real store gave
for the English sample bugs (tests/tools/demo_neighbours.py writes it and checks
it against a real store).

Why not ChromaDB itself: Streamlit Community Cloud runs on Debian 11, whose
SQLite is older than ChromaDB accepts, and it would load an embedding model for
twenty fixed bugs. See docs/KNOWN-DEBT.md, "Faz 7b-2".

There is no free-text search here. Only the LLM analysis uses it, and the demo
has none.
"""

import json
from pathlib import Path
from typing import Any

from defect_risk_analyzer import config
from defect_risk_analyzer.adapters.vector_store import build_metadata

NEIGHBOURS_FILE: Path = config.SAMPLE_BUGS_EN_FILE.with_name("demo_neighbours_en.json")


class DemoIndex:
    """What `AnalysisService` needs of a vector store, and of its collection."""

    def __init__(self) -> None:
        self._bugs: dict[str, dict[str, Any]] = {}
        self._keys_by_text: dict[str, str] = {}
        with open(NEIGHBOURS_FILE, encoding="utf-8") as f:
            self._neighbours: dict[str, list[list[Any]]] = json.load(f)["neighbours"]

    def upsert_bugs(self, bugs: list[dict[str, Any]]) -> int:
        """Take the demo's bugs. Returns how many there are."""
        self._bugs = {bug["key"]: bug for bug in bugs}
        self._keys_by_text = {
            f"{bug.get('summary', '')} {bug.get('description', '')}": bug["key"] for bug in bugs
        }
        return len(self._bugs)

    def query_similar(self, query: str, n_results: int = 5) -> list[dict[str, Any]]:
        """Nothing: see the module docstring."""
        return []

    @property
    def collection(self) -> "DemoIndex":
        """This object answers for the collection too."""
        return self

    def count(self) -> int:
        """How many bugs the demo holds."""
        return len(self._bugs)

    def query(
        self,
        query_texts: list[str],
        n_results: int,
        where: dict[str, str],
        include: list[str],
    ) -> dict[str, Any]:
        """`collection.query` for the text of one demo bug, nearest first.

        `where` and `include` are what pattern_detector always asks for: the
        bug's own module, which is all the file holds, and both lists.
        """
        nearest = self._neighbours[self._keys_by_text[query_texts[0]]][:n_results]
        return {
            "metadatas": [[build_metadata(self._bugs[key]) for key, _ in nearest]],
            "distances": [[distance for _, distance in nearest]],
        }
