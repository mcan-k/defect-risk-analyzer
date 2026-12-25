"""
Colors and styling for the dashboard.

The CSS below used to run at import time in dashboard.py. It is a function now
because a Streamlit page has to call st.set_page_config before anything else
renders, and an import-time st.markdown would make that impossible for any
module that imports this one.

Nothing here moved to .streamlit/config.toml: streamlit 1.41.1 exposes exactly
six [theme] options (base, primaryColor, backgroundColor,
secondaryBackgroundColor, textColor, font) and none of these rules is
expressible as one of them. They hide elements, set geometry, or set
per-element alpha text colors. config.toml pins the dark base these rgba
overlays assume; the rules themselves stay here.
"""

import streamlit as st

from defect_risk_analyzer.ui.i18n import t

#: Risk level → colour. Keyed by the value core/scoring.py::get_risk_level()
#: returns, in English, and that stays true in every language. Faz 5C
#: translates how a level is SPELLED on screen, never what it IS: the value
#: travels through BlindSpotReport, the API responses and tests/data/ untouched.
RISK_COLORS = {
    "CRITICAL": "#DC2626",
    "HIGH": "#F97316",
    "MEDIUM": "#EAB308",
    "LOW": "#22C55E",
}

#: Pattern severity → colour. The same scale, in the detector's lower-case keys.
SEVERITY_COLORS = {level.lower(): colour for level, colour in RISK_COLORS.items()}

#: Every other series: modules, weeks. No red, orange, yellow or green, so that
#: a colour from the risk scale always means risk. The eight stay apart for
#: colour-blind readers too, in any pair; measured in docs/KNOWN-DEBT.md,
#: "Faz 7a: grafik renkleri".
CHART_COLORS = [
    "#A864FD", "#4DF9E5", "#FB5ABE", "#4F5CD1",
    "#4FA8F4", "#A923AA", "#CFB2D7", "#477F83",
]

#: Open and closed bugs. An open bug is not a risk level, so neither is this.
STATUS_COLORS = {"open": "#4FA8F4", "closed": "#477F83"}


def risk_level_label(level: str) -> str:
    """How a risk level is spelled on screen, in the active language.

    Takes the English value — "CRITICAL", "HIGH", "MEDIUM", "LOW" — and returns
    the wording for it. An unrecognised level is passed through unchanged rather
    than raising: it is data from outside, and a stored analysis result carrying
    something unexpected should still render.
    """
    key = f"risk.level.{level.lower()}"
    return t(key) if level in RISK_COLORS else level


def risk_color_map() -> dict[str, str]:
    """Plotly legend labels → colours, DERIVED from the English keys.

    Plotly matches a legend entry by the value in the column it colours by, so
    a translated legend needs a map whose keys are the translated labels. The
    direction matters and is what test_risk_level_colours_survive_translation
    pins: the colour is looked up by the English level and the label is
    computed from it, never the other way round. Nothing anywhere resolves a
    colour by reading text off the screen.
    """
    return {risk_level_label(level): colour for level, colour in RISK_COLORS.items()}


def inject_css() -> None:
    """Apply the custom stylesheet. Call once, after st.set_page_config."""
    st.markdown("""<style>
    /* Hide Streamlit default elements */
    [data-testid="stStatusWidget"],
    div[data-testid="stDecoration"],
    .stDeployButton,
    #stDecoration,
    iframe[title="streamlit_status_widget"] {
        display: none !important;
    }
    .stApp [data-testid="stHeader"] {
        background: transparent !important;
    }

    /* Metric cards — subtle border, consistent padding */
    [data-testid="stMetric"] {
        background: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 8px;
        padding: 12px 16px;
    }
    [data-testid="stMetric"] label {
        color: rgba(255, 255, 255, 0.6) !important;
        font-size: 0.85rem !important;
    }
    [data-testid="stMetric"] [data-testid="stMetricValue"] {
        font-size: 1.8rem !important;
        font-weight: 600 !important;
    }

    /* Sidebar — subtle separator, clean look */
    [data-testid="stSidebar"] {
        border-right: 1px solid rgba(255, 255, 255, 0.06);
    }
    [data-testid="stSidebar"] .stRadio label {
        border-radius: 6px;
        padding: 6px 10px;
        margin: 1px 0;
        transition: background-color 0.15s ease;
    }
    [data-testid="stSidebar"] .stRadio label:hover {
        background-color: rgba(255, 255, 255, 0.05);
    }

    /* Expander cards — consistent border */
    [data-testid="stExpander"] {
        border: 1px solid rgba(255, 255, 255, 0.08) !important;
        border-radius: 8px !important;
    }

    /* Buttons — consistent style */
    .stButton > button {
        border-radius: 6px;
        font-weight: 500;
        transition: all 0.15s ease;
    }
    .stButton > button:hover {
        transform: translateY(-1px);
    }

    /* DataFrames — cleaner table look */
    [data-testid="stDataFrame"] {
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 8px;
    }

    /* Alerts/info boxes — softer look */
    .stAlert {
        border-radius: 8px !important;
    }

    /* Divider line */
    hr {
        border-color: rgba(255, 255, 255, 0.06) !important;
    }

    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 6px 6px 0 0;
        padding: 8px 16px;
    }

    /* Toggle switch */
    [data-testid="stToggle"] label span {
        font-weight: 400 !important;
    }

    /* Text input — consistent border */
    .stTextInput > div > div {
        border-radius: 6px !important;
    }

    /* Consistent page title sizing */
    .main h1 {
        font-size: 2rem !important;
        font-weight: 600 !important;
        margin-bottom: 0.5rem !important;
    }
    .main h2 {
        font-size: 1.4rem !important;
        font-weight: 500 !important;
        color: rgba(255, 255, 255, 0.85) !important;
    }

    /* Caption text — muted */
    .main .stCaption {
        color: rgba(255, 255, 255, 0.45) !important;
    }
</style>""", unsafe_allow_html=True)


def apply_chart_theme(fig, height: int = 400) -> None:
    """Apply consistent dark theme to a Plotly figure."""
    fig.update_layout(
        height=height,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        title_text="",
        showlegend=True,
        font=dict(color="rgba(255,255,255,0.7)", size=12),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            bordercolor="rgba(255,255,255,0.1)",
            font=dict(color="rgba(255,255,255,0.65)", size=11),
        ),
        xaxis=dict(
            gridcolor="rgba(255,255,255,0.06)",
            zerolinecolor="rgba(255,255,255,0.06)",
        ),
        yaxis=dict(
            gridcolor="rgba(255,255,255,0.06)",
            zerolinecolor="rgba(255,255,255,0.06)",
        ),
        margin=dict(l=40, r=20, t=20, b=40),
    )
