"""
Where `data/` and `.env` live, in each kind of install (Faz 7a).

THE ORDER (user decision 2a, 2026-12-24): DRA_BASE_DIR, then the project folder,
then `.defect-risk-analyzer` in the user's home. The last one used to be the
working directory, so `dra` from pipx kept separate settings and data for every
folder it was started in.

A FRESH PROCESS PER TEST, over a copy of the package outside the repository.
config resolves its folder once, at import, from where its own file lies; inside
this suite that is always the conftest sandbox. The copy holds `__init__.py` and
`config.py` alone, which is what an install without a project folder looks like
to `_resolve_base_dir()`. The four credentials are set in the child's
environment, so config never asks the credential store — and could not, because
the adapter is not in the copy.

The home folder is a temporary one in every test. The mode bits are checked on
POSIX only: Windows has none, so that test is skipped there and runs in CI.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from defect_risk_analyzer import config

USER_DIR = ".defect-risk-analyzer"
LEFT_BEHIND = "which this program does not use"

SCRIPT = """
import json, os, sys
from pathlib import Path
from defect_risk_analyzer import config
base = Path(config.BASE_DIR)
after_import = base.exists()
for argument in sys.argv[1:]:
    config.init(**json.loads(argument))
print(json.dumps({
    "base": str(base), "data": str(config.DATA_DIR), "env": str(config.ENV_FILE),
    "after_import": after_import, "data_exists": config.DATA_DIR.is_dir(),
    "mode": base.stat().st_mode & 0o777 if base.exists() else None,
}))
"""


class Install:
    """A copied package, a home folder and a working directory, all temporary."""

    def __init__(self, root: Path):
        self.site = root / "site"
        self.home = root / "home"
        self.cwd = root / "work"
        package = self.site / "defect_risk_analyzer"
        for folder in (package, self.home, self.cwd):
            folder.mkdir(parents=True)
        for name in ("__init__.py", "config.py"):
            shutil.copyfile(Path(config.__file__).with_name(name), package / name)

    @property
    def user_dir(self) -> Path:
        return self.home.resolve() / USER_DIR

    def run(self, *inits: dict, **env: str) -> dict:
        kept = {k: v for k, v in os.environ.items() if k != "DRA_BASE_DIR"}
        result = subprocess.run(
            [sys.executable, "-c", SCRIPT, *map(json.dumps, inits)],
            cwd=self.cwd,
            env=kept
            | dict.fromkeys(config.STORED_SECRET_KEYS, "fake")
            | {"HOME": str(self.home), "USERPROFILE": str(self.home)}
            | {"PYTHONPATH": str(self.site)}
            | env,
            capture_output=True, text=True, encoding="utf-8",
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout) | {
            "warnings": [line for line in result.stderr.splitlines() if line.strip()]
        }


@pytest.fixture
def install(tmp_path) -> Install:
    return Install(tmp_path)


def test_without_a_project_folder_the_home_folder_is_used(install):
    seen = install.run({})

    assert Path(seen["base"]) == install.user_dir
    assert Path(seen["data"]) == install.user_dir / "data"
    assert Path(seen["env"]) == install.user_dir / ".env"
    assert seen["data_exists"]
    assert list(install.cwd.iterdir()) == [], "the working directory was written to"


def test_importing_config_creates_nothing(install):
    seen = install.run()

    assert seen["after_import"] is False
    assert list(install.home.iterdir()) == []
    assert list(install.cwd.iterdir()) == []


def test_the_project_folder_comes_before_the_home_folder(install):
    (install.site / "pyproject.toml").write_text("", encoding="utf-8")

    assert Path(install.run({})["base"]) == install.site.resolve()
    assert not install.user_dir.exists()


def test_dra_base_dir_comes_before_both(install, tmp_path):
    (install.site / "pyproject.toml").write_text("", encoding="utf-8")
    chosen = tmp_path / "chosen"

    assert Path(install.run({}, DRA_BASE_DIR=str(chosen))["base"]) == chosen.resolve()
    assert not install.user_dir.exists()
    assert not (install.site / "data").exists()


@pytest.mark.skipif(os.name != "posix", reason="Windows has no mode bits")
@pytest.mark.parametrize("existing_mode", [None, 0o755], ids=["new", "already-there"])
def test_the_home_folder_is_open_to_its_owner_only(install, existing_mode):
    if existing_mode is not None:
        install.user_dir.mkdir()
        install.user_dir.chmod(existing_mode)

    assert install.run({})["mode"] == 0o700


@pytest.mark.parametrize(
    ("left", "named"),
    [((".env",), ".env,"), (("data",), "data/,"), ((".env", "data"), ".env and data/,")],
    ids=["env", "data", "both"],
)
def test_files_left_in_the_working_directory_are_reported_once_and_kept(install, left, named):
    if ".env" in left:
        (install.cwd / ".env").write_text("STREAMLIT_PORT=9999\n", encoding="utf-8")
    if "data" in left:
        (install.cwd / "data").mkdir()
        (install.cwd / "data" / "bugs.json").write_text("[]", encoding="utf-8")
    before = {p: p.is_file() and p.read_bytes() for p in install.cwd.rglob("*")}

    warnings = install.run({}, {})["warnings"]

    assert len(warnings) == 1, warnings
    assert f"The current folder has {named} {LEFT_BEHIND}" in warnings[0]
    assert str(install.user_dir) in warnings[0]
    assert {p: p.is_file() and p.read_bytes() for p in install.cwd.rglob("*")} == before
    assert not (install.user_dir / ".env").exists()
    assert list((install.user_dir / "data").iterdir()) == []


def test_there_is_no_warning_without_a_reason(install):
    assert install.run({})["warnings"] == [], "an empty working directory"

    (install.cwd / ".env").write_text("", encoding="utf-8")
    assert install.run({"warn_about_cwd": False})["warnings"] == [], "`dra` leaves it to the page"

    install.cwd = install.user_dir
    (install.user_dir / ".env").write_text("", encoding="utf-8")
    assert install.run({})["warnings"] == [], "the working directory IS the data folder"


def test_a_project_folder_install_never_warns(install):
    (install.site / "pyproject.toml").write_text("", encoding="utf-8")
    (install.cwd / ".env").write_text("", encoding="utf-8")

    assert install.run({})["warnings"] == []
