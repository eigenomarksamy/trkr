"""Positions: what is held of each symbol, from the ledger through the cost basis.

Part of X12's tested calculation core (docs/MODERNIZATION.md), where they are its "positions".
They are named holdings here, as the app and the report name them, since the opening positions
that build_positions reads (src/transactions.py) are something else: rows of the ledger, as buys.
The method:

- Every trade is walked once, oldest first (src/ledger.py), through its symbol's cost basis
  (src/cost_basis.py): a buy adds its cost, and a sell takes off its share of it.
- A symbol has a holding from its first trade, of any type, and keeps it once it is sold out, with
  its quantity 0 and its realized profit. The holdings are in the order of their first trades.
- A holding's exchange is its first trade's.
- Prices play no part: what a holding is worth is the performance part's.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field

from src import ledger
from src.cost_basis import AverageCost, Oversold
from src.transactions import Transaction, input_error


@dataclass
class Holding:
    symbol: str
    exchange: str
    basis: AverageCost = field(default_factory=AverageCost)


def holdings(trades: Iterable[Transaction]) -> dict[str, Holding]:
    """Each symbol traded, with what is held of it, by symbol.

    A sell of more than is held is an input error (400), naming the trade.
    """
    held = {}
    for trade in ledger.in_date_order(trades):
        if trade.symbol not in held:
            held[trade.symbol] = Holding(trade.symbol, f'{trade.exchange}')
        basis = held[trade.symbol].basis
        if trade.type == ledger.BUY:
            basis.buy(trade.quantity, ledger.cost(trade))
        elif trade.type == ledger.SELL:
            try:
                basis.sell(trade.quantity, ledger.proceeds(trade))
            except Oversold as error:
                raise input_error(
                    f'the sell of {trade.quantity} {trade.symbol} '
                    + f'on {trade.date} is more than the {error.held} held.'
                ) from None
    return held
