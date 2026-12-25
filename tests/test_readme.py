"""README.md and README.tr.md say the same thing, and their links lead somewhere.

The translation itself is not checked, only what a machine can compare: the
headings, the commands, the pictures and the measured numbers. Links to other
sites are not opened; no test may use the network.
"""

import re
import tomllib
from pathlib import Path

import pytest

from defect_risk_analyzer.ui.shell import INSTALL_URL

ROOT = Path(__file__).resolve().parents[1]
READMES = ("README.md", "README.tr.md")


def _text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _code_blocks(name: str) -> list[str]:
    return re.findall(r"^```.*?^```$", _text(name), re.M | re.S)


def _prose(name: str) -> str:
    """The file without its code blocks: a `# comment` in one is no heading."""
    return re.sub(r"^```.*?^```$", "", _text(name), flags=re.M | re.S)


def _headings(name: str) -> list[tuple[str, str]]:
    return re.findall(r"^(#+) (.+)$", _prose(name), re.M)


def _anchors(name: str) -> set[str]:
    """The anchors GitHub gives the headings: lower case, no punctuation."""
    return {
        re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-")
        for _, title in _headings(name)
    }


def _links(name: str) -> list[str]:
    return re.findall(r"\]\(([^)\s]+)\)", _prose(name))


def test_the_headings_match():
    levels = [[mark for mark, _ in _headings(name)] for name in READMES]
    assert levels[0] == levels[1]
    assert len(levels[0]) > 10


def test_the_commands_are_the_same():
    english, turkish = (_code_blocks(name) for name in READMES)
    assert english == turkish
    assert len(english) > 5


def test_the_tables_and_the_measured_numbers_match():
    for pattern in (r"^\|", r"\[\d+–\d+\]", r"\d{4}-\d{2}-\d{2}"):
        found = [re.findall(pattern, _prose(name), re.M) for name in READMES]
        assert found[0] == found[1]
        assert found[0], pattern


def test_each_readme_shows_the_pictures_of_its_own_language():
    pictures = [
        [link for link in _links(name) if link.startswith("docs/images/")] for name in READMES
    ]
    names = ["overview.png", "bugs.png", "analysis.png"]
    assert pictures[0] == [f"docs/images/en/{name}" for name in names]
    assert pictures[1] == [f"docs/images/tr/{name}" for name in names]


@pytest.mark.parametrize("name", [*READMES, "CONTRIBUTING.md", "SECURITY.md"])
def test_every_link_inside_the_repository_leads_somewhere(name):
    broken = []
    for link in _links(name):
        if re.match(r"https?:", link):
            continue
        path, _, anchor = link.partition("#")
        if not (ROOT / path).exists() or (anchor and anchor not in _anchors(path or name)):
            broken.append(link)
    assert broken == []


def test_the_demo_sends_visitors_to_a_heading_that_exists():
    url, _, anchor = INSTALL_URL.partition("#")
    project = tomllib.loads(_text("pyproject.toml"))["project"]
    assert url == project["urls"]["Repository"]
    assert anchor in _anchors("README.md")


@pytest.mark.parametrize("name", READMES)
def test_the_badges_state_what_the_project_declares(name):
    project = tomllib.loads(_text("pyproject.toml"))["project"]
    badges = re.findall(r"^\[!\[[^]]*\]\((\S+)\)\]\(\S+\)$", _text(name), re.M)
    assert len(badges) == 3
    assert (ROOT / ".github/workflows/tests.yml").is_file()
    assert "/actions/workflows/tests.yml/badge.svg" in badges[0]
    assert project["requires-python"] == ">=3.11,<3.12" and "python-3.11-" in badges[1]
    assert project["license"] == "MIT" and "license-MIT-" in badges[2]
