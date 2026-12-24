from pathlib import Path

from streamlit.testing.v1 import AppTest



ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_renders_without_streamlit_exceptions() -> None:
    app = AppTest.from_file(ROOT / "app.py", default_timeout=30).run()
    assert not app.exception
    assert len(app.selectbox) >= 4
    assert len(app.metric) >= 4


def test_decision_lab_page_renders_without_streamlit_exceptions() -> None:
    app = AppTest.from_file(ROOT / "app.py", default_timeout=30).run()
    app.switch_page("pages/1_Advanced_Decision_Lab.py").run()
    assert not app.exception
    assert len(app.selectbox) >= 4
