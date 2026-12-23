"""Cost basis: what the shares still held cost, and what sells made. The method is average cost.

Part of X12's tested calculation core, and the plan's decisions "Cost basis for sells" and
"Selling more than is held" (docs/MODERNIZATION.md). The method, for one symbol:

- A buy adds its quantity to the holding, and its cost, fees included, to the cost basis.
- A sell takes the average cost of what it sells off the cost basis: the cost basis times the
  quantity sold over the quantity held. What the sell raised, less that cost, is its realized
  profit. So a sell never changes the average cost of what is left.
- A sell within 1e-9 (relative) of the quantity held sells all of it, and leaves the quantity and
  the cost basis exactly 0: selling all of 0.1 + 0.2 bought sells 0.3, which is not quite the sum.
- Selling more than is held is an error, since every figure after it would be wrong.
- A split multiplies the quantity held by its ratio and leaves the cost basis and the realized
  profit as they are, so it changes neither what the holding cost nor what it is worth: only the
  break-even price, which it divides by the ratio.
- The break-even price is the cost basis over the quantity held.

The order of the trades matters, so they come oldest first (src/ledger.py). Money is in the
default currency: the ledger converts each trade before it gets here.
"""

import math
from dataclasses import dataclass

METHOD = 'average cost'
# Relative: a sell this close to the quantity held sells all of it.
SELL_ALL_TOLERANCE = 1e-9


class Oversold(ValueError):
    """A sell of more than is held."""

    def __init__(self, quantity: float, held: float) -> None:
        super().__init__(f'a sell of {quantity} is more than the {held} held')
        self.quantity = quantity
        self.held = held


@dataclass
class AverageCost:
    """One symbol's holding at average cost: its quantity, its cost basis and its realized profit."""

    quantity: float = 0
    cost: float = 0
    realized_profit: float = 0

    def buy(self, quantity: float, cost: float) -> None:
        self.quantity += quantity
        self.cost += cost

    def sell(self, quantity: float, proceeds: float) -> float:
        """Sells quantity for proceeds, and returns the sell's realized profit.

        Raises Oversold, and changes nothing, when quantity is more than is held.
        """
        held = self.quantity
        if math.isclose(quantity, held, rel_tol=SELL_ALL_TOLERANCE):
            sold_cost = self.cost
            self.quantity = 0
        elif quantity < held:
            sold_cost = self.cost * quantity / held
            self.quantity -= quantity
        else:
            raise Oversold(quantity, held)
        self.cost -= sold_cost
        profit = proceeds - sold_cost
        self.realized_profit += profit
        return profit

    def split(self, ratio: float) -> None:
        """Splits the holding: ratio new shares for each one held, for the same cost.

        Raises ValueError, and changes nothing, when ratio isn't more than 0.
        """
        if not ratio > 0:
            raise ValueError(f'a split ratio should be more than 0, not {ratio}')
        self.quantity *= ratio

    @property
    def break_even_price(self) -> float:
        """The price per share at which selling everything held would make no profit.

        Only for a holding with something in it.
        """
        return self.cost / self.quantity
