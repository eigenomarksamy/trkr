import pytest

from src.holdings import holdings
from src.transactions import Transaction

# Each figure is worked out by hand in the comment beside it.


def trade(kind, date, symbol, quantity, price, fees=0, ex_rate=1, ex_fees=0, exchange='XAMS'):
    return Transaction(
        {
            'type': kind,
            'date': date,
            'quantity': quantity,
            'fees': fees,
            'price': price,
            'currency': 'EUR',
            'symbol': symbol,
            'exchange': exchange,
            'platform': 'broker-x',
            'ex_rate': ex_rate,
            'ex_fees': ex_fees,
        }
    )


def test_each_symbol_is_walked_through_its_own_cost_basis():
    held = holdings(
        [
            trade('buy', '2024-01-10', 'AAA', 10, 20, fees=2),
            trade('buy', '2024-02-20', 'BBB', 4, 50, fees=1, ex_rate=1.25, ex_fees=1),
            trade('buy', '2024-03-05', 'AAA', 5, 30, fees=2),
            trade('sell', '2024-04-01', 'BBB', 2, 60, ex_rate=1.25),
        ]
    )
    # AAA: 202 + 152 = 354 for 15.
    assert (held['AAA'].basis.quantity, held['AAA'].basis.cost) == (15, pytest.approx(354))
    # BBB: 202 / 1.25 = 161.6 for 4. The sell raises 120 / 1.25 = 96 for 2 of the 4, which
    # carry 80.8: it makes 15.2 and leaves 80.8 for 2.
    bbb = held['BBB'].basis
    assert (bbb.quantity, bbb.cost) == (2, pytest.approx(80.8))
    assert bbb.realized_profit == pytest.approx(15.2)


def test_holdings_are_in_the_order_of_their_first_trades():
    # The sheet lists BBB first, but AAA was traded first.
    held = holdings(
        [trade('buy', '2024-02-01', 'BBB', 1, 10), trade('buy', '2024-01-01', 'AAA', 1, 10)]
    )
    assert list(held) == ['AAA', 'BBB']


def test_a_sell_counts_after_the_buys_before_it_whatever_the_rows_order():
    held = holdings(
        [trade('sell', '2024-02-10', 'A', 4, 15), trade('buy', '2024-01-10', 'A', 10, 10)]
    )
    # 4 of 10 carry 40, sold for 60: +20, and 6 left for 60.
    assert held['A'].basis.realized_profit == pytest.approx(20)
    assert (held['A'].basis.quantity, held['A'].basis.cost) == (6, pytest.approx(60))


def test_a_sold_out_symbol_keeps_its_holding_with_nothing_in_it():
    held = holdings(
        [trade('buy', '2024-01-10', 'A', 10, 10), trade('sell', '2024-02-10', 'A', 10, 13)]
    )
    # 100 cost, 130 raised.
    assert (held['A'].basis.quantity, held['A'].basis.cost) == (0, 0)
    assert held['A'].basis.realized_profit == pytest.approx(30)


def test_the_exchange_is_the_first_trades():
    held = holdings(
        [
            trade('buy', '2024-01-10', 'A', 1, 10, exchange='XAMS'),
            trade('buy', '2024-02-10', 'A', 1, 10, exchange='XETR'),
        ]
    )
    assert held['A'].exchange == 'XAMS'


def test_a_row_of_another_type_moves_nothing():
    # Pins today's behaviour: the CLI reads any type and skips what isn't a buy or a sell, so a
    # dividend row only opens an empty holding.
    held = holdings(
        [trade('dividend', '2024-01-10', 'A', 1, 5), trade('buy', '2024-02-10', 'B', 2, 10)]
    )
    assert list(held) == ['A', 'B']
    assert (held['A'].basis.quantity, held['A'].basis.cost) == (0, 0)
    assert held['A'].basis.realized_profit == 0


def test_selling_more_than_is_held_is_an_input_error_naming_the_trade(capsys):
    with pytest.raises(Exception, match='^400$'):
        holdings(
            [trade('buy', '2024-01-10', 'A', 10, 10), trade('sell', '2024-02-10', 'A', 11, 10)]
        )
    assert 'the sell of 11.0 A on 2024-02-10 is more than the 10.0 held.' in capsys.readouterr().out


def test_the_trades_given_keep_their_order():
    trades = [trade('buy', '2024-02-01', 'B', 1, 10), trade('buy', '2024-01-01', 'A', 1, 10)]
    holdings(trades)
    assert [t.symbol for t in trades] == ['B', 'A']
