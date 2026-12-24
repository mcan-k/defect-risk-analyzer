"""
Kurulum denetimi: depo kopyasından pipx ile kurulan program açılıyor mu?

NEDEN. `tests.yml` paketi depodan, kısıt dosyasıyla ve yalnız Linux'ta kurar.
Kullanıcının yolu başka: pipx, kendi işletim sistemi, depo dışında bir klasör.
O yolda çıkan bozukluklar (pakete girmeyen örnek veri, eksik bir wheel, yeni
bir dolaylı sürüm) CI yeşilken görünmez. Kurulum bu yüzden KISITSIZ.

BETİK NE YAPAR
  1. pipx ile kurar; her şey geçici bir klasörde durur.
  2. Kurulu programı boş bir klasörden, boş bir kullanıcı klasörüyle çalıştırır:
     iki dilde 20 örnek bug gerçek ChromaDB'ye yazılır, arama ve pattern koşar.
  3. `dra`yı başlatır: panelin sağlık adresi yanıt vermeli ve port yalnız
     127.0.0.1'de dinlenmeli (işletim sisteminin kendi listesinden).

Kaynak klasörde `build/` varsa durur: setuptools oradaki eski dosyaları wheel'e
koyar ve denetim, depoda artık olmayan bir dosyayla yeşil verirdi.

Sır kullanmaz, LLM ve Jira çağrısı yapmaz. Ağ: PyPI ve chromadb'nin model
dosyası. Yalnız standart kütüphane; pipx, bu betiği koşan Python'da kurulu olmalı.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_BUGS = 20
HEALTH_TIMEOUT = 120

# Settings a machine may already carry; the check must not see them.
_FOREIGN = (
    "DRA_", "GROQ", "OPENAI", "JIRA", "API_", "LLM_", "STREAMLIT", "PYTHON", "PIP_", "PIPX_",
)

# Runs inside the installed environment, so it can import only the package. The
# search must list the bug it was asked for, not list it first: the embedding
# model is weak on Turkish (docs/KNOWN-DEBT.md), and quality is not the question.
PROBE = """
import json
from pathlib import Path
import defect_risk_analyzer
from defect_risk_analyzer import config
config.init()
from defect_risk_analyzer.adapters.vector_store import VectorStore
from defect_risk_analyzer.jira_client import load_bugs_from_file
from defect_risk_analyzer.pattern_detector import detect_patterns
bugs = load_bugs_from_file()
store = VectorStore()
store.upsert_bugs(bugs)
found = store.query_similar(bugs[0]["summary"]) if bugs else []
print("PROBE" + json.dumps({
    "package": str(Path(defect_risk_analyzer.__file__).resolve()),
    "data": str(config.BASE_DIR),
    "bugs": len(bugs),
    "indexed": store.count(),
    "query_ok": bugs[0]["summary"] in [bug.get("summary") for bug in found] if bugs else False,
    "patterns": len(detect_patterns(bugs, store.collection)),
}))
"""


class CheckFailed(Exception):
    """The installed program does not do what a user needs."""


def clean_env(base: dict[str, str], home: Path) -> dict[str, str]:
    """The environment of a user who has never run the program."""
    env = {k: v for k, v in base.items() if not k.upper().startswith(_FOREIGN)}
    env.update(HOME=str(home), USERPROFILE=str(home), USE_MOCK_DATA="True")
    return env


def probe_problems(result: dict, home: Path, repo: Path = REPO_ROOT) -> list[str]:
    """What is wrong with one probe result; empty when nothing is."""
    problems = []
    if Path(result["package"]).is_relative_to(repo):
        problems.append(f"the package was imported from the checkout: {result['package']}")
    if Path(result["data"]) != home.resolve() / ".defect-risk-analyzer":
        problems.append(f"the data folder is not in the home folder: {result['data']}")
    for name in ("bugs", "indexed"):
        if result[name] != SAMPLE_BUGS:
            problems.append(f"{name}: {result[name]}, expected {SAMPLE_BUGS}")
    if not result["query_ok"]:
        problems.append("the search did not return the bug it was asked for")
    if result["patterns"] < 1:
        problems.append("no pattern was found in the sample bugs")
    return problems


def listeners(table: str, port: int) -> set[str]:
    """
    Addresses listening on `port`, from `ss -Hltn` or `netstat -an`.

    A listening row is known by its remote end (`*`, or port 0 on Windows), not
    by the state column: Windows translates that word.
    """
    found = set()
    for line in table.splitlines():
        fields = line.split()
        if not fields or fields[0].lower().startswith("udp"):
            continue
        for local, remote in zip(fields, fields[1:], strict=False):
            # macOS writes the port after a dot: 127.0.0.1.8501
            match = re.fullmatch(rf"(.+)[:.]{port}", local)
            if match and (remote == "*.*" or remote.endswith((":*", ":0"))):
                found.add(match.group(1).strip("[]"))
    return found


def panel_problem(status: int | None, addresses: set[str]) -> str | None:
    """What is wrong with the running dashboard; None when nothing is."""
    if status != 200:
        return "dra did not open the dashboard"
    if addresses != {"127.0.0.1"}:
        return f"the dashboard listens on {sorted(addresses)}, not only on 127.0.0.1"
    return None


def _listening_table() -> str:
    command = ["ss", "-Hltn"] if sys.platform == "linux" else ["netstat", "-an"]
    done = subprocess.run(command, capture_output=True, check=True)
    return done.stdout.decode("utf-8", errors="replace")


def _stop(process: subprocess.Popen) -> None:
    """Ends `dra` and the Streamlit process it started."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True
        )
    else:
        # Already gone: Linux says "no such process", macOS "not permitted".
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
    process.wait(timeout=30)


def _install(root: Path) -> tuple[Path, Path]:
    """pipx install, without constraints. Returns (`dra`, the environment's Python)."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PIP_", "PIPX_"))}
    env.update(
        PIPX_HOME=str(root / "pipx"),
        PIPX_BIN_DIR=str(root / "bin"),
        PIPX_MAN_DIR=str(root / "man"),
    )
    subprocess.run(
        [sys.executable, "-m", "pipx", "install", "--python", sys.executable, str(REPO_ROOT)],
        env=env,
        cwd=root,
        check=True,
    )
    windows = sys.platform == "win32"
    venv = root / "pipx" / "venvs" / "defect-risk-analyzer"
    return (
        root / "bin" / ("dra.exe" if windows else "dra"),
        venv / ("Scripts/python.exe" if windows else "bin/python"),
    )


def _probe(python: Path, language: str, home: Path, cwd: Path) -> None:
    env = clean_env(dict(os.environ), home) | {"DRA_LANGUAGE": language, "PYTHONUTF8": "1"}
    done = subprocess.run(
        [str(python), "-c", PROBE], env=env, cwd=cwd, capture_output=True, encoding="utf-8"
    )
    lines = [x for x in done.stdout.splitlines() if x.startswith("PROBE")]
    if done.returncode or not lines:
        raise CheckFailed(f"[{language}] the program stopped:\n{done.stderr[-3000:]}")
    result = json.loads(lines[-1].removeprefix("PROBE"))
    print(f"[{language}] {result}", flush=True)
    problems = probe_problems(result, home)
    if problems:
        raise CheckFailed(f"[{language}] " + "; ".join(problems))


def _panel(dra: Path, home: Path, cwd: Path, log_file: Path) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = clean_env(dict(os.environ), home)
    env.update(STREAMLIT_PORT=str(port), STREAMLIT_SERVER_HEADLESS="true")
    url = f"http://127.0.0.1:{port}/_stcore/health"

    with log_file.open("w") as log:
        process = subprocess.Popen(
            [str(dra)],
            env=env,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=sys.platform != "win32",
        )
        try:
            started = time.monotonic()
            status = None
            while status is None and time.monotonic() - started < HEALTH_TIMEOUT:
                if process.poll() is not None:
                    break
                try:
                    status = urllib.request.urlopen(url, timeout=3).status
                except OSError:
                    time.sleep(0.5)
            addresses = listeners(_listening_table(), port)
        finally:
            _stop(process)

    print(f"[dra] health {status}, listening on {sorted(addresses)}", flush=True)
    problem = panel_problem(status, addresses)
    if problem:
        tail = log_file.read_text(encoding="utf-8", errors="replace")[-3000:]
        raise CheckFailed(f"{problem}\n{tail}")


def main() -> int:
    # The program's log can hold letters the runner's console encoding lacks.
    sys.stdout.reconfigure(errors="replace")
    if (REPO_ROOT / "build").exists():
        print("build/ exists: its old files would go into the wheel. Use a clean copy.")
        return 2
    # ignore_cleanup_errors: Windows keeps ChromaDB's files locked for a moment.
    with tempfile.TemporaryDirectory(prefix="dra-", ignore_cleanup_errors=True) as name:
        root = Path(name).resolve()
        home, cwd = root / "home", root / "elsewhere"
        home.mkdir()
        cwd.mkdir()
        try:
            started = time.monotonic()
            dra, python = _install(root)
            print(f"[pipx] installed in {time.monotonic() - started:.0f} s", flush=True)
            for language in ("tr", "en"):
                _probe(python, language, home, cwd)
            _panel(dra, home, cwd, root / "dra.log")
        except (CheckFailed, subprocess.CalledProcessError) as error:
            print(f"::error title=Install check::{str(error).splitlines()[0]}")
            print(error)
            return 1
    print("Install check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
