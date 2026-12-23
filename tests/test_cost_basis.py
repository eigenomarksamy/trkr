import pytest

from src.cost_basis import METHOD, AverageCost, Oversold

# Each figure is worked out by hand in the comment beside it. Money is in the default currency.


def test_the_method_is_average_cost():
    assert METHOD == 'average cost'


def test_buys_add_up_and_the_break_even_is_their_average_cost():
    basis = AverageCost()
    basis.buy(10, 100)
    basis.buy(10, 200)
    # 20 shares for 300: 15 a share.
    assert (basis.quantity, basis.cost, basis.realized_profit) == (20, 300, 0)
    assert basis.break_even_price == 15


def test_a_sell_takes_off_the_average_cost_of_what_it_sells():
    basis = AverageCost()
    basis.buy(10, 100)
    basis.buy(10, 200)
    # 5 of the 20 carry 300 * 5 / 20 = 75 of the cost. Sold for 100, they made 25.
    assert basis.sell(5, 100) == pytest.approx(25)
    assert basis.quantity == 15
    assert basis.cost == pytest.approx(225)
    assert basis.realized_profit == pytest.approx(25)
    # What is left keeps its average cost: 225 / 15 = 15.
    assert basis.break_even_price == pytest.approx(15)


def test_average_cost_is_not_first_in_first_out():
    # 1 at 10, then 1 at 20: the average is 15. Selling 1 at 20 makes 5 at average cost, where
    # first in, first out would sell the one bought at 10 and make 10.
    basis = AverageCost()
    basis.buy(1, 10)
    basis.buy(1, 20)
    assert basis.sell(1, 20) == pytest.approx(5)
    assert basis.cost == pytest.approx(15)


def test_a_sell_at_a_loss():
    basis = AverageCost()
    basis.buy(10, 100)
    # 4 of 10 carry 40, sold for 32: a loss of 8.
    assert basis.sell(4, 32) == pytest.approx(-8)
    assert (basis.quantity, basis.cost) == (6, pytest.approx(60))


def test_selling_everything_leaves_exactly_nothing():
    basis = AverageCost()
    basis.buy(0.1, 10)
    basis.buy(0.2, 20)
    # 0.1 + 0.2 is 0.30000000000000004, so a sell of 0.3 is everything held: all 30 of the
    # cost goes, and it made 60 - 30 = 30.
    assert basis.sell(0.3, 60) == pytest.approx(30)
    assert basis.quantity == 0
    assert basis.cost == 0


def test_realized_profit_adds_up_over_sells():
    basis = AverageCost()
    basis.buy(10, 100)
    basis.sell(2, 30)  # 2 carry 20: +10
    basis.sell(3, 21)  # 3 of the 8 left carry 30: -9
    assert basis.realized_profit == pytest.approx(1)
    assert (basis.quantity, basis.cost) == (5, pytest.approx(50))


def test_selling_more_than_is_held_changes_nothing():
    basis = AverageCost()
    basis.buy(10, 100)
    with pytest.raises(Oversold) as error:
        basis.sell(11, 110)
    assert (error.value.quantity, error.value.held) == (11, 10)
    assert (basis.quantity, basis.cost, basis.realized_profit) == (10, 100, 0)


def test_selling_with_nothing_held_is_overselling():
    with pytest.raises(Oversold):
        AverageCost().sell(1, 10)
