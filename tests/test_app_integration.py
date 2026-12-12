"""
test_app_integration.py — End-to-End Streamlit AppTest Verification (Module 5)

Programmatically renders the main Overview page and all 5 subpages using
streamlit.testing.v1.AppTest and asserts zero uncaught exceptions.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

APP_PAGES = [
    PROJECT_ROOT / "app.py",
    PROJECT_ROOT / "pages" / "01_Rainfall_Intelligence.py",
    PROJECT_ROOT / "pages" / "02_Cyclone_Hurricane_Explorer.py",
    PROJECT_ROOT / "pages" / "03_Infrastructure_Explorer.py",
    PROJECT_ROOT / "pages" / "04_Cascade_Simulator.py",
    PROJECT_ROOT / "pages" / "05_Methodology_Limitations.py",
]


@pytest.mark.parametrize("page_path", APP_PAGES, ids=[p.name for p in APP_PAGES])
def test_streamlit_page_renders_without_exception(page_path: Path):
    assert page_path.exists(), f"Missing page: {page_path}"
    at = AppTest.from_file(str(page_path), default_timeout=30)
    at.run()
    assert not at.exception, f"Uncaught exception on {page_path.name}: {at.exception}"
