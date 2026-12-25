"""Take the README's screenshots: docs/images/{en,tr}/{overview,bugs,analysis}.png.

    python -m venv <temp>/shots
    <temp>/shots/Scripts/python -m pip install playwright==1.66.1
    <temp>/shots/Scripts/python tests/tools/screenshots.py .venv/Scripts/python

The argument is a Python that can run the dashboard; Playwright is not one of
this project's packages, so it stays in a throwaway environment. The browser is
Microsoft Edge; `--channel chrome` uses Chrome.

Each language gets its own dashboard on the sample data, in a temporary folder:
no .env, stored key or result of yours is read, and nothing leaves the machine.
The text on the Analysis page is REPLY below, served by a local stand-in for the
LLM; the score above it is calculated. The README's caption says so.
"""

import argparse
import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "src" / "defect_risk_analyzer" / "ui"
IMAGES = ROOT / "docs" / "images"
WINDOW = {"width": 1500, "height": 1200}
SETTINGS = ("DRA_", "STREAMLIT", "GROQ", "OPENAI", "JIRA", "API_", "LLM_", "USE_", "PYTHON")

QUERY = {
    "en": "refund amount is wrong after a partial return",
    "tr": "kısmi iadeden sonra ödeme tutarı yanlış",
}
REPLY = {
    "en": {
        "reasoning": "Three of the 20 recorded bugs are in Payment and none of them is closed: "
        "3D Secure verification (AP-201, Highest), the refund amount (AP-202, High) and the "
        "missing bank reference (AP-203, Medium). The query is closest to AP-202, where VAT is "
        "left out of the refund. Few bugs, all open, and one of them blocks card payments: test "
        "refunds together with the payment methods they return to.",
        "affected_modules": ["Payment"],
        "test_scenarios": [
            "Refund one of three items and compare the amount, VAT included, with the invoice",
            "Refund an order paid by card with 3D Secure and one paid by wire transfer",
            "Refund the same order twice and check that the second attempt is refused",
        ],
        "recommended_actions": [
            "Fix AP-202 first and add its cases to the regression suite",
            "Review the rounding and VAT rules with the finance team",
        ],
    },
    "tr": {
        "reasoning": "Kayıtlı 20 bug'ın üçü Payment modülünde ve hiçbiri kapalı değil: 3D Secure "
        "doğrulaması (AP-201, Highest), iade tutarı (AP-202, High) ve kaydedilmeyen banka "
        "referansı (AP-203, Medium). Sorguya en yakın kayıt AP-202: iadede KDV hesaba "
        "katılmıyor. Kayıt az, ama hepsi açık ve biri kartla ödemeyi engelliyor; iadeler, "
        "yapıldıkları ödeme yöntemleriyle birlikte test edilmeli.",
        "affected_modules": ["Payment"],
        "test_scenarios": [
            "Üç üründen birini iade et, KDV dahil tutarı faturayla karşılaştır",
            "3D Secure ile kartla ödenen ve havaleyle ödenen birer siparişi iade et",
            "Aynı siparişi iki kez iade et, ikincisinin reddedildiğini doğrula",
        ],
        "recommended_actions": [
            "Önce AP-202'yi düzelt, senaryolarını regresyon setine ekle",
            "Yuvarlama ve KDV kurallarını finans ekibiyle gözden geçir",
        ],
    },
}


def stand_in_llm(language: str) -> str:
    """Start a local server that answers every LLM call with REPLY. Its address."""

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            message = {"role": "assistant", "content": json.dumps(REPLY[language])}
            choice = {"index": 0, "finish_reason": "stop", "message": message}
            body = json.dumps({"id": "x", "object": "chat.completion", "created": 1,
                               "model": "stand-in", "choices": [choice]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


def start_dashboard(python: str, language: str, folder: str) -> tuple[subprocess.Popen, str]:
    """The ordinary dashboard on the sample data, with everything in `folder`."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(SETTINGS)} | {
        "DRA_BASE_DIR": folder,
        "DRA_LANGUAGE": language,
        "USE_MOCK_DATA": "True",
        "GROQ_API_KEY": "stand-in",
        "GROQ_BASE_URL": stand_in_llm(language),
        "GROQ_SLEEP": "0",
        # The operating system's credential store stays out of it.
        "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
        "PYTHONPATH": str(ROOT / "src"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    process = subprocess.Popen(
        [python, "-m", "streamlit", "run", str(UI / "app.py"), f"--server.port={port}",
         "--server.headless=true", "--browser.gatherUsageStats=false",
         "--client.toolbarMode=viewer"],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    address = f"http://127.0.0.1:{port}"
    for _ in range(200):
        try:
            urllib.request.urlopen(f"{address}/_stcore/health", timeout=2).close()
            return process, address
        except OSError:
            time.sleep(0.3)
    process.kill()
    raise SystemExit("The dashboard did not start.")


def settle(page) -> None:
    """Wait until two pictures in a row are the same."""
    before = None
    for _ in range(40):
        page.wait_for_timeout(800)
        now = page.screenshot()
        if now == before and not page.locator("[data-testid=stStatusWidget]").count():
            return
        before = now


def take(page, address: str, language: str) -> None:
    """The three pictures, all at the size of WINDOW."""
    text = json.loads((UI / "locales" / f"{language}.json").read_text(encoding="utf-8"))
    folder = IMAGES / language
    folder.mkdir(parents=True, exist_ok=True)

    def save(name: str) -> None:
        page.mouse.move(WINDOW["width"] - 5, 5)
        settle(page)
        if page.locator("[data-testid=stException]").count():
            raise SystemExit(f"{language}/{name}: the page shows an exception.")
        page.screenshot(path=folder / f"{name}.png")
        print(f"{language}/{name}.png", (folder / f"{name}.png").stat().st_size // 1024, "KB")

    page.goto(address)
    page.locator(".js-plotly-plot").first.wait_for(timeout=60000)
    save("overview")

    page.goto(f"{address}/buglar")
    page.get_by_role("tab", name=text["bugs.tab.patterns"]).click(timeout=60000)
    page.locator("[data-testid=stExpander] summary:visible").first.click(timeout=60000)
    save("bugs")

    page.goto(f"{address}/analiz")
    page.get_by_text(text["analysis.type.free_text"]).first.click(timeout=60000)
    box = page.get_by_role("textbox", name=text["analysis.query"])
    box.fill(QUERY[language])
    box.press("Enter")
    settle(page)
    page.get_by_role("button", name=text["analysis.run"]).click()
    page.get_by_text(REPLY[language]["test_scenarios"][0]).wait_for(timeout=60000)
    save("analysis")


def main() -> int:
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description="Take the README's screenshots.")
    parser.add_argument("python", help="a Python that can run the dashboard")
    parser.add_argument("--channel", default="msedge", help="msedge (default) or chrome")
    options = parser.parse_args()
    python = str(Path(options.python).absolute())

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=options.channel)
        for language in REPLY:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                process, address = start_dashboard(python, language, folder)
                try:
                    page = browser.new_page(viewport=WINDOW, device_scale_factor=1.25,
                                            reduced_motion="reduce")
                    take(page, address, language)
                    page.close()
                finally:
                    process.terminate()
                    process.wait(timeout=30)
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
