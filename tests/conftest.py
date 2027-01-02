import pytest


@pytest.fixture(autouse=True)
def _no_defenses_by_default(monkeypatch):
    monkeypatch.setenv("FINMCP_DEFENSES", "none")