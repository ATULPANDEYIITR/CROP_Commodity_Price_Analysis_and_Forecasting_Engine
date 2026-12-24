from streamlit.testing.v1 import AppTest


def test_dashboard_renders_without_streamlit_exceptions() -> None:
    app = AppTest.from_file("app.py", default_timeout=30).run()
    assert not app.exception
    assert len(app.selectbox) >= 4
    assert len(app.metric) >= 4
