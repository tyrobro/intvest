"""What a symbol is: its market, Yahoo ticker, asset class, currency and defaults.

Costs and tax defaults are research estimates from one discount broker's
published charges and from current Indian tax rules. They are only defaults:
every one can be changed.
"""
import re
from dataclasses import dataclass

from app import symbols

_INDIA_COSTS = dict(brokerage_pct=0.0, stt_pct=0.1, other_charges_pct=0.011,
                    dp_charge=15.34, slippage_pct=0.05)
_INDIA_TAX = dict(tax_regime="capital_gains", stcg_pct=20.0, ltcg_pct=12.5,
                  ltcg_exemption=125_000.0, long_term_days=365,
                  dividend_tax_pct=30.0, flat_tax_pct=30.0)
_FOREIGN_TAX = dict(tax_regime="capital_gains", stcg_pct=30.0, ltcg_pct=12.5,
                    ltcg_exemption=0.0, long_term_days=730,
                    dividend_tax_pct=30.0, flat_tax_pct=30.0)
_BUSINESS_TAX = dict(tax_regime="flat", stcg_pct=30.0, ltcg_pct=12.5,
                     ltcg_exemption=0.0, long_term_days=365,
                     dividend_tax_pct=30.0, flat_tax_pct=30.0)

PRESETS = {
    "india_share": dict(
        label="Indian shares, delivery", kind="Indian share",
        **_INDIA_COSTS, **_INDIA_TAX,
        note="Charges follow a typical discount broker."),
    "india_etf": dict(
        label="Indian ETFs, delivery", kind="Indian ETF",
        **_INDIA_COSTS, **_INDIA_TAX,
        note="STT and tax rules differ by ETF type, and gold and silver ETFs are "
             "taxed differently from equity ETFs. Check your contract note and adjust."),
    "india_index": dict(
        label="Indian index (a proxy)", kind="Index",
        **_INDIA_COSTS, **_INDIA_TAX,
        note="An index cannot be bought directly. Costs shown are ETF-like. "
             "Test a matching ETF to include its real charges."),
    "global_stock": dict(
        label="Foreign shares via an Indian broker", kind="Foreign share",
        brokerage_pct=0.118, stt_pct=0.0, other_charges_pct=0.006, dp_charge=0.0,
        slippage_pct=0.05, **_FOREIGN_TAX,
        note="Foreign shares are long-term after 24 months. Short-term gains are "
             "taxed at your slab rate."),
    "global_index": dict(
        label="Global index (a proxy)", kind="Global index",
        brokerage_pct=0.118, stt_pct=0.0, other_charges_pct=0.006, dp_charge=0.0,
        slippage_pct=0.05, **_FOREIGN_TAX,
        note="An index cannot be bought directly. Test an ETF that tracks it."),
    "commodity_future": dict(
        label="Commodity futures", kind="Commodity future",
        brokerage_pct=0.035, stt_pct=0.005, other_charges_pct=0.003, dp_charge=0.0,
        slippage_pct=0.05, **_BUSINESS_TAX,
        note="For research. Indian residents generally cannot trade overseas "
             "futures directly. Gains are taxed as business income at your slab rate."),
    "forex": dict(
        label="Currency pairs", kind="Currency pair",
        brokerage_pct=0.035, stt_pct=0.0, other_charges_pct=0.0004, dp_charge=0.0,
        slippage_pct=0.01, **_BUSINESS_TAX,
        note="Gains are taxed as business income at your slab rate."),
    "crypto": dict(
        label="Crypto", kind="Crypto", brokerage_pct=0.1, stt_pct=0.0,
        other_charges_pct=0.0, dp_charge=0.0, slippage_pct=0.1,
        **{**_BUSINESS_TAX, "tax_regime": "no_offset"},
        note="Flat 30% on each gain, no loss set-off, and trading fees are not "
             "deductible. The 1% TDS is a prepayment, not an extra tax."),
}

USD_INDICES = {"^GSPC", "^DJI", "^IXIC", "^NDX", "^RUT"}
INDIA_CLASSES = ("india_share", "india_etf", "india_index")


@dataclass(frozen=True)
class Instrument:
    symbol: str
    market: str
    ticker: str
    asset_class: str
    currency: str  # "INR", "USD", or "OTHER" (not supported for conversion)

    @property
    def preset(self) -> dict:
        return PRESETS[self.asset_class]

    @property
    def benchmark(self) -> tuple[str, str] | None:
        if self.asset_class in INDIA_CLASSES:
            return ("^NSEI", "NIFTY 50")
        if self.asset_class in ("global_stock", "global_index") and self.currency == "USD":
            return ("^GSPC", "S&P 500")
        return None
    
    @property
    def can_short(self) -> bool:
        """India's cash market does not let you hold a short overnight."""
        return self.asset_class not in ("india_share", "india_etf")
    
    @property
    def expects_volume(self) -> bool:
        return self.asset_class not in ("india_index", "global_index", "forex")

    @property
    def big_move(self) -> float:
        return {"forex": 0.08, "crypto": 0.4, "commodity_future": 0.25}.get(
            self.asset_class, 0.2)

    def describe(self) -> dict:
        return {"symbol": self.symbol, "ticker": self.ticker,
                "asset_class": self.asset_class, "currency": self.currency,
                "can_short": self.can_short,
                "label": self.preset["label"], "kind": self.preset["kind"],
                "note": self.preset["note"],
                "preset": {k: v for k, v in self.preset.items()
                           if k not in ("label", "kind", "note")}}


def _forex_currency(symbol: str) -> str:
    quote = symbol[:3] if len(symbol) == 5 else symbol[3:6]
    return quote if quote in ("USD", "INR") else "OTHER"


def classify(symbol: str, market: str) -> Instrument:
    s = symbol.strip().upper()
    if market == "india":
        if s.startswith("^"):
            return Instrument(s, market, s, "india_index", "INR")
        kind = "india_etf" if s in symbols.etf_symbols() else "india_share"
        return Instrument(s, market, f"{s}.NS", kind, "INR")

    if s.endswith("=F"):
        return Instrument(s, market, s, "commodity_future", "USD")
    if s.endswith("=X"):
        return Instrument(s, market, s, "forex", _forex_currency(s[:-2] + "=X"))
    crypto = re.search(r"-(USD|USDT|INR|EUR|GBP|BTC)$", s)
    if crypto:
        quote = crypto.group(1)
        return Instrument(s, market, s, "crypto",
                          "USD" if quote in ("USD", "USDT") else
                          "INR" if quote == "INR" else "OTHER")
    if s.startswith("^"):
        return Instrument(s, market, s, "global_index",
                          "USD" if s in USD_INDICES else "OTHER")
    if "." in s:  # an exchange suffix such as .L or .T means another currency
        return Instrument(s, market, s, "global_stock", "OTHER")
    return Instrument(s, market, s, "global_stock", "USD")