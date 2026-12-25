"""
A colour from the risk scale means risk, everywhere (user decision, 2026-12-25).

The pie, the weekly lines and the open/closed bars used the same green, orange
and yellow as the risk levels, so a module drawn in green looked safe. This file
holds the palette and the source; what the charts really draw is held by
test_dashboard_values.py.
"""

import ast
import re
from itertools import combinations
from pathlib import Path

import pytest

from defect_risk_analyzer.ui import theme

UI = Path(theme.__file__).parent
RISK = {"CRITICAL": "#DC2626", "HIGH": "#F97316", "MEDIUM": "#EAB308", "LOW": "#22C55E"}
OTHERS = [*theme.CHART_COLORS, *theme.STATUS_COLORS.values()]
# Streamlit's dark background, read from a screenshot.
BACKGROUND = "#171614"
# OKLab distance x 100. Below about 15 two marks are easy to mix up.
FAR_APART = 15


def _linear(colour: str) -> list[float]:
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def _oklab(colour: str) -> tuple[float, float, float]:
    r, g, b = _linear(colour)
    long = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    medium = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    short = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (
        0.2104542553 * long + 0.7936177850 * medium - 0.0040720468 * short,
        1.9779984951 * long - 2.4285922050 * medium + 0.4505937099 * short,
        0.0259040371 * long + 0.7827717662 * medium - 0.8086757660 * short,
    )


def _distance(one: str, other: str) -> float:
    pairs = zip(_oklab(one), _oklab(other), strict=True)
    return 100 * sum((a - b) ** 2 for a, b in pairs) ** 0.5


def _contrast(one: str, other: str) -> float:
    def luminance(colour: str) -> float:
        r, g, b = _linear(colour)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    dark, light = sorted((luminance(one), luminance(other)))
    return (light + 0.05) / (dark + 0.05)


def test_the_distance_and_the_contrast_are_computed_right():
    """Black and white are 100 apart and 21:1; without this a zero passes."""
    assert _distance("#000000", "#FFFFFF") == pytest.approx(100, abs=0.1)
    assert _contrast("#000000", "#FFFFFF") == pytest.approx(21)


def test_the_risk_scale_has_one_source():
    assert theme.RISK_COLORS == RISK
    assert theme.SEVERITY_COLORS == {level.lower(): colour for level, colour in RISK.items()}


@pytest.mark.parametrize("colour", OTHERS)
def test_no_other_colour_looks_like_a_risk_level(colour):
    nearest = min(RISK.values(), key=lambda risk: _distance(colour, risk))
    assert _distance(colour, nearest) >= FAR_APART, f"{colour} is close to {nearest}"


@pytest.mark.parametrize("palette", [theme.CHART_COLORS, [*theme.STATUS_COLORS.values()]])
def test_the_colours_of_one_chart_are_apart_and_visible(palette):
    close = [pair for pair in combinations(palette, 2) if _distance(*pair) < FAR_APART]
    assert close == []
    assert [colour for colour in palette if _contrast(colour, BACKGROUND) < 3] == []


def test_the_risk_colours_are_written_once_in_the_ui():
    """A copy in a page is how the severity colours came to live in two places."""
    written = [
        (path.name, found.upper())
        for path in sorted(UI.rglob("*.py"))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        for found in re.findall(r"#[0-9A-Fa-f]{6}\b", node.value)
        if found.upper() in RISK.values()
    ]
    assert written == [("theme.py", colour) for colour in RISK.values()]
