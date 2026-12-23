"""
Data Anonymizer — PII masking before any external LLM call.

Provides reversible tokenization for data found in Jira bug records.
Masks: emails, IPv4 addresses, URLs, phone numbers, Turkish identity numbers,
IBANs, payment cards, and secrets (tokens, known key prefixes, private keys,
connection strings, labelled passwords). Person names are NOT masked — no name
recogniser ships here, and the Settings page says so.

WHAT THIS IS AND IS NOT. Pattern-based masking reduces what leaves the process;
it does not guarantee that nothing does. Names, user names, host names, IPv6
and identifiers these patterns have never seen pass straight through. The module
used to open with "Non-negotiable rule: NO PII ever reaches the LLM" — that is
a promise the implementation cannot keep, so it is gone rather than restated.

SCOPE, NOT STATE. A mapping belongs to exactly one analysis call. Open one with
`DataAnonymizer.session()`:

    with anonymizer.session() as anon:
        prompt = anon.anonymize_query(query)
        ...
        reasoning = anon.deanonymize_text(llm_reasoning)

The `DataAnonymizer` itself holds no mapping at all — `session()` builds a fresh
`AnonymizationScope` and hands it over, so a token issued for one call can never
be restored into another call's output. That matters because the dashboard's
service handle is `@st.cache_resource`, which means every browser session shares
one anonymizer; before Faz 6B they also shared one mapping, and
`deanonymize_text` replaced every token it had ever issued without asking
whether that token appeared in this call's prompt.

The guarantee is structural rather than a cleanup step: the scope is a local
that goes out of reach when the `with` block ends, whether it ends normally or
by exception. There is no `finally` here because there is nothing to undo.

NOT PERSISTED. Before Faz 6B the mapping was written to `data/anon_map.json`
after every call and reloaded at construction. Measured: nothing read it back —
the round trip completes inside a single call — while the file accumulated
secrets in plain text and was never pruned. `config.init()` deletes any file
left behind by those versions.
"""

import contextlib
import re
from collections.abc import Callable, Iterator
from typing import Any, NamedTuple

# ---------------------------------------------------------------------------
# Patterns. Module-level because they are pure — no scope owns them.
# ---------------------------------------------------------------------------

#
# EVERY PATTERN IS LINEAR IN THE TEXT. Quantifiers are bounded, or a lookbehind
# lets a run be entered only at its start. A description is masked whole, before
# it is cut to 500 characters, and it can hold a pasted log or an inlined image;
# the old e-mail pattern was quadratic on such a run. tests/test_masking_kinds.py
# holds the time.

_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*")
# In lower case "bearer token" is prose, so the value must carry a digit.
_BEARER_ANY_CASE_RE = re.compile(
    r"\bbearer\s{1,5}((?=[^\s\"',;]*\d)[A-Za-z0-9\-._~+/]{8,}=*)", re.IGNORECASE
)
_BASIC_AUTH_RE = re.compile(r"\b[Bb]asic\s{1,5}((?=[^\s\"',;]*[\d=])[A-Za-z0-9+/]{12,}={0,2})")
_AUTH_HEADER_RE = re.compile(
    r"authorization[\\\"']{0,2}\s{0,5}[:=]\s{0,5}[\\\"']{0,2}(?:[a-z]{1,20}\s{1,5})?"
    r"(?!\[)((?=[^\s\"',;]*[\d=]|[^\s\"',;]{20})[^\s\"',;]{8,})",
    re.IGNORECASE,
)
_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY-----.*?(?:-----END [A-Z ]{0,30}PRIVATE KEY-----|\Z)",
    re.DOTALL,
)
# scheme://user:password@host. The whole string goes: it names the server too.
_DSN_RE = re.compile(
    r"\b[a-z][a-z0-9+.-]{0,30}://[^\s/:@]{0,200}:[^\s@]{1,200}@[^\s<>\"']+", re.IGNORECASE
)
_JWT_RE = re.compile(r"(?<![\w-])eyJ[\w-]{8,}\.[\w-]{8,}(?:\.[\w-]*)?")
_APIKEY_PREFIX_RE = re.compile(
    r"\b(?:gsk_|sk-|xox[abpr]-|gh[pousr]_|github_pat_|glpat-|ATATT|AIza)"
    r"[A-Za-z0-9\-._~+/]{10,}=*"
)
_AWS_KEY_ID_RE = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")

# A secret named by the word next to it. THREE SHAPES, by how much the separator
# proves: `=` assigns, a quoted value after `:` is JSON, and a bare `:` is also
# how a sentence goes on ("Şifre: alanı boş geliyor"), so there the value must
# carry a digit or be long. A password of letters only after a bare colon is
# therefore missed.
_SECRET_LABEL = (
    r"(?:pass(?:word|wd|phrase)|pwd|parola|[şs]ifre|secret|token|api[ _-]?key|cookie{session})"
    r"(?:si|niz|[ _-]?(?:id|key|value|hash))?\d{0,3}[\\\"']{0,2}\s{0,5}"
)
_LABEL = _SECRET_LABEL.replace("{session}", "|session")
_COLON_LABEL = _SECRET_LABEL.replace("{session}", "")
_NOT_A_SECRET = r"(?!(?:null|none|undefined|true|false|empty)\b|\[[A-Z]+_\d{3}\])"
_QUOTED = r"\\?[\"']" + _NOT_A_SECRET + r"([^\"'\n]{4,500}?)\\?[\"']"
_BARE = r"\\?[\"']?" + _NOT_A_SECRET + r"{digit}(?![\w.]{0,80}\()([^\s\"',;&]{least,})"
_ASSIGNED_SECRET_RE = re.compile(
    _LABEL + r"=(?!=)\s{0,5}(?:" + _QUOTED + "|"
    + _BARE.replace("{digit}", "").replace("least", "4") + ")",
    re.IGNORECASE,
)
_QUOTED_SECRET_RE = re.compile(_LABEL + r":\s{0,5}" + _QUOTED, re.IGNORECASE)
_COLON_SECRET_RE = re.compile(
    _COLON_LABEL + r":\s{0,5}"
    + _BARE.replace("{digit}", r"(?=[^\s\"',;&]*\d|[^\s\"',;&]{20})").replace("least", "6"),
    re.IGNORECASE,
)

_EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+\.[\w.-]+")
_IP_RE = re.compile(
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b"
)
_URL_RE = re.compile(
    r"https?://[^\s<>\"']+", re.UNICODE
)

# Numbers that carry their own proof. Digits alone say nothing — a trace id has
# them too — so each of these is masked only when its check digits hold. Measured
# on random digits: 1 % of 11-digit and 10 % of 16-digit runs pass by chance.
_IBAN_RE = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}", re.IGNORECASE)
_CARD_RE = re.compile(r"(?<![\w.])(?:[3-6]\d|2[2-7])\d{2}(?:[ -]?\d){11,12}(?!\w)")
_TCKN_RE = re.compile(r"(?<![\w.])[1-9]\d{10}(?!\w)")

_IBAN_LENGTHS = {
    code: length
    for length, codes in {
        15: "NO", 16: "BE", 18: "DK FI FO GL NL SD", 19: "MK SI", 20: "AT BA EE KZ LT LU XK",
        21: "CH HR LI LV", 22: "BG BH CR DE GB GE IE ME RS VA", 23: "AE GI IL IQ TL",
        24: "AD CZ ES MD PK RO SA SE SK TN VG", 25: "LY PT ST", 26: "IS TR",
        27: "FR GR IT MC MR SM", 28: "AL AZ BY CY DO GT HU LB PL SV", 29: "BR EG PS QA UA",
        30: "JO KW MU", 31: "MT SC", 32: "LC",
    }.items()
    for code in codes.split()
}

# Turkish numbers as they are written at home, with a leading 0 (or 0090) and
# 3-3-2-2 grouping. _PHONE_RE does not know that grouping.
_LOCAL_PHONE_RE = re.compile(
    r"(?<![\w.])"
    r"(?:"
    r"\(0[2-5]\d{2}\)[ ]?\d{3}[ .-]?\d{2}[ .-]?\d{2}"
    r"|"
    r"(?:0|0090)[ ]?\(?[2-5]\d{2}\)?[ .-]?\d{3}[ .-]?\d{2}[ .-]?\d{2}"
    r")"
    r"(?!\w)"
)
_MOBILE_RE = re.compile(r"(?<![\w.])5\d{2}[ .-]\d{3}[ .-]\d{2}[ .-]\d{2}(?!\w)")

# Phone numbers. THREE ALTERNATIVES, and the reason there is not one:
#
# The pattern this replaced was `(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?
# \d{3,4}[-.\s]?\d{2,4}\b` — three digit groups with optional separators. Every
# separator being optional is what broke it, because a run of seven or more
# digits satisfies all three groups by itself, and so does any three numbers
# with spaces between them. Measured against synthetic bug text: build numbers
# (`Build 20241105123`), trace ids (`Trace id 1234567890`), measurements
# (`Memory grew 1024 2048 4096 MB`) and quantities (`SKU 4512 8890 12`) were
# all replaced with a PHONE token, which deletes from the prompt the very
# identifier the report is about. Sixteen digits in four groups was worse than
# a miss: it matched the first twelve and left the last four sitting next to
# the token, so the output read as masked while a fragment survived.
#
# So a separator is now mandatory, and a bare space is not enough on its own —
# a space-separated triple is a measurement far more often than a phone number.
# What remains is the three shapes that carry their own evidence:
#
#   A  an explicit `+` country prefix       +90 532 111 2233, +1-800-555-0199
#   B  a parenthesised area code            (555) 123-4567
#   C  `-` or `.` between every group       555-123-4567, 020-7946-0958
#
# B and C end in a 3-4 digit group. That last constraint is what separates a
# phone number from a numeric order reference such as `100-2003-77`, whose
# final group is two digits. It is a heuristic, not a proof: shape alone cannot
# always tell an order code from a phone number, and a 3-4-4 order code still
# matches. See docs/KNOWN-DEBT.md.
#
# The lookaround keeps a match from starting inside a longer number or after a
# version dot (`2.10.3.4567`), and from stopping in the middle of one.
_PHONE_RE = re.compile(
    r"(?<![\d.])"
    r"(?:"
    r"\+\d{1,3}[-.\s]?(?:\(?\d{1,4}\)?[-.\s]?){1,4}\d{2,4}"
    r"|"
    r"\(\d{2,4}\)[-.\s]?\d{3,4}[-.]?\d{3,4}"
    r"|"
    r"\d{2,4}[-.]\d{3,4}[-.]\d{3,4}"
    r")"
    r"(?!\d)"
)


def _marked(match: re.Match[str]) -> tuple[int, int] | None:
    """The span a pattern points at: its one filled group, or all of it."""
    return match.span(match.lastindex or 0)


def _iban(match: re.Match[str]) -> tuple[int, int] | None:
    """The IBAN at the start of the match, if its length and check digits hold.

    The pattern reads on into the words that follow ("... 26 VE TUTAR"), so the
    country's own length decides where the number ends.
    """
    text = match.group()
    length = _IBAN_LENGTHS.get(text[:2].upper())
    places = [i for i, char in enumerate(text) if char != " "]
    if length is None or len(places) < length:
        return None
    end = places[length - 1] + 1
    compact = text[:end].replace(" ", "").upper()
    number = "".join(str(int(char, 36)) for char in compact[4:] + compact[:4])
    if int(number) % 97 != 1:
        return None
    return match.start(), match.start() + end


def _card(match: re.Match[str]) -> tuple[int, int] | None:
    """A payment card number: the Luhn sum decides."""
    digits = [int(char) for char in match.group() if char.isdecimal()][::-1]
    total = sum(digits[::2]) + sum(sum(divmod(2 * digit, 10)) for digit in digits[1::2])
    return match.span() if total % 10 == 0 else None


def _tckn(match: re.Match[str]) -> tuple[int, int] | None:
    """A Turkish identity number: its last two digits check the first nine."""
    digits = [int(char) for char in match.group()]
    tenth = (sum(digits[0:9:2]) * 7 - sum(digits[1:8:2])) % 10
    valid = digits[9] == tenth and digits[10] == sum(digits[:10]) % 10
    return match.span() if valid else None


class _Rule(NamedTuple):
    category: str
    pattern: re.Pattern[str]
    #: What to mask in a match, or None to leave it alone.
    span: Callable[[re.Match[str]], tuple[int, int] | None] = _marked


# IN THIS ORDER, each rule on what the ones before it left:
#   - secrets before URLs and e-mails, which match inside a connection string;
#   - IBAN before card before the phones, because the shorter number is found
#     inside the longer one and a fragment would stay beside the token;
#   - IPv4 before the phones, so that an address is never read as a number run;
#   - a mobile without its 0 last, or "+90" would stay beside the token.
_RULES = (
    _Rule("SECRET", _PRIVATE_KEY_RE),
    _Rule("SECRET", _DSN_RE),
    _Rule("TOKEN", _BEARER_RE),
    _Rule("TOKEN", _BEARER_ANY_CASE_RE),
    _Rule("TOKEN", _BASIC_AUTH_RE),
    _Rule("TOKEN", _JWT_RE),
    _Rule("APIKEY", _APIKEY_PREFIX_RE),
    _Rule("APIKEY", _AWS_KEY_ID_RE),
    _Rule("SECRET", _AUTH_HEADER_RE),
    _Rule("SECRET", _ASSIGNED_SECRET_RE),
    _Rule("SECRET", _QUOTED_SECRET_RE),
    _Rule("SECRET", _COLON_SECRET_RE),
    _Rule("URL", _URL_RE),
    _Rule("EMAIL", _EMAIL_RE),
    _Rule("IP", _IP_RE),
    _Rule("IBAN", _IBAN_RE, _iban),
    _Rule("CARD", _CARD_RE, _card),
    _Rule("TCKN", _TCKN_RE, _tckn),
    _Rule("PHONE", _LOCAL_PHONE_RE),
    _Rule("PHONE", _PHONE_RE),
    _Rule("PHONE", _MOBILE_RE),
)


class AnonymizationScope:
    """The reversible mapping for ONE analysis call.

    Obtained from `DataAnonymizer.session()`, never constructed by callers.

    Deliberately has no `session()` of its own, so a nested scope is impossible
    rather than merely undefined: `with anon.session() as inner` inside a scope
    raises AttributeError at the point of misuse. Pinning a behaviour for
    nesting would mean choosing whether the inner scope inherits the outer
    mapping, and neither answer has a caller asking for it — the analysis path
    opens exactly one scope, under `_llm_lock`.
    """

    def __init__(self) -> None:
        self._forward: dict[str, str] = {}   # original → token
        self._reverse: dict[str, str] = {}   # token → original
        self._counters: dict[str, int] = {
            # PERSON has no pattern behind it. Kept because it is the honest
            # record of a category this project claims nothing about; removing
            # the counter would not add a name recogniser, it would only hide
            # that there is none.
            "PERSON": 0,
            "EMAIL": 0,
            "IP": 0,
            "URL": 0,
            "PHONE": 0,
            "TOKEN": 0,
            "APIKEY": 0,
            "SECRET": 0,
            "IBAN": 0,
            "CARD": 0,
            "TCKN": 0,
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def anonymize_bugs(self, bugs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Anonymize a list of bug dictionaries. Returns new list (original unchanged)."""
        anonymized = []
        for bug in bugs:
            anon_bug = {}
            for key, value in bug.items():
                if isinstance(value, str):
                    anon_bug[key] = self._anonymize_string(value)
                elif isinstance(value, list):
                    anon_bug[key] = [
                        self._anonymize_string(item) if isinstance(item, str) else item
                        for item in value
                    ]
                elif isinstance(value, dict):
                    anon_bug[key] = {
                        k: self._anonymize_string(v) if isinstance(v, str) else v
                        for k, v in value.items()
                    }
                else:
                    anon_bug[key] = value
            anonymized.append(anon_bug)

        return anonymized

    def anonymize_query(self, text: str) -> str:
        """Anonymize a single text string (e.g., user query)."""
        return self._anonymize_string(text)

    def deanonymize_text(self, text: str) -> str:
        """Restore original values for tokens THIS scope issued.

        A token this scope never issued is left exactly as it is. That is the
        common case for LLM output, which can echo a token-shaped string on its
        own; corrupting the reasoning text would be worse than showing an
        unresolved token, and the reasoning is what the user reads.
        """
        # Newest first: a URL masked after the secret inside it holds that
        # secret's token, so the URL has to come back before the secret does.
        result = text
        for token, original in reversed(self._reverse.items()):
            result = result.replace(token, original)
        return result

    # ------------------------------------------------------------------
    # Internal methods
    # ------------------------------------------------------------------

    def _anonymize_string(self, text: str) -> str:
        """Apply every rule to a string, in the order _RULES gives."""
        for rule in _RULES:
            def mask(match: re.Match[str], rule: _Rule = rule) -> str:
                span = rule.span(match)
                if span is None:
                    return match.group()
                start, end = span[0] - match.start(), span[1] - match.start()
                whole = match.group()
                token = self._get_token(whole[start:end], rule.category)
                return whole[:start] + token + whole[end:]

            text = rule.pattern.sub(mask, text)
        return text

    def _get_token(self, original: str, category: str) -> str:
        """Return existing token or create a new one for the given value."""
        if original in self._forward:
            return self._forward[original]

        self._counters[category] += 1
        token = f"[{category}_{self._counters[category]:03d}]"

        self._forward[original] = token
        self._reverse[token] = original
        return token


class DataAnonymizer:
    """Hands out one-call anonymization scopes. Holds no mapping itself.

    Long-lived and shared: `AnalysisService` builds one, and under the dashboard
    that service lives behind `@st.cache_resource` for the whole process. Since
    nothing is stored here, sharing it is harmless by construction rather than
    by discipline.
    """

    @contextlib.contextmanager
    def session(self) -> Iterator[AnonymizationScope]:
        """Open a mapping scope for exactly one analysis call."""
        yield AnonymizationScope()
