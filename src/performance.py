"""Performance: what the holdings are worth and what they made, now and month by month.

Part of X12's tested calculation core (docs/MODERNIZATION.md). Prices are in the default currency
(src/currency.py), and costs are the cost basis's (src/cost_basis.py). The method:

- Worth: a holding is worth its quantity times its current price. Its profit is its worth less its
  cost basis, and its profit percent that profit over its cost basis, times 100, or 0 when it cost
  nothing. The totals add up what is still held, and their profit percent is worked out the same
  way from the sums. Realized profit is the cost basis's.
- Average returns: the total profit percent spread evenly over the days since the first trade,
  per day, per 30-day month and per 365-day year. They are simple, not compounded, and count new
  money as if it had been there from the first day. XIRR and time-weighted returns are Phase 4's.
- Monthly spending: what the buys of each month cost (src/ledger.py), from the first trade's month
  to the last trade's, a month without buys as 0. Sells take nothing off.
- Entry points: the month of each symbol's first buy.
- Month-end valuation: from the first trade's month through today's, what is held at the end of
  each month, buys added and sells taken off by quantity, times each symbol's last close in that
  month, or its last close before it, or its current price when it has none yet. The closes are
  adjusted for splits and not for dividends (owner, 2026-12-23), as src/market_mngr.py fetches
  them: Yahoo divides each close before a split by its ratio. So the quantities are restated in
  today's shares, each trade's quantity times the ratios of the splits after it in the ledger,
  and a month's value is what its holdings were worth then, a split moving neither.

Monthly figures are keyed by month keys like 'jan24' (src/months.py). Each function takes the
trades in any order and leaves the list given in its order.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

from dateutil.relativedelta import relativedelta

from src import ledger
from src.months import convert_date_to_short_str, history_key_date
from src.transactions import Transaction


def profit_percent(profit: float, cost: float) -> float:
    """profit as a percentage of cost, or 0 when it cost nothing."""
    return profit / cost * 100 if cost != 0 else 0


@dataclass(frozen=True)
class Worth:
    value: float
    profit: float
    profit_percent: float


def worth(quantity: float, cost: float, price: float) -> Worth:
    """What quantity bought for cost is worth at price, and what it made."""
    value = quantity * price
    profit = value - cost
    return Worth(value, profit, profit_percent(profit, cost))


@dataclass(frozen=True)
class AverageReturns:
    days: int
    months: float
    years: float
    per_day: float
    per_month: float
    per_year: float


def average_returns(total_profit_percent: float, first_day: date, today: date) -> AverageReturns:
    """total_profit_percent spread evenly over the days from first_day to today.

    No days yet, or a first day after today, gives returns of 0.
    """
    days = (today - first_day).days
    per_day = total_profit_percent / days if days > 0 else 0
    return AverageReturns(days, days / 30, days / 365, per_day, per_day * 30, per_day * 365)


def day_of(trade: Transaction) -> date:
    return datetime.strptime(trade.date, '%Y-%m-%d').date()


def monthly_spending(trades: Iterable[Transaction]) -> dict[str, float]:
    """Month key -> what that month's buys cost, from the first trade's month to the last's."""
    walked = ledger.in_date_order(trades)
    spending = {}
    # Step over month starts, or a last day of the month earlier than the first is skipped.
    month = day_of(walked[0]).replace(day=1)
    while month <= day_of(walked[-1]):
        spending[convert_date_to_short_str(date=month)] = 0
        month += relativedelta(months=1)
    for trade in walked:
        if trade.type == ledger.BUY:
            spending[convert_date_to_short_str(date=day_of(trade))] += ledger.cost(trade)
    return spending


def entry_points(trades: Iterable[Transaction]) -> dict[str, str]:
    """Symbol -> the month key of its first buy."""
    points = {}
    for trade in ledger.in_date_order(trades):
        if trade.symbol not in points and trade.type == ledger.BUY:
            points[trade.symbol] = convert_date_to_short_str(date=day_of(trade))
    return points


def restated_quantities(walked: list[Transaction]) -> list[float]:
    """Each trade's quantity in today's shares: times the ratio of each later split of its symbol.

    walked is the ledger's order. A split's own entry is its ratio, unused.
    """
    later = {}
    restated = [0.0] * len(walked)
    for i in range(len(walked) - 1, -1, -1):
        trade = walked[i]
        if trade.type == ledger.SPLIT:
            restated[i] = trade.quantity
            later[trade.symbol] = later.get(trade.symbol, 1) * trade.quantity
        else:
            restated[i] = trade.quantity * later.get(trade.symbol, 1)
    return restated


def month_end_valuation(
    trades: Iterable[Transaction], history: dict, prices: dict, today: date
) -> dict[str, float]:
    """Month key -> the market value of what is held at the end of that month.

    history is each symbol's closes, keyed by month key (lite) or by day (full), each a
    {'price': close}. prices is each symbol's current price, the same way.
    """
    month_closes = {
        symbol: {
            convert_date_to_short_str(date=history_key_date(key)): point['price']
            for key, point in closes.items()
        }
        for symbol, closes in history.items()
    }
    walked = ledger.in_date_order(trades)
    in_todays_shares = restated_quantities(walked)
    valuation = {}
    held = {}
    last_close = {}
    next_trade = 0
    month_start = day_of(walked[0]).replace(day=1)
    while month_start <= today:
        month = convert_date_to_short_str(date=month_start)
        month_end = (month_start + relativedelta(months=1, days=-1)).strftime('%Y-%m-%d')
        while next_trade < len(walked) and walked[next_trade].date <= month_end:
            trade = walked[next_trade]
            if trade.type == ledger.BUY:
                held[trade.symbol] = held.get(trade.symbol, 0) + in_todays_shares[next_trade]
            elif trade.type == ledger.SELL:
                held[trade.symbol] = held.get(trade.symbol, 0) - in_todays_shares[next_trade]
            next_trade += 1
        for symbol, closes in month_closes.items():
            if month in closes:
                last_close[symbol] = closes[month]
        valuation[month] = sum(
            quantity * (last_close[symbol] if symbol in last_close else prices[symbol]['price'])
            for symbol, quantity in held.items()
        )
        month_start += relativedelta(months=1)
    return valuation
