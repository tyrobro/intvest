from app import symbols

NSE_FILE = (
    "SYMBOL,NAME OF COMPANY, SERIES, DATE OF LISTING, PAID UP VALUE, MARKET LOT\n"
    "RELIANCE,Reliance Industries Limited,EQ,29-Nov-95,10,1\n"
    "BAJAJ-AUTO,Bajaj Auto Limited,EQ,01-Jan-00,10,1\n"
)


def test_parse_handles_stray_spaces_in_nse_headers():
    assert symbols.parse(NSE_FILE) == {"RELIANCE", "BAJAJ-AUTO"}


def test_unlisted_symbol_gets_a_suggestion(monkeypatch):
    monkeypatch.setattr(symbols, "listed_symbols", lambda: {"RELIANCE", "TCS"})
    assert symbols.unlisted_hint("RELIANCE") is None
    assert "Did you mean RELIANCE" in symbols.unlisted_hint("RELAINCE")
    assert "not on NSE's current list" in symbols.unlisted_hint("ZZZZZZ")


def test_no_hint_when_the_list_is_unavailable():
    assert symbols.unlisted_hint("ANYTHING") is None  # the list is None here