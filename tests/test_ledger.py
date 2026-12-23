import pytest

from src import ledger
from src.transactions import Transaction

# Each figure is worked out by hand in the comment beside it.


def trade(kind, date, quantity, price, fees=0, ex_rate=1, ex_fees=0, symbol='AAA'):
    return Transaction(
        {
            'type': kind,
            'date': date,
            'quantity': quantity,
            'fees': fees,
            'price': price,
            'currency': 'USD',
            'symbol': symbol,
            'exchange': 'XNAS',
            'platform': 'broker-x',
            'ex_rate': ex_rate,
            'ex_fees': ex_fees,
        }
    )


def test_a_buy_costs_its_price_and_its_fees_at_its_own_rate():
    # 4 at 50 USD is 200, plus 1 fee and 1 exchange fee is 202 USD, at 1.25 USD a EUR 161.6 EUR.
    assert ledger.cost(trade('buy', '2024-02-20', 4, 50, fees=1, ex_rate=1.25, ex_fees=1)) == (
        pytest.approx(161.6)
    )


def test_a_sell_raises_its_price_less_its_fees_at_its_own_rate():
    # 10 at 15 USD is 150, less 1 fee and 1 exchange fee is 148 USD, at 0.5 USD a EUR 296 EUR.
    assert ledger.proceeds(
        trade('sell', '2024-03-10', 10, 15, fees=1, ex_rate=0.5, ex_fees=1)
    ) == pytest.approx(296)


def test_in_the_default_currency_a_trade_needs_no_conversion():
    # ex_rate 1: 3 at 20 plus 2 fees is 62, and 3 at 20 less 2 fees is 58.
    assert ledger.cost(trade('buy', '2024-01-10', 3, 20, fees=2)) == 62
    assert ledger.proceeds(trade('sell', '2024-01-10', 3, 20, fees=2)) == 58


def test_trades_come_oldest_first_and_a_day_keeps_its_order():
    sheet = [
        trade('sell', '2024-02-10', 1, 10, symbol='first in the sheet on 02-10'),
        trade('buy', '2024-01-10', 1, 10),
        trade('buy', '2024-02-10', 1, 10, symbol='second in the sheet on 02-10'),
    ]
    walked = ledger.in_date_order(sheet)
    assert [t.date for t in walked] == ['2024-01-10', '2024-02-10', '2024-02-10']
    assert [t.symbol for t in walked[1:]] == [
        'first in the sheet on 02-10',
        'second in the sheet on 02-10',
    ]
    # The list given keeps its order.
    assert [t.date for t in sheet] == ['2024-02-10', '2024-01-10', '2024-02-10']
