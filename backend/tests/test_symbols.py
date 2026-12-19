import pytest

from app import symbols

NSE_FILE = (
    "SYMBOL,NAME OF COMPANY, SERIES, DATE OF LISTING, PAID UP VALUE, MARKET LOT\n"
    "RELIANCE,Reliance Industries Limited,EQ,29-Nov-95,10,1\n"
    "BAJAJ-AUTO,Bajaj Auto Limited,EQ,01-Jan-00,10,1\n"
)


def test_parse_handles_stray_spaces_in_nse_headers():
    assert symbols.parse(NSE_FILE) == {"RELIANCE", "BAJAJ-AUTO"}


def test_unknown_symbol_gets_a_suggestion(monkeypatch):
    monkeypatch.setattr(symbols, "listed_symbols", lambda: {"RELIANCE", "TCS"})
    symbols.check_symbol("RELIANCE")
    with pytest.raises(ValueError, match="Did you mean RELIANCE"):
        symbols.check_symbol("RELAINCE")
    with pytest.raises(ValueError, match="not an NSE-listed symbol"):
        symbols.check_symbol("ZZZZZZ")


def test_check_is_skipped_when_the_list_is_unavailable():
    symbols.check_symbol("ANYTHING")  # listed_symbols() is None here