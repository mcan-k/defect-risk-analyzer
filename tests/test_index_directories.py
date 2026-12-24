"""
The dashboard and the API server never open the same ChromaDB directory.

Measured in 6E-3e: two processes writing one directory leave it damaged for
good. Each writes the search index to disk from its own memory, so the other's
bugs stay listed but are never found again, not even after a restart or a sync
(docs/KNOWN-DEBT.md, "Two processes share one ChromaDB directory"). The user's
decision (c), 2026-12-24, was a directory per program rather than a lock.

No ChromaDB here: a VectorStore opens its client on first use, so building the
two services only fixes their paths.
"""

import re
from pathlib import Path

import pytest

from defect_risk_analyzer import api, config
from defect_risk_analyzer.ui import service as ui_service

REPO_ROOT = Path(__file__).resolve().parents[1]


def _dashboard_index_dir(monkeypatch) -> Path:
    # __wrapped__: the function under @st.cache_resource, so no service is left
    # in the process-wide cache for another test to find.
    monkeypatch.setattr(ui_service, "load_bugs_from_file", lambda: [])
    return Path(ui_service.get_service.__wrapped__()._vector_store._db_path)


def test_the_api_and_the_dashboard_use_different_directories(monkeypatch):
    dashboard = _dashboard_index_dir(monkeypatch)
    server = Path(api.analyzer._vector_store._db_path)

    assert dashboard == config.CHROMA_DB_DIR
    assert server == config.API_CHROMA_DB_DIR
    assert dashboard.name == "chroma_db", "an existing dashboard index must stay in use"

    # Not nested either: the cleanup tool deletes directories it does not know
    # from inside a store.
    assert dashboard != server
    assert dashboard not in server.parents
    assert server not in dashboard.parents


@pytest.mark.parametrize("ignore_file", [".gitignore", ".dockerignore"])
def test_both_index_directories_are_ignored(ignore_file):
    lines = (REPO_ROOT / ignore_file).read_text(encoding="utf-8").splitlines()

    for directory in (config.CHROMA_DB_DIR, config.API_CHROMA_DB_DIR):
        relative = directory.relative_to(config.BASE_DIR).as_posix()
        assert f"{relative}/" in lines, f"{ignore_file} does not list {relative}/"


def test_the_sandbox_guards_cover_both_directories():
    """conftest keeps tests out of the repo's data by naming each path."""
    source = (REPO_ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")

    for constant, name in (("CHROMA_DB_DIR", "chroma_db"), ("API_CHROMA_DB_DIR", "chroma_db_api")):
        assert re.search(rf'^\s+"{constant}",$', source, re.M), f"{constant} is not sandboxed"
        assert f'REPO_ROOT / "data" / "{name}",' in source, f"data/{name} is not guarded"
