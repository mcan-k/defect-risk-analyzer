"""
The three hand-run tools under tests/tools/ that nothing exercised.

`make_baseline.py`, `module_map_report.py` and `chroma_contract_probe.py` stood
at 0% (KNOWN-DEBT, "`tests/tools/` araçlarının bıraktıkları"): a rename in the
package broke them silently, until the day someone needed one. Each is run here
once, for real where it can be. The probe's client is the exception — importing
chromadb and opening a store is exactly what the suite does not do, so it gets a
stub that keeps the contracts, and one that breaks them.

`chroma_cleanup.py` has its own tests; the one here holds what it may import.
"""

import ast
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS = REPO_ROOT / "tests" / "tools"
SNAPSHOTS = REPO_ROOT / "tests" / "data"


def _load(name: str):
    """Load a tool by path: tests/tools/ is not a package."""
    spec = importlib.util.spec_from_file_location(f"tool_{name}", TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# =============================================================================
# make_baseline.py
# =============================================================================


@pytest.mark.parametrize("day", ["2026-04-01", "2026-08-11"])
def test_make_baseline_writes_what_the_committed_snapshots_hold(
    tmp_path, monkeypatch, day
):
    """The tool and the snapshots it once produced still agree, module by
    module. The metadata differs by design: the committed pair is mode A."""
    tool = _load("make_baseline")
    monkeypatch.setattr(sys, "argv", ["make_baseline.py", f"{day}T12:00:00", str(tmp_path)])

    assert tool.main() == 0

    [written] = tmp_path.glob("scores-*.json")
    made = json.loads(written.read_text(encoding="utf-8"))
    [committed] = SNAPSHOTS.glob(f"scores-*-now{day}.json")
    kept = json.loads(committed.read_text(encoding="utf-8"))

    assert made["modules"] == kept["modules"]
    assert set(made) == set(kept)
    assert made["_baseline_now"] == f"{day}T12:00:00"


# =============================================================================
# module_map_report.py
# =============================================================================


def test_module_map_report_counts_what_the_map_covers(tmp_path, monkeypatch, capsys):
    tool = _load("module_map_report")
    module_map = tmp_path / "map.json"
    module_map.write_text(
        json.dumps({"modules": {"src/pay/*": "Payment"}, "exclude": ["*.png", "*.gif"]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        tool, "tracked_files",
        lambda: ["src/pay/card.py", "src/pay/refund.py", "src/other.py", "logo.png"],
    )
    monkeypatch.setattr(sys, "argv", ["module_map_report.py", str(module_map)])

    assert tool.main() == 0

    lines = [" ".join(line.split()) for line in capsys.readouterr().out.splitlines()]
    assert "tracked files 4" in lines
    assert "excluded 1" in lines
    assert "0 hits (1 patterns) *.gif" in lines
    assert "MAPPED 2 of 3 analyzable (2 of 3 tracked .py)" in lines
    assert "Payment 2 card.py, refund.py" in lines
    assert lines[lines.index("UNMAPPED BUT ANALYZABLE 1") + 1] == "src/other.py"


def test_module_map_report_says_why_a_map_cannot_be_read(tmp_path, monkeypatch, capsys):
    tool = _load("module_map_report")
    monkeypatch.setattr(sys, "argv", ["module_map_report.py", str(tmp_path / "none.json")])

    assert tool.main() == 1
    assert "none.json" in capsys.readouterr().out


# =============================================================================
# chroma_contract_probe.py
# =============================================================================


class DuplicateIDError(Exception):
    """Named like chromadb's: the probe checks the type by name."""


class _KeepsTheContracts:
    """The part of a collection the probe touches, behaving as recorded."""

    def __init__(self, ef):
        self._ef = ef
        self._rows: dict[str, tuple[str, dict]] = {}

    def upsert(self, ids, documents, metadatas=None, embeddings=None):
        if not ids:
            raise ValueError("Expected IDs to be a non-empty list")
        if len(set(ids)) != len(ids):
            raise DuplicateIDError("Expected IDs to be unique")
        if embeddings is None:
            self._ef(documents)
        for i, key in enumerate(ids):
            old = self._rows.get(key, ("", {}))[1]
            self._rows[key] = (documents[i], metadatas[i] if metadatas else old)

    def get(self, ids=None, include=("documents", "metadatas")):
        if "ids" in include:
            raise ValueError("Expected include item to be one of documents, metadatas")
        keys = [k for k in self._rows if ids is None or k in ids]
        return {
            "ids": keys,
            "documents": [self._rows[k][0] for k in keys],
            "metadatas": [self._rows[k][1] for k in keys],
        }

    def count(self):
        return len(self._rows)

    def delete(self, ids):
        if not ids:
            raise ValueError("Expected IDs to be a non-empty list")
        for key in ids:
            self._rows.pop(key, None)


class _EmptiesOnAnEmptyDelete(_KeepsTheContracts):
    """The change contract 2 exists to catch: delete(ids=[]) as "all of them"."""

    def delete(self, ids):
        if not ids:
            self._rows.clear()
        else:
            super().delete(ids)


@pytest.fixture
def probe(monkeypatch):
    """The probe, importing a chromadb that has a version and nothing else."""
    stub = types.ModuleType("chromadb")
    stub.__version__ = "0.0.0-stub"
    monkeypatch.setitem(sys.modules, "chromadb", stub)
    return _load("chroma_contract_probe")


def _run_probe(probe, monkeypatch, collection_type) -> int:
    monkeypatch.setattr(probe, "_new_collection", lambda store, ef: collection_type(ef))
    return probe.main()


def test_the_probe_passes_a_client_that_keeps_the_contracts(probe, monkeypatch, capsys):
    assert _run_probe(probe, monkeypatch, _KeepsTheContracts) == 0

    out = capsys.readouterr().out
    assert out.count("[HOLDS ]") == 6
    assert "BROKEN" not in out
    block = out.split("vector_store.py ---\n")[1].split("--- end ---")[0].splitlines()
    assert block and all(line.startswith("#") for line in block)
    assert max(map(len, block)) <= probe.LINE_LIMIT


def test_the_probe_names_a_broken_contract_and_fails(probe, monkeypatch, capsys):
    assert _run_probe(probe, monkeypatch, _EmptiesOnAnEmptyDelete) == 1

    out = capsys.readouterr().out
    assert "[BROKEN] 2." in out
    assert "contract(s) no longer hold: 2" in out


# =============================================================================
# chroma_cleanup.py
# =============================================================================


def test_chroma_cleanup_takes_only_the_two_collection_names_from_the_package():
    """It never calls config.init(), so it must have no setting to read.

    Asking which collection is current would read USE_MOCK_DATA before init()
    and get the default: the live one, whatever the user runs. The two names are
    constants, and with nothing else imported there is no way to ask.
    """
    tree = ast.parse((TOOLS / "chroma_cleanup.py").read_text(encoding="utf-8"))
    taken = {
        (node.module, alias.name)
        for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
        for alias in node.names if (node.module or "").startswith("defect_risk_analyzer")
    }
    plain = {
        alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
        for alias in node.names
    }

    assert taken == {
        ("defect_risk_analyzer.adapters.vector_store", "COLLECTION_LIVE"),
        ("defect_risk_analyzer.adapters.vector_store", "COLLECTION_MOCK"),
    }
    assert not {name for name in plain if name.split(".")[0] == "defect_risk_analyzer"}
    assert not {"importlib", "__import__"} & (plain | {
        node.id for node in ast.walk(tree) if isinstance(node, ast.Name)
    })
