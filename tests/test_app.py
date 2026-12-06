"""Exercise the shipped catalogue through the actual Streamlit user journeys.

One AppTest instance reuses the expensive cached catalogue and recommendation
index. Each test selects its page and relevant inputs explicitly.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def app():
    assert (ROOT / "data" / "movies.parquet").is_file(), "The shipped movie catalogue is required."
    return AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=120).run()


def assert_healthy(app) -> None:
    assert not app.exception, [error.message for error in app.exception]


def rendered_cards(app) -> list[str]:
    return [element.value for element in app.markdown if '<article class="cm-movie">' in element.value]


def comparison_count(app) -> int:
    for element in app.markdown:
        match = re.search(r"<strong>([\d,]+)</strong><span>Movies in this comparison</span>", element.value)
        if match:
            return int(match.group(1).replace(",", ""))
    raise AssertionError("The comparison page did not render its eligible movie count.")


def assert_svg_scatter(chart) -> None:
    """The shipped browser may have no WebGL context; inspect actual Plotly traces."""
    traces = json.loads(chart.proto.spec)["data"]
    assert traces, "Expected a populated scatter plot."
    assert all(trace.get("type") == "scatter" for trace in traces), "Scatter plots must use SVG, not scattergl/WebGL."


def test_discovery_load_real_search_and_empty_results(app):
    assert_healthy(app)
    app.radio(key="page").set_value("Discover").run()
    assert_healthy(app)
    assert len(rendered_cards(app)) == 12

    app.text_input(key="discover_search").set_value("Inception").run()
    assert_healthy(app)
    cards = rendered_cards(app)
    assert cards, "A known catalogue title should be discoverable."
    assert any(">Inception</div>" in card for card in cards)

    app.text_input(key="discover_search").set_value("no-such-movie-zz991172").run()
    assert_healthy(app)
    assert not rendered_cards(app)
    assert any("No films found this time" in element.value for element in app.markdown)
    app.text_input(key="discover_search").set_value("").run()


def test_movie_details_navigate_to_real_recommendations(app):
    app.radio(key="page").set_value("Discover").run()
    app.text_input(key="discover_search").set_value("Inception").run()
    [button for button in app.button if button.label == "Explore movie ↗"][0].click().run()
    assert_healthy(app)
    [button for button in app.button if button.label == "Find similar movies →"][0].click().run(timeout=120)
    assert_healthy(app)
    assert app.radio(key="page").value == "Similar Movies"
    cards = rendered_cards(app)
    assert len(cards) == 8
    assert all('class="cm-reason"' in card for card in cards)
    assert not any(">Inception</div>" in card for card in cards), "The starting movie must not recommend itself."


def test_rating_vote_threshold_changes_eligible_collection(app):
    app.radio(key="page").set_value("Ratings Comparison").run()
    app.select_slider(key="compare_votes").set_value(50).run()
    assert_healthy(app)
    lower_threshold_count = comparison_count(app)
    assert lower_threshold_count > 0
    assert len(app.get("plotly_chart")) == 2
    assert_svg_scatter(app.get("plotly_chart")[0])

    app.select_slider(key="compare_votes").set_value(1000).run()
    assert_healthy(app)
    higher_threshold_count = comparison_count(app)
    assert 0 < higher_threshold_count < lower_threshold_count


def test_insights_render_against_the_real_catalogue(app):
    app.radio(key="page").set_value("Insights").run()
    assert_healthy(app)
    assert len(app.get("plotly_chart")) == 5
    assert_svg_scatter(app.get("plotly_chart")[-1])
    assert any("Cinema through the years" in heading.value for heading in app.subheader)
