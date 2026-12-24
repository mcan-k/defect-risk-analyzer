"""
Her workflow aynı, sabitlenmiş runner imajında koşar.

WHY. GitHub `ubuntu-latest` etiketini 2026-10-19'dan itibaren Ubuntu 26'ya
taşıyor (actions/runner-images#14748). CI'ın çözdüğü paket kümesi platforma
bağlı — 6D-3'te ölçüldü: Linux `uvloop` çözüyor, Windows `colorama` — ve
6D-3b'nin kısıt dosyası CI ile aynı imajda üretilmek zorunda. Faz 6D-4d-1 bu
yüzden `tests.yml` ile `pr-risk-analysis.yml`'yi `ubuntu-24.04`'e sabitledi.
İki iş akışı zaten farklı çözünürlük test ediyor (biri `requirements-dev.txt`,
öteki yalnız `requirements.txt` kuruyor); buna bir de platform farkı
eklenmemeli.

Sabitlemenin kendisi tek satır, ve tek satırın sorunu yine aynı: biri bir gün
yalnız bir dosyayı değiştirir, CI yeşil kalır ve iki iş akışı sessizce ayrışır.
Yorum bunu söyler ama tutmaz. Bu dosya tutar.

ÜÇ TEST, ÜÇ AYRI İŞ.

  * `test_every_workflow_job_runs_on_the_pinned_runner` — iddianın kendisi:
    `.github/workflows/` altındaki her `runs-on:` değeri `EXPECTED_RUNNER`.
    Yalnız iki dosyaya değil her workflow'a bakar; sonradan eklenen bir
    workflow da kapsamda — 6D-4d-3'ün haftalık işi `chromadb-1x-watch.yml`
    kod değişikliği olmadan kapsama girdi. Tek istisna `install-check.yml`
    (Faz 7a): sorusu "her işletim sisteminde kuruluyor mu", bu yüzden
    imajları bir matristen gelir. Onlar da sabit: `MATRIX_RUNNERS`.
  * `test_runner_scan_is_not_vacuous` — birinci testin boşuna geçmediğini
    tutar. Desen hiçbir satırı yakalamazsa birinci test "her değer doğru"
    der, çünkü hiç değer yoktur. 6D-4c'nin imza kontrat testi aynı sebeple
    `**kwargs`'ın yokluğunu ayrıca assert ediyordu.
  * `test_every_workflow_on_disk_is_known` — ikincinin öteki yönü: diskteki
    her workflow `KNOWN_WORKFLOWS`'ta (Faz 6D-7a). Liste güncellenmezse
    kırmızı.

Ağsız, alt süreçsiz; yalnız metin okur. YAML ayrıştırıcısı kullanılmıyor:
`PyYAML` bu depoda doğrudan bir bağımlılık değil, chromadb üzerinden geliyor ve
6D-5'in chromadb işi kapanışı değiştirebilir. Bir testin kendi bağımlılığını
transitif bir zincire bırakması, 6D-3a'nın gerekçe bekçisinin `skip` riskiyle
aynı sınıf.

SABİTLEMEYİ KALDIRMAK BİR KARAR, KAZA DEĞİL. 26.04'e geçiş kendi PR'ında yapılır
ve `EXPECTED_RUNNER` orada değişir; tetikleyici docs/KNOWN-DEBT.md'de.
"""

import re
from pathlib import Path

# The repo, not the config sandbox — same reason as tests/test_dependency_pins.py.
REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"

# Faz 6D-4d-1'de seçilen imaj. Değiştirmek bir geçiş kararıdır — docstring'e
# ve docs/KNOWN-DEBT.md'deki tetikleyiciye bakın.
EXPECTED_RUNNER = "ubuntu-24.04"

# İmajını matristen alan iş akışları ve matrisin tamamı.
MATRIX_RUNNERS = {
    "install-check.yml": ["ubuntu-24.04", "windows-2025", "macos-15"],
}

# Varlığı bilinen iş akışları. Taramanın boş dönmediğinin kanıtı bunlar.
# chromadb-1x-watch.yml: Faz 6D-4d-3, haftalık chromadb 1.x izleyicisi.
# commit-checks.yml: Faz 6D-7a, commit e-posta bekçisi.
# install-check.yml: Faz 7a, üç işletim sisteminde pipx kurulum denetimi.
KNOWN_WORKFLOWS = (
    "tests.yml",
    "pr-risk-analysis.yml",
    "chromadb-1x-watch.yml",
    "commit-checks.yml",
    "install-check.yml",
)

# `runs-on:` değerini satır içi yorumu ve tırnakları atarak yakalar.
_RUNS_ON = re.compile(r"^\s*runs-on:\s*['\"]?(\$\{\{[^}]*\}\}|[^'\"\s#]+)", re.MULTILINE)
_MATRIX_OS = re.compile(r"^\s*os:\s*\[([^\]]*)\]", re.MULTILINE)


def _runners(text: str) -> list[str]:
    """`runs-on:` değerleri; `matrix.os` yerine matrisin imajları yazılır."""
    runners = []
    for value in _RUNS_ON.findall(text):
        if value == "${{ matrix.os }}":
            for images in _MATRIX_OS.findall(text):
                runners += [image.strip(" '\"") for image in images.split(",")]
        else:
            runners.append(value)
    return runners


def _runners_by_workflow() -> dict[str, list[str]]:
    """Her workflow dosyası için bulunan `runs-on:` değerleri, dosya sırasıyla."""
    files = sorted([*WORKFLOWS_DIR.glob("*.yml"), *WORKFLOWS_DIR.glob("*.yaml")])
    return {
        path.name: _runners(path.read_text(encoding="utf-8"))
        for path in files
    }


def test_every_workflow_job_runs_on_the_pinned_runner():
    """Her `runs-on:` değeri `EXPECTED_RUNNER` olmalı.

    "İki workflow aynı" ile "ikisi de 24.04" tek assert'te: hepsi aynı sabit
    değere eşitse birbirine de eşittir. Ayrı bir "aynı mı" testi, ikisi birlikte
    `ubuntu-latest`'e dönerse yeşil kalırdı.
    """
    wrong = [
        (name, runner)
        for name, runners in _runners_by_workflow().items()
        for runner in runners
        if name not in MATRIX_RUNNERS and runner != EXPECTED_RUNNER
    ]
    assert not wrong, (
        "Bir workflow sabitlenmis runner disinda kosuyor:\n"
        + "\n".join(f"  {name}: runs-on: {runner}" for name, runner in wrong)
        + f"\nbeklenen: runs-on: {EXPECTED_RUNNER} (Faz 6D-4d-1). Iki workflow "
        "ayni imajda kosmali; cozunen paket kumesi platforma bagli. 26.04'e "
        "gecis kendi PR'inda yapilir, tetikleyici docs/KNOWN-DEBT.md'de."
    )


def test_matrix_workflows_run_on_exactly_the_listed_images():
    """Matristeki imajlar da sabit; biri `-latest`'e dönerse ya da düşerse kırmızı."""
    found = _runners_by_workflow()
    assert {name: found.get(name) for name in MATRIX_RUNNERS} == MATRIX_RUNNERS


def test_runner_scan_is_not_vacuous():
    """Bilinen her workflow bulunmalı ve en az bir `runs-on:` taşımalı.

    Bu olmadan birinci test, desen bir gün hiçbir satırı yakalamazsa — dosya
    taşınırsa, anahtar yeniden biçimlenirse — "yanlış değer yok" diye geçer.
    """
    runners = _runners_by_workflow()
    missing = [name for name in KNOWN_WORKFLOWS if name not in runners]
    assert not missing, (
        f"Beklenen workflow dosyalari bulunamadi: {missing} "
        f"({WORKFLOWS_DIR} altinda). Tarama bos donuyor olabilir."
    )
    empty = [name for name in KNOWN_WORKFLOWS if not runners[name]]
    assert not empty, (
        f"Su workflow'larda hic `runs-on:` satiri yakalanmadi: {empty}. "
        "Desen ya da dosya bicimi degismis; birinci test bos yere gecer."
    )


def test_every_workflow_on_disk_is_known():
    """Diskteki her workflow `KNOWN_WORKFLOWS`'ta olmalı (Faz 6D-7a).

    İkinci testin öteki yönü: o, listedekilerin diskte olduğunu tutuyor; bu,
    diskte olanın listede olduğunu. Yeni bir workflow listeye eklenmezse burada
    kırmızı — ekleyen, ikinci testin kapsamını da genişletmiş olur.
    """
    unknown = sorted(set(_runners_by_workflow()) - set(KNOWN_WORKFLOWS))
    assert not unknown, (
        f"KNOWN_WORKFLOWS'ta olmayan workflow(lar): {unknown}. Yeni bir workflow "
        "eklendiyse listeye ve yanindaki yoruma eklenir."
    )
