"""
`.github/scripts/constraints_generate.py`'nin ağsız kısımları.

İDDİA. Kısıt dosyası yalnız dolaylı paketleri tutar ve 6D-3b-1'de ölçülen
üreticiyle (uv 0.12.19, `x86_64-manylinux_2_39`, Python 3.11) üretilir. Bunu
betikte üç şey sağlıyor ve her biri burada ayrı tutuluyor:

  * komut her doğrudan pini ve pip/setuptools/wheel'i `--no-emit-package`
    olarak taşıyor — doğrudan adlar bugünkü requirements dosyalarından
    okunuyor, yani bir pin eklenince komut da kendiliğinden değişiyor;
  * başlık yeniden üretim tarifini ve "elle düzenlenmez" uyarısını taşıyor;
  * başlık, kırmızı bir Dependabot PR'ında ne yapılacağı için
    `CONTRIBUTING.md`'nin var olan bir bölümüne işaret ediyor (6D-3b-2c) —
    bölüm yeniden adlandırılırsa işaret boşa düşmesin diye bölümün varlığı da
    tutuluyor;
  * sürüm kapısı başka bir uv ile çalışmayı reddediyor.

uv burada hiç çağrılmıyor: depoda ağ testi yok, ve uv CI'ın kurduğu kümede
değil. Gerçek üretimin sonucunu `tests/test_constraints_file.py` tutuyor.

BOŞUNA GEÇMEME. Doğrudan ad sayısı en az 13 olmalı (2026-10-13'te
requirements.txt 9 + requirements-dev.txt 4). Desen hiçbir satırı yakalamazsa
"her doğrudan ad dışlanmış" iddiası boş bir küme üzerinde doğru çıkardı.
"""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

# The repo, not the config sandbox — same reason as tests/test_pip_audit_gate.py.
REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / ".github" / "scripts" / "constraints_generate.py"

# A CI script, not part of the package, so it is loaded by path.
_spec = importlib.util.spec_from_file_location("constraints_generate", SCRIPT_PATH)
generate = importlib.util.module_from_spec(_spec)
sys.modules["constraints_generate"] = generate
_spec.loader.exec_module(generate)


def _emitted_exclusions(command: list[str]) -> set[str]:
    return {
        command[i + 1] for i, part in enumerate(command) if part == "--no-emit-package"
    }


def test_command_excludes_every_direct_pin_and_the_installer_trio():
    directs = generate.direct_pins(REPO_ROOT)
    assert len(directs) >= 13, (
        f"requirements.txt + requirements-dev.txt'te yalniz {len(directs)} dogrudan pin "
        "bulundu; desen satirlari yakalamiyor olabilir."
    )

    command = generate.build_command("uv", directs)
    assert command[:4] == ["uv", "pip", "compile", "requirements-dev.txt"]
    assert _emitted_exclusions(command) == {*directs, "pip", "setuptools", "wheel"}
    for flag, value in [("--python-platform", "x86_64-manylinux_2_39"),
                        ("--python-version", "3.11")]:
        assert command[command.index(flag) + 1] == value
    for flag in ("--no-header", "--no-annotate", "--no-config"):
        assert flag in command
    assert "--upgrade" not in command, "bayraksiz uretim surumleri degistirmemeli"

    one = generate.build_command("uv", directs, upgrade_packages=("urllib3",))
    assert one[one.index("--upgrade-package") + 1] == "urllib3"
    assert "--upgrade" not in one


def test_header_carries_the_recipe_and_the_not_editable_mark():
    directs = generate.direct_pins(REPO_ROOT)
    header = generate.render_header("2026-10-13", directs)
    text = "\n".join(header)

    assert "ELLE DUZENLENMEZ" in header[1]
    assert "python .github/scripts/constraints_generate.py" in text
    assert "uv 0.12.19, hedef x86_64-manylinux_2_39, --python-version 3.11" in text
    assert "Tarih (UTC): 2026-10-13" in text
    for name in directs:
        assert f"--no-emit-package {name}" in text
    assert all(line.startswith("#") for line in header)
    assert text.isascii(), "baslik ASCII olmali (modul docstring'i: cp1254)"


def test_the_cutoff_day_is_included_and_does_not_depend_on_the_time_zone():
    directs = generate.direct_pins(REPO_ROOT)
    command = generate.build_command("uv", directs, upgrade=True, cutoff="2026-12-31")
    assert command[command.index("--exclude-newer") + 1] == "2027-01-01T00:00:00Z"
    assert "--exclude-newer" not in generate.build_command("uv", directs)


@pytest.mark.parametrize("text", ["2026-12-32", "20261222", "22.12.2026", "2026-12-22T10:00Z", ""])
def test_a_cutoff_that_is_not_a_date_is_refused(text):
    with pytest.raises(SystemExit):
        generate.parse_args(["--exclude-newer", text])


def test_header_names_the_cutoff_only_when_there_is_one():
    directs = generate.direct_pins(REPO_ROOT)
    plain = generate.render_header("2026-12-25", directs)
    limited = generate.render_header("2026-12-25", directs, "2026-12-22")
    added = [line for line in limited if line not in plain]
    assert added == ["# Yayim siniri (UTC): 2026-12-22 (bu gun dahil)"]
    assert [line for line in limited if line != added[0]] == plain


def test_main_hands_the_cutoff_to_uv_and_writes_it_into_the_file(tmp_path, monkeypatch):
    for name in generate.DIRECT_FILES:
        (tmp_path / name).write_bytes((REPO_ROOT / name).read_bytes())
    commands = []

    def fake_uv(command, **kwargs):
        commands.append(command)
        if command[1:] != ["--version"]:
            Path(command[-1]).write_text("certifi==2026.1.1\n", encoding="utf-8")
        return SimpleNamespace(stdout=f"uv {generate.UV_VERSION}")

    monkeypatch.setattr(generate, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(generate.subprocess, "run", fake_uv)
    assert generate.main(["--uv", "fake-uv", "--exclude-newer", "2026-12-22"]) == 0

    resolve = commands[-1]
    assert resolve[resolve.index("--exclude-newer") + 1] == "2026-12-23T00:00:00Z"
    lines = (tmp_path / generate.OUTPUT).read_text(encoding="ascii").splitlines()
    assert "# Yayim siniri (UTC): 2026-12-22 (bu gun dahil)" in lines
    assert lines[-1] == "certifi==2026.1.1"


def test_header_points_to_a_contributing_section_that_exists():
    header = generate.render_header("2026-10-13", generate.direct_pins(REPO_ROOT))
    text = "\n".join(header)
    section = generate.CONTRIBUTING_SECTION
    assert "CONTRIBUTING.md" in text and f"'{section}'" in text, (
        "Baslik CONTRIBUTING.md'deki bolume isaret etmiyor (6D-3b-2c)."
    )

    # Başlık ASCII (cp1254), CONTRIBUTING.md Türkçe: bölüm adları katlanarak
    # karşılaştırılır.
    fold = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    contributing = (REPO_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    sections = [
        line[3:].strip().translate(fold)
        for line in contributing.splitlines()
        if line.startswith("## ")
    ]
    assert section in sections, (
        f"Basligin isaret ettigi bolum ('{section}') CONTRIBUTING.md'de yok; "
        f"bolumler: {sections}. Bolum yeniden adlandirildiysa uretecteki "
        "CONTRIBUTING_SECTION da degisir ve dosya yeniden uretilir."
    )


def test_version_gate_refuses_any_other_uv():
    assert generate.check_uv_version("uv 0.12.19 (bea1384 2026-09-24)") == "0.12.19"
    for output in ("uv 0.12.20 (abc1234 2026-09-30)", "uv 0.13.0", "", "pip 26.2.1"):
        with pytest.raises(SystemExit, match="uv 0.12.19 gerekli"):
            generate.check_uv_version(output)
