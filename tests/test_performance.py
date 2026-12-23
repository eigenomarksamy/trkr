from datetime import date

import pytest

from src import performance
from src.transactions import Transaction

# Each figure is worked out by hand in the comment beside it.


def trade(kind, day, symbol, quantity, price, fees=0, ex_rate=1, ex_fees=0):
    return Transaction(
        {
            'type': kind,
            'date': day,
            'quantity': quantity,
            'fees': fees,
            'price': price,
            'currency': 'EUR',
            'symbol': symbol,
            'exchange': 'XAMS',
            'platform': 'broker-x',
            'ex_rate': ex_rate,
            'ex_fees': ex_fees,
        }
    )


def test_profit_percent_is_over_the_cost():
    assert performance.profit_percent(10, 50) == pytest.approx(20)
    assert performance.profit_percent(-6, 60) == pytest.approx(-10)
    # Nothing cost anything: 0, not a division by 0.
    assert performance.profit_percent(5, 0) == 0


def test_a_holding_is_worth_its_quantity_at_the_current_price():
    # 15 shares that cost 354, at 26: worth 390, a profit of 36, 36 / 354 * 100 = 10.169...%.
    now = performance.worth(15, 354, 26)
    assert now.value == pytest.approx(390)
    assert now.profit == pytest.approx(36)
    assert now.profit_percent == pytest.approx(10.16949, abs=1e-5)


def test_a_holding_that_cost_nothing_has_no_profit_percent():
    # 2 at 10 that cost nothing: worth 20, all of it profit.
    now = performance.worth(2, 0, 10)
    assert (now.value, now.profit, now.profit_percent) == (20, 20, 0)


def test_average_returns_spread_the_profit_evenly_over_the_days():
    # 2024-01-01 to 2024-04-10 is 31 + 29 + 31 + 9 = 100 days. 50% over 100 days is 0.5% a
    # day, 15% a 30-day month and 182.5% a 365-day year.
    returns = performance.average_returns(50, date(2024, 1, 1), date(2024, 4, 10))
    assert returns.days == 100
    assert returns.months == pytest.approx(100 / 30)
    assert returns.years == pytest.approx(100 / 365)
    assert (returns.per_day, returns.per_month, returns.per_year) == pytest.approx((0.5, 15, 182.5))


def test_no_days_yet_means_no_average_returns():
    today = performance.average_returns(50, date(2024, 4, 10), date(2024, 4, 10))
    assert (today.days, today.per_day, today.per_month, today.per_year) == (0, 0, 0, 0)
    ahead = performance.average_returns(50, date(2024, 4, 11), date(2024, 4, 10))
    assert (ahead.days, ahead.per_year) == (-1, 0)


def test_monthly_spending_adds_up_each_months_buys():
    trades = [
        trade('buy', '2024-04-02', 'BBB', 3, 10, ex_rate=2),
        trade('buy', '2024-01-15', 'AAA', 2, 10, fees=1),
        trade('sell', '2024-02-10', 'AAA', 1, 50),
        trade('buy', '2024-01-20', 'AAA', 1, 5),
    ]
    # January: 2 * 10 + 1 = 21, and 5: 26. February's sell takes nothing off, March has
    # nothing, and April: 30 / 2 = 15.
    assert performance.monthly_spending(trades) == pytest.approx(
        {'jan24': 26, 'feb24': 0, 'mar24': 0, 'apr24': 15}
    )
    # The list given keeps its order.
    assert [t.date for t in trades] == ['2024-04-02', '2024-01-15', '2024-02-10', '2024-01-20']


def test_entry_points_are_the_month_of_each_first_buy():
    trades = [
        trade('buy', '2024-03-02', 'AAA', 1, 10),
        trade('sell', '2024-01-05', 'BBB', 1, 10),
        trade('buy', '2024-04-01', 'BBB', 1, 10),
        trade('buy', '2024-02-10', 'AAA', 1, 10),
    ]
    # AAA's first buy is in February. BBB's sell in January isn't a buy: April.
    assert performance.entry_points(trades) == {'AAA': 'feb24', 'BBB': 'apr24'}


def test_the_month_end_valuation_prices_what_is_held_at_each_month_end():
    trades = [
        trade('buy', '2024-04-10', 'AAA', 2, 9),
        trade('sell', '2024-05-20', 'AAA', 1, 11),
        # On the last day of May, so held at May's end.
        trade('buy', '2024-05-31', 'BBB', 3, 6),
    ]
    history = {
        # Full history, by day: April's last close is 10, May's 12, and June has none.
        'AAA': {
            '2024-04-12': {'price': 9},
            '2024-04-30': {'price': 10},
            '2024-05-31': {'price': 12},
        },
        # No close yet.
        'BBB': {},
    }
    prices = {'AAA': {'price': 20}, 'BBB': {'price': 7}}
    # April: 2 AAA at 10 = 20. May: 1 AAA at 12, and 3 BBB at the current 7: 12 + 21 = 33.
    # June: AAA keeps May's close, 12, and BBB the current price: 33 again.
    assert performance.month_end_valuation(trades, history, prices, date(2024, 6, 15)) == (
        pytest.approx({'apr24': 20, 'may24': 33, 'jun24': 33})
    )


def test_quantities_are_restated_in_todays_shares():
    walked = [
        trade('buy', '2024-01-10', 'AAA', 1, 10),
        trade('buy', '2024-01-10', 'BBB', 5, 10),
        trade('split', '2024-02-10', 'AAA', 2, 0),
        trade('buy', '2024-03-10', 'AAA', 1, 10),
        trade('split', '2024-04-10', 'AAA', 3, 0),
        trade('sell', '2024-05-10', 'AAA', 1, 10),
    ]
    # AAA's first buy is before both splits: 1 * 2 * 3 = 6. The second is before the 3-for-1:
    # 3. The sell is after both: 1. BBB never splits: 5. A split keeps its ratio.
    assert performance.restated_quantities(walked) == [6, 5, 2, 3, 3, 1]


def test_a_split_moves_neither_the_month_end_values_nor_their_line():
    trades = [
        trade('buy', '2024-01-15', 'AAA', 10, 100),
        trade('split', '2024-03-10', 'AAA', 4, 0),
        trade('sell', '2024-04-05', 'AAA', 10, 30),
    ]
    # Yahoo's closes, adjusted for the split: January's 100 is 25, February's 110 is 27.5, and
    # March and April, after it, are 28 and 30 as traded.
    history = {
        'AAA': {
            'jan24': {'price': 25},
            'feb24': {'price': 27.5},
            'mar24': {'price': 28},
            'apr24': {'price': 30},
        }
    }
    prices = {'AAA': {'price': 30}}
    # January: 10 held at 100 = 1000, which is 40 in today's shares at 25. February: 40 at
    # 27.5 = 1100. March: 40 at 28 = 1120. April: 10 of the 40 sold, 30 at 30 = 900.
    assert performance.month_end_valuation(trades, history, prices, date(2024, 4, 20)) == (
        pytest.approx({'jan24': 1000, 'feb24': 1100, 'mar24': 1120, 'apr24': 900})
    )
