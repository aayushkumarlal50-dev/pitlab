from streamlit.testing.v1 import AppTest
from pitlab import ROOT


def test_app_navigation():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
    assert not app.exception
    app.selectbox[0].set_value("IDW").run()
    assert not app.exception
    for page in app.radio[0].options[1:]:
        app.radio[0].set_value(page).run()
        assert not app.exception
        assert len(app.get("plotly_chart")) >= 1
    old = app.metric[0].value
    next(n for n in app.number_input if n.label.startswith("Copper")).set_value(4000.0)
    app.button[0].click().run()
    assert not app.exception and app.metric[0].value != old
