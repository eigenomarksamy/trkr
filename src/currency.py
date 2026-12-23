"""Currency conversion: market prices in the default currency.

Part of X12's tested calculation core, and the plan's decision "Currency conversion (bug 7)"
(docs/MODERNIZATION.md). The method:

- Each currency is converted with its own Yahoo pair, `<CUR><DEFAULT>=X`, whose price is one unit
  of the currency in the default currency: USDEUR=X for USD into EUR.
- A minor unit Yahoo quotes some listings in is its currency divided by its units: 2500 GBp (pence)
  is 25 GBP, then converted as GBP.
- The current price is converted at the pair's current price.
- Each close of the history is converted at the pair's close with the same key, the same month in
  lite history or the same day in full history, or at the pair's current price when the pair has
  no close for it.
- A price in the default currency stays as it is, and a minor unit of it is only divided.
- A currency Yahoo doesn't give, 'NA', is never guessed: the run stops (503).

Trades aren't converted here: each converts at its own `ex_rate` (src/ledger.py). Fetching the
pairs is the market data's (src/market_mngr.py).
"""

from dataclasses import dataclass

# Yahoo quotes some listings in a minor unit, such as most London listings in pence.
MINOR_UNITS = {'GBp': ('GBP', 100), 'GBX': ('GBP', 100), 'ZAc': ('ZAR', 100), 'ILA': ('ILS', 100)}
NO_CURRENCY = 'NA'


class NoCurrency(ValueError):
    """A price Yahoo gave no currency for."""


def exchange_rate_ticker(currency: str, req_currency: str) -> str:
    """The Yahoo ticker whose price is one unit of currency in req_currency."""
    return f'{currency}{req_currency}=X'


@dataclass(frozen=True)
class Conversion:
    """How prices quoted in one currency become prices in the default currency."""

    # How many of the quoted unit make one unit of its currency: 100 for pence, else 1.
    units: float
    # The pair to convert with, or None when the currency is the default one.
    rate_ticker: str | None

    @property
    def changes_nothing(self) -> bool:
        return self.rate_ticker is None and self.units == 1


def conversion(quoted: str, req_currency: str) -> Conversion:
    """The conversion of prices quoted in quoted, Yahoo's code, into req_currency.

    Raises NoCurrency for a price Yahoo gave no currency for.
    """
    currency, units = MINOR_UNITS.get(quoted, (quoted.upper(), 1))
    if currency == NO_CURRENCY:
        raise NoCurrency(quoted)
    req_currency = req_currency.upper()
    rate_ticker = None if currency == req_currency else exchange_rate_ticker(currency, req_currency)
    return Conversion(units, rate_ticker)


def convert_price(price: float, rate: float, units: float) -> float:
    """A price in a quoted unit, at rate per unit of its currency, in the default currency."""
    return price * (rate / units)


def convert_history(history: dict, rates: dict, rate_now: float, units: float) -> dict:
    """Each close at the rate with the same key, or at rate_now when rates has none for it."""
    return {
        key: convert_price(close, rates.get(key, rate_now), units) for key, close in history.items()
    }
