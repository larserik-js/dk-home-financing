from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).parents[1] / "streamlit_app.py"


def test_app_runs_without_errors_and_shows_the_plot() -> None:
    at = AppTest.from_file(str(APP_PATH)).run()
    assert not at.exception
    assert not at.error
    assert at.title[0].value == "Danish home financing"
    # st.pyplot renders the figure as an image.
    assert len(at.get("image")) == 1
