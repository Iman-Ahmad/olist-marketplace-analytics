"""Open every dashboard section and check it renders without an exception."""
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
MARTS = Path(__file__).resolve().parents[1] / "data" / "marts" / "mart_kpis.parquet"

pytest.importorskip("streamlit")
pytestmark = pytest.mark.skipif(not MARTS.exists(), reason="run the pipeline first")

SECTIONS = ["Overview", "Categories", "Delivery and reviews", "Sellers", "Inventory planning", "Data and method"]


@pytest.mark.parametrize("section", SECTIONS)
def test_section_renders(section):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP), default_timeout=60).run()
    at.sidebar.radio[0].set_value(section).run()
    assert not at.exception, [e.value for e in at.exception]
