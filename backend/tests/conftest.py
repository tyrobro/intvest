import pytest

from app import symbols


@pytest.fixture(autouse=True)
def no_symbol_list(monkeypatch):
    """Tests must not download NSE's list. None means the list is unknown."""
    monkeypatch.setattr(symbols, "listed_symbols", lambda: None)
    monkeypatch.setattr(symbols, "etf_symbols", lambda: symbols.BUILTIN_ETFS)