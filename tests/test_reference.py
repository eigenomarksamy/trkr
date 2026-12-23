"""X12's reference examples: each part of the calculation core against figures worked out outside trkr.

Two kinds of reference:

- Published worked examples of average cost, from HMRC's self-assessment helpsheets, whose
  "Section 104 holding" pools each company's shares at their average cost, dealing costs included:
  - HS284 (2026), Example 3: two buys with dealing costs and two sells from the pool.
    https://www.gov.uk/government/publications/shares-and-capital-gains-tax-hs284-self-assessment-helpsheet
    Its narrative dates the second sell February 2025 and its table February 2026: the table's
    date is used, since the sell comes after May 2025's.
  - HS285 (2026), Example 4: a rights issue, which adds shares at their price like a buy, then a
    sell. Examples 2 and 3: bonus issues, which add shares for nothing, as a split does.
    https://www.gov.uk/government/publications/share-reorganisations-company-takeovers-and-capital-gains-tax-hs285-self-assessment-helpsheet
  HMRC rounds each figure to whole pounds and carries the rounded pool forward. trkr doesn't round,
  so its figures are checked against HMRC's to within £1, and against the exact fractions.
- Examples worked out by hand, for what HMRC doesn't cover: conversion between currencies, the
  month-end valuation across a split, and worth, profit and average returns. Each figure was
  worked out by hand, then checked with PowerShell's decimal arithmetic, which shares no code with
  trkr or Python. Every price, rate and date in them is made up.

The other tests of each part (test_ledger.py, test_cost_basis.py, test_holdings.py,
test_performance.py and test_currency.py) pin its rules case by case. These check the parts
together against figures trkr played no part in.
"""

from datetime import date

import pytest

from conftest import FrozenDatetime
from src import ledger, performance, portfolio_mngr
from src.cost_basis import AverageCost
from src.currency import conversion, convert_history, convert_price
from src.holdings import holdings
from src.portfolio_mngr import Portfolio
from src.transactions import Transaction, Transactions

# Exact: the figures are fractions, so these only absorb floating point.
EXACT = 1e-9
# HMRC rounds each figure to whole pounds.
HMRC_ROUNDING = 1


def trade(kind, day, symbol, quantity, price, fees=0, ex_rate=1, ex_fees=0, currency='GBP'):
    return Transaction(
        {
            'type': kind,
            'date': day,
            'quantity': quantity,
            'fees': fees,
            'price': price,
            'currency': currency,
            'symbol': symbol,
            'exchange': 'XLON',
            'platform': 'broker-x',
            'ex_rate': ex_rate,
            'ex_fees': ex_fees,
        }
    )


# HS284 Example 3, in pounds: 400p is 4.00. The dealing costs are the trades' fees.
HS284_EXAMPLE_3 = [
    trade('buy', '2017-04-15', 'lobster', 1000, 4.00, fees=150),
    trade('buy', '2020-09-15', 'lobster', 500, 4.10, fees=80),
    trade('sell', '2025-05-15', 'lobster', 700, 4.80, fees=100),
    trade('sell', '2026-02-15', 'lobster', 400, 5.20, fees=105),
]


def test_ledger_hs284_example_3_costs_and_proceeds():
    buy_2017, buy_2020, sell_2025, sell_2026 = HS284_EXAMPLE_3
    # Steps 1 and 2: the pool adds 4,150 and 2,130.
    assert ledger.cost(buy_2017) == pytest.approx(4150, abs=EXACT)
    assert ledger.cost(buy_2020) == pytest.approx(2130, abs=EXACT)
    # Steps 3 and 4: disposal proceeds of 3,360 and 2,080, less costs of 100 and 105.
    assert ledger.proceeds(sell_2025) == pytest.approx(3360 - 100, abs=EXACT)
    assert ledger.proceeds(sell_2026) == pytest.approx(2080 - 105, abs=EXACT)


def test_cost_basis_hs284_example_3_step_by_step():
    pool = AverageCost()
    buy_2017, buy_2020, sell_2025, sell_2026 = HS284_EXAMPLE_3

    # Steps 1 and 2: 1,500 shares, a pool of 6,280.
    pool.buy(buy_2017.quantity, ledger.cost(buy_2017))
    pool.buy(buy_2020.quantity, ledger.cost(buy_2020))
    assert (pool.quantity, pool.cost) == pytest.approx((1500, 6280), abs=EXACT)

    # Step 3: an allowable cost of 6,280 x 700 / 1,500 = 2,931 (8,792 / 3 unrounded), a gain of
    # 3,360 - 2,931 - 100 = 329 (988 / 3), and 800 shares carried forward at 3,349 (10,048 / 3).
    gain = pool.sell(sell_2025.quantity, ledger.proceeds(sell_2025))
    assert 6280 - pool.cost == pytest.approx(2931, abs=HMRC_ROUNDING)
    assert gain == pytest.approx(329, abs=HMRC_ROUNDING)
    assert (pool.quantity, pool.cost) == pytest.approx((800, 3349), abs=HMRC_ROUNDING)
    assert (gain, pool.cost) == pytest.approx((988 / 3, 10048 / 3), abs=EXACT)

    # Step 4: an allowable cost of 3,349 x 400 / 800 = 1,675 (5,024 / 3), a gain of
    # 2,080 - 1,675 - 105 = 300 (901 / 3), and 400 shares carried forward at 1,674: HMRC's
    # 3,349 - 1,675, from its rounded pool. Unrounded, the 5,024 / 3 left is 1,674.67.
    cost_before = pool.cost
    gain = pool.sell(sell_2026.quantity, ledger.proceeds(sell_2026))
    assert cost_before - pool.cost == pytest.approx(1675, abs=HMRC_ROUNDING)
    assert gain == pytest.approx(300, abs=HMRC_ROUNDING)
    assert (pool.quantity, pool.cost) == pytest.approx((400, 1674), abs=HMRC_ROUNDING)
    assert (gain, pool.cost) == pytest.approx((901 / 3, 5024 / 3), abs=EXACT)

    # Both gains: 329 + 300 = 629 (1,889 / 3).
    assert pool.realized_profit == pytest.approx(629, abs=HMRC_ROUNDING)
    assert pool.realized_profit == pytest.approx(1889 / 3, abs=EXACT)


def test_holdings_hs284_example_3_in_any_order():
    # The ledger walks the trades by date, so the sheet's order plays no part.
    for trades in (HS284_EXAMPLE_3, list(reversed(HS284_EXAMPLE_3))):
        pool = holdings(trades)['lobster'].basis
        assert pool.quantity == pytest.approx(400, abs=EXACT)
        assert pool.cost == pytest.approx(5024 / 3, abs=EXACT)
        assert pool.realized_profit == pytest.approx(1889 / 3, abs=EXACT)
        # What is left cost 5,024 / 3 for 400 shares: 4.1867 a share.
        assert pool.break_even_price == pytest.approx(5024 / 1200, abs=EXACT)


def test_cost_basis_hs285_example_4_rights_issue_then_a_sell():
    # 1,000 shares for 7,000, then 200 from the rights issue for 1,800: a pool of 8,800. 300
    # sold for 3,600 have an allowable cost of 8,800 x 300 / 1,200 = 2,200 and a gain of 1,400,
    # and leave 900 shares at 6,600. HMRC's figures are exact here.
    pool = holdings(
        [
            trade('buy', '2018-01-10', 'xyz', 1000, 7),
            trade('buy', '2019-03-12', 'xyz', 200, 9),
            trade('sell', '2025-07-01', 'xyz', 300, 12),
        ]
    )['xyz'].basis
    assert pool.realized_profit == pytest.approx(1400, abs=EXACT)
    assert (pool.quantity, pool.cost) == pytest.approx((900, 6600), abs=EXACT)


def test_holdings_hs285_example_2_bonus_issue_as_a_split():
    # 1,000 shares and a bonus issue of 1 new share for every 2 held: 1,500 shares. A bonus issue
    # adds nothing to the cost, so the 1,500 cost what the 1,000 did. HMRC gives no cost: 2,000
    # here is ours.
    pool = holdings(
        [
            trade('buy', '2020-01-10', 'jkl', 1000, 2),
            trade('split', '2025-06-01', 'jkl', 1.5, 0),
        ]
    )['jkl'].basis
    assert (pool.quantity, pool.cost) == pytest.approx((1500, 2000), abs=EXACT)
    assert pool.break_even_price == pytest.approx(2000 / 1500, abs=EXACT)


def test_holdings_hs285_example_3_sell_then_bonus_issue():
    # 1,100 shares bought on 6 May 2013, 200 sold on 4 February 2026, then a bonus issue of 1 for
    # every 3 held on 3 March 2026: 900 + 300 = 1,200 shares. HMRC gives no prices: 3 a share
    # is ours, so the 900 left cost 3,300 x 900 / 1,100 = 2,700, which the bonus issue keeps, at
    # 2,700 / 1,200 = 2.25 a share.
    pool = holdings(
        [
            trade('buy', '2013-05-06', 'lmn', 1100, 3),
            trade('sell', '2026-02-04', 'lmn', 200, 3),
            trade('split', '2026-03-03', 'lmn', 4 / 3, 0),
        ]
    )['lmn'].basis
    assert (pool.quantity, pool.cost) == pytest.approx((1200, 2700), abs=EXACT)
    assert pool.break_even_price == pytest.approx(2.25, abs=EXACT)
    assert pool.realized_profit == pytest.approx(0, abs=EXACT)


# By hand from here on: every price, rate and date is made up.


def test_currency_minor_units_and_each_close_at_its_own_rate():
    # 2,512 pence is 25.12 GBP, at 1.1875 EUR a GBP 29.83 EUR.
    pence = conversion('GBp', 'EUR')
    assert pence.rate_ticker == 'GBPEUR=X'
    assert convert_price(2512, 1.1875, pence.units) == pytest.approx(29.83, abs=EXACT)
    # USD closes at the rate of their own month, and March, with no rate yet, at today's:
    # 150 x 0.92 = 138, 160 x 0.90 = 144, 170 x 0.95 = 161.5.
    dollars = conversion('USD', 'EUR')
    assert dollars.rate_ticker == 'USDEUR=X'
    converted = convert_history(
        {'jan24': 150, 'feb24': 160, 'mar24': 170},
        {'jan24': 0.92, 'feb24': 0.90},
        0.95,
        dollars.units,
    )
    assert converted == pytest.approx({'jan24': 138, 'feb24': 144, 'mar24': 161.5}, abs=EXACT)


def test_ledger_converts_each_trade_at_its_own_rate_and_values_at_todays():
    # In EUR, for USD trades, each at the USD per EUR of its own day:
    # - a buy of 10 at 150.40 with 1 of fees and 0.50 of exchange fees, at 1.25:
    #   (1,504 + 1 + 0.5) / 1.25 = 1,204.40.
    # - a sell of 4 at 160 with 1 of fees, at 1.28: (640 - 1) / 1.28 = 499.21875.
    buy = trade('buy', '2024-01-10', 'usd-co', 10, 150.40, fees=1, ex_rate=1.25, ex_fees=0.5)
    sell = trade('sell', '2024-03-04', 'usd-co', 4, 160, fees=1, ex_rate=1.28)
    assert ledger.cost(buy) == pytest.approx(1204.40, abs=EXACT)
    assert ledger.proceeds(sell) == pytest.approx(499.21875, abs=EXACT)

    # The 4 sold cost 1,204.40 x 4 / 10 = 481.76, so they made 17.45875, and the 6 left cost
    # 722.64, 120.44 a share.
    pool = holdings([buy, sell])['usd-co'].basis
    assert pool.realized_profit == pytest.approx(17.45875, abs=EXACT)
    assert (pool.quantity, pool.cost) == pytest.approx((6, 722.64), abs=EXACT)
    assert pool.break_even_price == pytest.approx(120.44, abs=EXACT)

    # Today's price of 170 USD at today's 0.95 is 161.50 EUR: the 6 are worth 969, a profit of
    # 246.36, 246.36 / 722.64 x 100 = 34.0917%.
    price = convert_price(170, 0.95, 1)
    now = performance.worth(pool.quantity, pool.cost, price)
    assert now.value == pytest.approx(969, abs=EXACT)
    assert now.profit == pytest.approx(246.36, abs=EXACT)
    assert now.profit_percent == pytest.approx(34.09166389903686, abs=EXACT)


# A portfolio across a split, in EUR:
# - AAA: 10 bought at 100 on 15 January 2024, a 2-for-1 split on 20 February, and 5 of the 20
#   sold at 60 on 10 March.
# - BBB: 4 bought at 25 on 25 March, with no closes yet.
# AAA's month-end closes as traded were 110 in January, before the split, then 56 and 58. Yahoo
# gives them adjusted for the split, January's halved: 55, 56 and 58.
SPLIT_PORTFOLIO = [
    trade('buy', '2024-01-15', 'AAA', 10, 100, currency='EUR'),
    trade('split', '2024-02-20', 'AAA', 2, 0, currency='EUR'),
    trade('sell', '2024-03-10', 'AAA', 5, 60, currency='EUR'),
    trade('buy', '2024-03-25', 'BBB', 4, 25, currency='EUR'),
]
ADJUSTED_CLOSES = {
    'AAA': {'jan24': {'price': 55}, 'feb24': {'price': 56}, 'mar24': {'price': 58}},
}
CURRENT_PRICES = {'AAA': {'price': 59}, 'BBB': {'price': 26}}


def test_performance_month_end_valuation_across_a_split():
    valuation = performance.month_end_valuation(
        SPLIT_PORTFOLIO, ADJUSTED_CLOSES, CURRENT_PRICES, date(2024, 6, 30)
    )
    # January: the 10 held were worth 10 x 110 = 1,100 as traded, the same as 20 x 55.
    # February: 20 x 56 = 1,120. March: 15 x 58 for AAA, and BBB, without a close, at today's
    # 26: 870 + 104 = 974. April to June: no new closes, so 974 again.
    assert valuation == pytest.approx(
        {
            'jan24': 1100,
            'feb24': 1120,
            'mar24': 974,
            'apr24': 974,
            'may24': 974,
            'jun24': 974,
        },
        abs=EXACT,
    )


def test_performance_spending_and_entry_points_across_a_split():
    # January's buy cost 10 x 100 = 1,000 and March's 4 x 25 = 100. The split and the sell cost
    # nothing.
    assert performance.monthly_spending(SPLIT_PORTFOLIO) == pytest.approx(
        {'jan24': 1000, 'feb24': 0, 'mar24': 100}, abs=EXACT
    )
    assert performance.entry_points(SPLIT_PORTFOLIO) == {'AAA': 'jan24', 'BBB': 'mar24'}


def test_performance_worth_and_average_returns_across_a_split(monkeypatch):
    monkeypatch.setattr(portfolio_mngr, 'datetime', FrozenDatetime)
    transactions = Transactions()
    for t in SPLIT_PORTFOLIO:
        transactions.add(t)
    portfolio, total = Portfolio(transactions, CURRENT_PRICES, is_quiet=True).calculate()

    # AAA: the 5 sold took 1,000 x 5 / 20 = 250 of the cost and raised 300, so made 50, and the
    # 15 left cost 750, 50 a share. At 59 they are worth 885, a profit of 135, 18%.
    assert portfolio['AAA']['amount'] == pytest.approx(15, abs=EXACT)
    assert portfolio['AAA']['spending'] == pytest.approx(750, abs=EXACT)
    assert portfolio['AAA']['break_even_price'] == pytest.approx(50, abs=EXACT)
    assert portfolio['AAA']['realized_profit'] == pytest.approx(50, abs=EXACT)
    assert portfolio['AAA']['value'] == pytest.approx(885, abs=EXACT)
    assert portfolio['AAA']['profit_percent'] == pytest.approx(18, abs=EXACT)
    # BBB: 4 that cost 100, at 26 worth 104, 4%.
    assert portfolio['BBB']['value'] == pytest.approx(104, abs=EXACT)
    assert portfolio['BBB']['profit_percent'] == pytest.approx(4, abs=EXACT)

    # Together: worth 989 for 850, a profit of 139, 139 / 850 x 100 = 16.3529%. From 15 January
    # to 30 June 2024 is 16 + 29 + 31 + 30 + 31 + 30 = 167 days: 0.0979% a day, 2.9377% a
    # 30-day month and 35.7415% a 365-day year.
    assert (total['value'], total['spending'], total['profit_net']) == pytest.approx(
        (989, 850, 139), abs=EXACT
    )
    assert total['profit_percent'] == pytest.approx(16.352941176470588, abs=EXACT)
    assert total['realized_profit'] == pytest.approx(50, abs=EXACT)
    assert total['time_interval_days'] == 167
    assert (total['avg_day_roi'], total['avg_month_roi'], total['avg_year_roi']) == pytest.approx(
        (0.09792180345191969, 2.9376541035575907, 35.741458259950687), abs=EXACT
    )
