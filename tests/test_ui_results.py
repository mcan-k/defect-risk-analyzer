"""`ui.results.display_analysis_result()` — what one analysis result looks like.

PINS TODAY'S BEHAVIOUR, it does not design a new one. The function renders
the live analysis, every bulk result and the webhook history (ui/pages/
analiz.py), and until 6E-2 PR16 nothing asserted what it drew: PR13's page
tests ran it only on the way to their warning and checked that one reasoning
line was on screen (KNOWN-DEBT, "6E keşfinde bulunan küçük test boşlukları").
Each test below fixes one part of the current output — order, column, colour,
label, footer, which call may carry HTML — so a change to any of them is a
decision someone makes, not a side effect.

`st` is replaced in the module under test, not in streamlit itself, so the
recorded calls are exactly the ones the function made (same pattern as
tests/test_ui_service_call.py). Every call is recorded together with the
column it was made in. The language is pinned to Turkish and the expected
text comes from `t()`, so a wrong key fails here while a reworded sentence
does not. The colours are written out literally rather than read from
`theme.RISK_COLORS`: reading them from the module under test would make the
assertion circular.

NOT PINNED HERE, on purpose: what happens when a stored result carries a
field of the wrong type (an `analyzed_at` that is not a string, a module list
that is a string). That is the field-type row of 6E-2 PR15 in
docs/KNOWN-DEBT.md, and a test asserting today's output would turn it into a
contract. An unknown level's plain spelling is pinned, because
`risk_level_label`'s docstring states the pass-through as deliberate.

ONE DEFECT IS RECORDED, not fixed (K-E3): a score or an unknown level read
from an edited results file reaches the header's raw HTML unescaped. See the
xfail(strict) test at the end and KNOWN-DEBT, "risk_level_label tanınmayan
seviyeyi ham HTML'e geçiriyor".
"""

import pytest

from defect_risk_analyzer.ui import i18n
from defect_risk_analyzer.ui import results as ui_results
from defect_risk_analyzer.ui.i18n import t

# theme.RISK_COLORS, written out. See the module docstring for why.
LEVEL_COLOURS = {
    "CRITICAL": "#DC2626",
    "HIGH": "#F97316",
    "MEDIUM": "#EAB308",
    "LOW": "#22C55E",
}
UNKNOWN_COLOUR = "#666"


def _full_result() -> dict:
    """A fresh dict per call: a shared one would let a test that changes it hide the change."""
    return {
        "bug_key": "AP-101",
        "risk_level": "HIGH",
        "risk_score": 72,
        "reasoning": "Ödeme modülünde aynı hata üç kez görüldü.",
        "affected_modules": ["Payment", "Checkout"],
        "test_scenarios": ["Kartla ödeme", "İade akışı"],
        "recommended_actions": ["Regresyon testini genişlet", "Ödeme loglarını incele"],
        "source": "groq",
        "analyzed_at": "2026-12-22T10:11:12.345678+00:00",
    }


class _Screen:
    """Records st.markdown / st.columns / st.caption with the active column."""

    def __init__(self):
        self.calls: list[tuple] = []
        self.where = "page"

    def markdown(self, body, unsafe_allow_html=False):
        self.calls.append((self.where, "markdown", body, unsafe_allow_html))

    def caption(self, body):
        self.calls.append((self.where, "caption", body))

    def columns(self, spec):
        self.calls.append((self.where, "columns", spec))
        return [_Column(self, f"col{i}") for i in range(1, spec + 1)]


class _Column:
    def __init__(self, screen, name):
        self.screen, self.name = screen, name

    def __enter__(self):
        self.outer, self.screen.where = self.screen.where, self.name
        return self

    def __exit__(self, *exc):
        self.screen.where = self.outer
        return False


@pytest.fixture
def screen(monkeypatch):
    fake = _Screen()
    monkeypatch.setattr(ui_results, "st", fake)
    monkeypatch.setattr(i18n, "_active", "tr")
    return fake


def _header(score, colour, label):
    return (
        f"### {t('result.risk_score')}: "
        f"<span style='color:{colour}; font-size:1.5em;'>{score}</span> "
        f"<span style='background-color:{colour}; color:white; padding:2px 10px; "
        f"border-radius:4px;'>{label}</span>"
    )


def test_a_full_result_is_drawn_in_this_order_and_in_these_columns(screen):
    ui_results.display_analysis_result(_full_result())

    assert screen.calls == [
        ("page", "markdown", _header(72, "#F97316", t("risk.level.high")), True),
        ("page", "markdown", t("result.reasoning"), False),
        ("page", "markdown", "Ödeme modülünde aynı hata üç kez görüldü.", False),
        ("page", "columns", 2),
        ("col1", "markdown", t("result.affected_modules"), False),
        ("col1", "markdown", "- Payment", False),
        ("col1", "markdown", "- Checkout", False),
        ("col1", "markdown", t("result.test_scenarios"), False),
        ("col1", "markdown", "- Kartla ödeme", False),
        ("col1", "markdown", "- İade akışı", False),
        ("col2", "markdown", t("result.recommended_actions"), False),
        ("col2", "markdown", "- Regresyon testini genişlet", False),
        ("col2", "markdown", "- Ödeme loglarını incele", False),
        ("page", "caption", t("result.footer", source="groq", date="2026-12-22T10:11:12")),
    ]


@pytest.mark.parametrize("level", ["CRITICAL", "HIGH", "MEDIUM", "LOW"])
def test_the_header_colour_and_label_follow_the_level(screen, level):
    ui_results.display_analysis_result({"risk_level": level, "risk_score": 40})

    expected = _header(40, LEVEL_COLOURS[level], t(f"risk.level.{level.lower()}"))
    assert screen.calls[0] == ("page", "markdown", expected, True)


def test_an_unknown_level_is_grey_and_keeps_its_own_spelling(screen):
    """Deliberate pass-through (theme.risk_level_label's docstring).

    A plain word only. That the same value reaches HTML unescaped is the
    KNOWN-DEBT row "risk_level_label tanınmayan seviyeyi ham HTML'e
    geçiriyor" (v1.1 or its trigger), not a contract this test sets.
    """
    ui_results.display_analysis_result({"risk_level": "UNRATED", "risk_score": 5})

    assert screen.calls[0] == ("page", "markdown", _header(5, UNKNOWN_COLOUR, "UNRATED"), True)


def test_a_result_with_no_fields_falls_back_to_low_zero_and_question_marks(screen):
    ui_results.display_analysis_result({})

    assert screen.calls == [
        ("page", "markdown", _header(0, "#22C55E", t("risk.level.low")), True),
        ("page", "columns", 2),
        ("page", "caption", t("result.footer", source="?", date="?")),
    ]


def test_empty_reasoning_and_empty_lists_draw_no_headings(screen):
    """Present but empty is the same as absent; the two columns are still made."""
    ui_results.display_analysis_result(
        {
            "risk_level": "MEDIUM",
            "risk_score": 50,
            "reasoning": "",
            "affected_modules": [],
            "test_scenarios": [],
            "recommended_actions": [],
            "source": "openai",
            "analyzed_at": "2026-12-22T00:00:00",
        }
    )

    assert screen.calls == [
        ("page", "markdown", _header(50, "#EAB308", t("risk.level.medium")), True),
        ("page", "columns", 2),
        ("page", "caption", t("result.footer", source="openai", date="2026-12-22T00:00:00")),
    ]


@pytest.mark.parametrize(
    ("field", "heading", "column"),
    [
        ("affected_modules", "result.affected_modules", "col1"),
        ("test_scenarios", "result.test_scenarios", "col1"),
        ("recommended_actions", "result.recommended_actions", "col2"),
    ],
)
def test_each_list_is_drawn_on_its_own_under_its_heading(screen, field, heading, column):
    ui_results.display_analysis_result({field: ["yalnız bu"]})

    body = [c for c in screen.calls if c[1] == "markdown"][1:]
    assert body == [
        (column, "markdown", t(heading), False),
        (column, "markdown", "- yalnız bu", False),
    ]


@pytest.mark.parametrize(
    ("analyzed_at", "shown"),
    [
        ("2026-12-22T10:11:12.345678+00:00", "2026-12-22T10:11:12"),
        ("2026-12-22", "2026-12-22"),
    ],
)
def test_the_footer_cuts_the_timestamp_to_whole_seconds(screen, analyzed_at, shown):
    ui_results.display_analysis_result({"source": "groq", "analyzed_at": analyzed_at})

    assert screen.calls[-1] == ("page", "caption", t("result.footer", source="groq", date=shown))


def test_only_the_header_may_carry_html(screen):
    """The LLM's text goes through plain markdown, never unsafe_allow_html.

    The header is the one call with unsafe_allow_html=True, and it is built
    from a catalog string, a colour constant, the score and the level label
    (tests/test_html_escaping.py lists why each is allowed). Reasoning and the
    three lists come from the model; drawing them with HTML enabled would put
    model output into the page as markup. The markdown-link surface they do
    have is its own KNOWN-DEBT row.
    """
    ui_results.display_analysis_result(
        {
            "reasoning": "<b>gerekçe</b>",
            "affected_modules": ["<i>modül</i>"],
            "test_scenarios": ["<u>senaryo</u>"],
            "recommended_actions": ["<s>aksiyon</s>"],
        }
    )

    markdown = [c for c in screen.calls if c[1] == "markdown"]
    assert [c[3] for c in markdown] == [True] + [False] * (len(markdown) - 1)
    assert ("page", "markdown", "<b>gerekçe</b>", False) in markdown


def test_headings_and_level_follow_the_active_language(screen, monkeypatch):
    monkeypatch.setattr(i18n, "_active", "en")

    ui_results.display_analysis_result(_full_result())

    assert screen.calls[0][2].startswith("### Risk Score: ")
    assert screen.calls[0][2].endswith(">HIGH</span>")
    assert screen.calls[1] == ("page", "markdown", "**Analysis:**", False)
    assert screen.calls[-1] == ("page", "caption", "Source: groq | Date: 2026-12-22T10:11:12")


def test_the_result_is_left_as_it_was(screen):
    result = _full_result()

    ui_results.display_analysis_result(result)

    assert result == _full_result()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "KNOWN-DEBT, \"risk_level_label tanınmayan seviyeyi ham HTML'e geçiriyor\": "
        "the header interpolates risk_score and an unknown risk_level unescaped"
    ),
)
@pytest.mark.parametrize("field", ["risk_score", "risk_level"])
def test_markup_in_a_stored_score_or_level_does_not_reach_the_page_as_html(screen, field):
    """Measured in 6E-2 PR16; reachable only by editing a results file by hand.

    The service computes both values itself, so neither an LLM answer nor a
    request body can set them (measured on /analyze, /analyze/bulk and
    /webhook/jira). Design-neutral: escaping, dropping or refusing the value
    all satisfy it, only the raw tag in an HTML-enabled call does not.
    """
    ui_results.display_analysis_result({"risk_score": 5, "risk_level": "LOW", field: "<b>x</b>"})

    html_bodies = [c[2] for c in screen.calls if c[1] == "markdown" and c[3]]
    assert not any("<b>x</b>" in body for body in html_bodies)
