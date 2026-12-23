"""The ledger: the trades the money math reads, and the money each one moves.

Part of X12's tested calculation core (docs/MODERNIZATION.md). The method:

- The trades are walked by date, oldest first. The sort is stable, so trades on the same day keep
  their order: the sheet's, with the opening positions first (merge_positions).
- A trade's money is converted to the default currency at the trade's own `ex_rate`, the units of
  its currency per unit of the default currency, never at the market rate of its day.
- A buy costs its price times its quantity, plus its fees and its exchange fees:
  `(price * quantity + fees + ex_fees) / ex_rate`.
- A sell raises its price times its quantity, less its fees and its exchange fees:
  `(price * quantity - fees - ex_fees) / ex_rate`.
- A split (owner, 2026-12-23) is a row of type `split` whose quantity is the new shares per old
  share: 4 for a 4-for-1 split, 0.1 for a 1-for-10 reverse split. It multiplies what is held of
  its symbol and moves no money, so its price, fees and exchange fees are read and unused. A trade
  on a split's day counts before the split when it comes before it in the sheet.
- Only buys, sells and splits move money or quantity. A row of any other type is read and moves
  nothing.
"""

from collections.abc import Iterable

from src.transactions import Transaction

BUY = 'buy'
SELL = 'sell'
SPLIT = 'split'


def in_date_order(trades: Iterable[Transaction]) -> list[Transaction]:
    """The trades, oldest first, as a new list: the list given keeps its order."""
    return sorted(trades, key=lambda trade: trade.date)


def cost(trade: Transaction) -> float:
    """What a buy cost, in the default currency."""
    return (trade.price * trade.quantity + trade.fees + trade.ex_fees) / trade.ex_rate


def proceeds(trade: Transaction) -> float:
    """What a sell raised, in the default currency."""
    return (trade.price * trade.quantity - trade.fees - trade.ex_fees) / trade.ex_rate
