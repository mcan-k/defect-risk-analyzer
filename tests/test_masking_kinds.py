"""
Which kinds of value the anonymizer masks, which it leaves, and how long it
takes (Faz 6E-3b, question a; user decisions K1 and K2, 2026-12-23).

On M29, 16 of the 62 kinds below pass. The rest — short passwords, JSON secrets,
connection strings, JWTs, Turkish phone and identity numbers, IBANs, cards —
reached the LLM, whole or in part.

THE FAKE SECRETS ARE BUILT AT RUN TIME. Written whole, a JWT or an AWS key id is
what the repository's own secret scan looks for, and its allowlist stays as
narrow as it is. Every value here is invented; the numbers with check digits are
the published test values of their formats.
"""

import json
import random
import re
import time
from pathlib import Path

import pytest

from defect_risk_analyzer.anonymizer import _RULES, DataAnonymizer
from defect_risk_analyzer.ui import i18n

SAMPLES = Path(__file__).resolve().parents[1] / "src" / "defect_risk_analyzer" / "sample_data"
PIECES = ("Qx7Lm2Vt", "9Rk4Zp8W", "d3Hs6Yb1")
RUN = "".join(PIECES)
SHORT = "Gizli" + "9x7Q"
JWT = ".".join(["ey" + "JhbGciOiJIUzI1NiJ9", "ey" + "JzdWIiOiJkZW5lbWUifQ", RUN])
PEM = "-----BEGIN RSA PRIVATE" + f" KEY-----\n{RUN}\n{RUN}"

SENTENCES = [
    "Müşteri kaydında {} görüldü, ekran dondu.",
    "The customer record shows {} and the page froze.",
]


def masked(text: str) -> str:
    with DataAnonymizer().session() as scope:
        return scope.anonymize_query(text)


# (kind, what the text says, the part that must not survive, token category)
KINDS = [
    ("email", "deneme.kisi@ornek.invalid", None, "EMAIL"),
    ("email-turkish-letters", "ayşe.yılmaz@ornek.invalid", None, "EMAIL"),
    ("url", "https://panel.ornek.invalid/musteri?id=48213", None, "URL"),
    ("ipv4", "203.0.113.47", None, "IP"),
    ("ipv4-like-a-phone", "203.100.113.147", None, "IP"),
    ("phone-plus-90", "+90 532 000 11 22", None, "PHONE"),
    ("phone-plus-90-joined", "+905320001122", None, "PHONE"),
    ("phone-0532", "0532 000 11 22", None, "PHONE"),
    ("phone-0532-joined", "05320001122", None, "PHONE"),
    ("phone-0-(532)", "0 (532) 000 11 22", None, "PHONE"),
    ("phone-0-(532)-short", "0 (532) 000-1122", None, "PHONE"),
    ("phone-(0212)", "(0212) 000 11 22", None, "PHONE"),
    ("phone-0532-dashes", "0532-000-11-22", None, "PHONE"),
    ("phone-0090", "0090 532 000 11 22", None, "PHONE"),
    ("phone-mobile-without-0", "532 000 11 22", None, "PHONE"),
    ("phone-us-dashes", "555-000-1122", None, "PHONE"),
    ("phone-us-parentheses", "(555) 000-1122", None, "PHONE"),
    ("tckn", "10000000146", None, "TCKN"),
    ("iban-spaced", "TR33 0006 1005 1978 6457 8413 26", None, "IBAN"),
    ("iban-with-a-card-inside", "TR39 0006 4100 5000 0000 0000 00", None, "IBAN"),
    ("iban-joined", "TR330006100519786457841326", None, "IBAN"),
    ("iban-lower-case", "tr330006100519786457841326", None, "IBAN"),
    ("card-spaced", "4111 1111 1111 1111", None, "CARD"),
    ("card-joined", "4111111111111111", None, "CARD"),
    ("card-dashes", "4111-1111-1111-1111", None, "CARD"),
    ("connection-string", f"postgres://uyg:{SHORT}@db.ornek.invalid:5432/satis", None, "SECRET"),
    ("connection-string-no-dot", f"redis://uyg:{SHORT}@onbellek:6379/0", None, "SECRET"),
    ("connection-string-slash", f"amqp://u:ab/{SHORT}@kuyruk/x", SHORT, "SECRET"),
    ("bearer", f"Bearer {RUN}", RUN, "TOKEN"),
    ("bearer-letters-only", "Bearer " + "abcdefghijk", "abcdefghijk", "TOKEN"),
    ("bearer-lower-case", f"bearer {RUN}", RUN, "TOKEN"),
    ("jwt", JWT, None, "TOKEN"),
    ("basic-auth", f"Authorization: Basic {RUN}==", RUN, "TOKEN"),
    ("auth-header-without-scheme", f"Authorization: {RUN}", RUN, "SECRET"),
    ("groq-key", "gs" + "k_" + RUN, None, "APIKEY"),
    ("openai-key", "s" + "k-" + RUN, None, "APIKEY"),
    ("github-classic", "gh" + "p_" + RUN, None, "APIKEY"),
    ("github-fine-grained", "github" + "_pat_" + RUN, None, "APIKEY"),
    ("slack", "xo" + "xb-" + RUN, None, "APIKEY"),
    ("atlassian", "ATA" + "TT" + RUN, None, "APIKEY"),
    ("gitlab", "gl" + "pat-" + RUN, None, "APIKEY"),
    ("aws-key-id", "AK" + "IA" + "QX7LM2VT9RK4ZP8W", None, "APIKEY"),
    ("google-key", "AI" + "za" + RUN + "Kq5Nf0Jc7Tg", None, "APIKEY"),
    ("private-key", PEM + "\n-----END RSA PRIVATE" + " KEY-----", PEM, "SECRET"),
    ("password-equals-long", f"password={RUN}", RUN, "SECRET"),
    ("password-equals-short", f"password={SHORT}", SHORT, "SECRET"),
    ("password-equals-letters-only", "password=" + "kediler", "kediler", "SECRET"),
    ("password-equals-quoted", 'password="' + 'mavi kedi evi"', "mavi kedi evi", "SECRET"),
    ("password-colon", f"password: {SHORT}", SHORT, "SECRET"),
    ("sifre-colon", f"şifre: {SHORT}", SHORT, "SECRET"),
    ("sifre-upper-case", f"ŞİFRE: {SHORT}", SHORT, "SECRET"),
    ("sifreniz-colon", f"Şifreniz: {SHORT}", SHORT, "SECRET"),
    ("parola-equals", f"parola={RUN}", RUN, "SECRET"),
    ("json-password", f'"password": "{RUN}"', RUN, "SECRET"),
    ("json-password-letters-only", '"password": "' + 'kediler"', "kediler", "SECRET"),
    ("json-password-with-spaces", '"password": "' + 'mavi kedi evi"', "mavi kedi evi", "SECRET"),
    ("json-escaped", f'{{\\"password\\": \\"{SHORT}\\"}}', SHORT, "SECRET"),
    ("json-api-key", f'"api_key": "{RUN}"', RUN, "SECRET"),
    ("x-api-key-header", f"X-API-Key: {RUN}", RUN, "SECRET"),
    ("client-secret", f"client_secret={RUN}", RUN, "SECRET"),
    ("env-variable", f"DB_PASSWORD={SHORT}", SHORT, "SECRET"),
    ("cookie-session", f"Cookie: session={RUN}", RUN, "SECRET"),
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=["tr", "en"])
@pytest.mark.parametrize("text,secret,category", [k[1:] for k in KINDS], ids=[k[0] for k in KINDS])
def test_a_value_of_this_kind_never_leaves(sentence, text, secret, category):
    result = masked(sentence.format(text))
    if secret is None:
        # All of it goes, a "0 " in front of a phone number included.
        assert result == sentence.format(f"[{category}_001]")
        return

    # A cookie is masked twice, the value and then the line: hence any number.
    assert re.search(rf"\[{category}_\d{{3}}\]", result)
    # Not even a piece: a fragment beside a token reads as masked.
    pieces = {secret[i:i + 4] for i in range(len(secret) - 3)}
    assert not {piece for piece in pieces if piece in result and piece not in sentence}
    before, after = sentence.split("{}")
    assert result.startswith(before) and result.endswith(after)


def test_a_private_key_cut_off_in_the_middle_is_masked_to_the_end():
    assert masked(f"anahtar:\n{PEM}") == "anahtar:\n[SECRET_001]"


# The other half of the claim README and the Settings page make. Not a wish:
# whoever adds a rule for one of these changes the documents with it.
@pytest.mark.parametrize(
    "text",
    [
        "Ayşe Örnekoğlu", "Jane Sampleton", "[~ayse.deneme]", "@ayse.deneme",
        "panel.ornek.invalid/musteri/48213", "db-uretim-03.ornek.local",
        "C:\\Users\\ayse.deneme\\Belgeler", "2001:db8:85a3::8a2e:370:7334",
        "02:1a:4b:5c:6d:7e", "password: " + "kediler",
    ],
)
def test_these_kinds_are_not_recognised(text):
    assert masked(SENTENCES[0].format(text)) == SENTENCES[0].format(text)


@pytest.mark.parametrize("language", ["tr", "en"])
def test_the_settings_page_names_every_category_that_is_masked(language):
    """The table is what a user decides by. PERSON is the counter with no rule."""
    path = Path(i18n.__file__).parent / "locales" / f"{language}.json"
    table = json.loads(path.read_text(encoding="utf-8"))["settings.anon.table"]

    assert set(re.findall(r"\[([A-Z]+)_001\]", table)) == {rule.category for rule in _RULES}


# ---------------------------------------------------------------------------
# Ordinary bug text comes out as it went in
# ---------------------------------------------------------------------------

ORDINARY = [
    "Build 20241105123 hata verdi", "Trace id 1234567890", "Memory grew 1024 2048 4096 MB",
    "SKU 4512 8890 12", "sipariş 100-2003-77", "v2.10.3.4567", "2026-12-23T17:20:03.196",
    "Şifre: alanı boş geliyor", "password: field stays empty", "token expired after 30 minutes",
    "Şifre yanlış girildiğinde uyarı yok", "the token: value is missing",
    "session timeout: 30 dakika", "sipariş no 12345678901", "kayıt 98765432109 bulunamadı",
    "timestamp 1766500000000", "API key is required", "secret santa kampanyası",
    "takip no 1Z999AA10123456784", "GB rows 1000 of 5000", "hash 9f86d081884c7d659a2feaa0c55ad015",
    "http 404 döndü", "saat 0212 de", "fatura 0532000112", "token=null", "password=null gidiyor",
    # Found while the rules were written.
    "if password == confirmation the form is sent", "token = getToken(user) returns nothing",
    "Basic authentication is refused", "bearer token is missing", "Authorization: header eksik",
    "session: 2 saat sonra düşüyor", "Kart 4111 1111 1111 1112 reddedildi",
    "TR33 0006 1005 1978 6457 8413 27 geçersiz", "password: null",
    "bearer authentication fails", "password==confirmation is false",
    "session: 2026-12-23 günü kapandı",
]


def _sample_texts() -> list[str]:
    return [
        bug[field]
        for name in ("sample_bugs.json", "sample_bugs_en.json")
        for bug in json.loads((SAMPLES / name).read_text(encoding="utf-8"))
        for field in ("summary", "description")
    ]


def test_the_sample_bugs_are_there_to_be_checked():
    assert len(_sample_texts()) == 80


@pytest.mark.parametrize("text", [*ORDINARY, *_sample_texts()])
def test_ordinary_bug_text_is_left_alone(text):
    assert masked(text) == text


def test_a_random_number_seldom_passes_for_an_identity_or_a_card_number():
    """The check digits are the rule: 1 in 100 and 1 in 10 is what they leave."""
    rng = random.Random(1)
    elevens = [str(rng.randrange(10**10, 10**11)) for _ in range(5000)]
    sixteens = [str(rng.randrange(4 * 10**15, 5 * 10**15)) for _ in range(5000)]

    assert sum("TCKN" in masked(n) for n in elevens) < 100
    assert sum("CARD" in masked(n) for n in sixteens) < 600


# ---------------------------------------------------------------------------
# Order: what a rule takes from the next one
# ---------------------------------------------------------------------------

def test_an_iban_ends_where_its_country_says():
    assert masked("TR33 0006 1005 1978 6457 8413 26 VE TUTAR 500") == "[IBAN_001] VE TUTAR 500"


def test_a_secret_inside_a_url_comes_back_with_the_url():
    text = f"istek https://ornek.invalid/geri?token={RUN} ile gitti"
    with DataAnonymizer().session() as scope:
        hidden = scope.anonymize_query(text)
        assert RUN not in hidden and "ornek.invalid" not in hidden
        assert scope.deanonymize_text(hidden) == text


def test_every_value_in_one_text_is_masked_and_restored():
    text = "\n".join(kind[1] for kind in KINDS if "private-key" not in kind[0])
    with DataAnonymizer().session() as scope:
        hidden = scope.anonymize_query(text)
        for _name, whole, secret, _category in KINDS:
            assert (secret or whole) not in hidden
        assert scope.deanonymize_text(hidden) == text


# ---------------------------------------------------------------------------
# Time
# ---------------------------------------------------------------------------

LONG = 100_000
HOSTILE = {
    "letters": "a", "digits": "1", "spaced-digits": "1 ", "dashed-digits": "123-", "dots": "a.",
    "at-signs": "a@", "plus-signs": "+1 ", "quotes": '"', "backslashes": "\\", "spaces": " ",
    "tabs": "bearer\t", "schemes": "a://", "colons": "a:", "scheme-passwords": "a://b:c",
    "jwt-heads": "ey" + "J", "jwt-parts": "ey" + "Jaaaaaaaa.", "labels": "password",
    "label-equals": "password=", "label-colon": "password: ", "label-colon-joined": "password:",
    "label-quotes": 'password: "', "auth": "authorization: ", "basic": "Basic ",
    "iban": "TR33 ", "card": "4111 ", "parentheses": "(0212)", "key-heads": "s" + "k-",
    "pem": "-----BEGIN PRIVATE" + " KEY-----", "pem-heads": "-----BEGIN ", "turkish": "ş",
    "lines": "a\n",
}


@pytest.mark.parametrize("unit", HOSTILE.values(), ids=HOSTILE.keys())
def test_a_long_text_does_not_stall_the_masking(unit):
    """Each of these is 100,000 characters of the worst input for some rule.

    M29's e-mail pattern alone needed 9 seconds for "letters", because it tried
    again from every character; the rules here need under 0.1. The limit is loose
    on purpose, for a slow CI machine.
    """
    text = (unit * (LONG // len(unit) + 1))[:LONG]
    start = time.perf_counter()
    masked(text)
    assert time.perf_counter() - start < 5
