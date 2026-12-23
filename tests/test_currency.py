import pytest

from src.currency import NoCurrency, conversion, convert_history, convert_price

# Each figure is worked out by hand in the comment beside it.


def test_each_currency_has_its_own_pair():
    assert conversion('USD', 'EUR').rate_ticker == 'USDEUR=X'
    assert conversion('CHF', 'EUR').rate_ticker == 'CHFEUR=X'
    assert conversion('EUR', 'USD').rate_ticker == 'EURUSD=X'
    # Yahoo's code and the default currency in any case.
    assert conversion('usd', 'eur').rate_ticker == 'USDEUR=X'


def test_a_minor_unit_is_converted_as_its_currency():
    pence = conversion('GBp', 'EUR')
    assert (pence.units, pence.rate_ticker) == (100, 'GBPEUR=X')
    assert conversion('ZAc', 'EUR').rate_ticker == 'ZAREUR=X'
    assert conversion('ILA', 'USD').rate_ticker == 'ILSUSD=X'


def test_the_default_currency_changes_nothing_and_its_minor_unit_is_only_divided():
    assert conversion('EUR', 'EUR').changes_nothing
    pence = conversion('GBp', 'GBP')
    assert (pence.units, pence.rate_ticker) == (100, None)
    assert not pence.changes_nothing


def test_a_currency_yahoo_does_not_give_is_never_guessed():
    with pytest.raises(NoCurrency):
        conversion('NA', 'EUR')


def test_a_price_is_converted_at_its_rate_and_its_units():
    # 130 USD at 0.92 EUR a USD is 119.6 EUR.
    assert convert_price(130, 0.92, 1) == pytest.approx(119.6)
    # 2500 pence is 25 GBP, at 1.15 EUR a GBP 28.75 EUR.
    assert convert_price(2500, 1.15, 100) == pytest.approx(28.75)
    # 2500 pence into GBP: 25.
    assert convert_price(2500, 1, 100) == 25


def test_each_close_takes_the_rate_with_its_key_or_else_the_current_rate():
    # Lite history, by month: January has a rate close, 0.9, and February none, so it takes
    # the current rate, 0.92. 100 * 0.9 = 90, 110 * 0.92 = 101.2.
    assert convert_history({'jan24': 100, 'feb24': 110}, {'jan24': 0.9}, 0.92, 1) == pytest.approx(
        {'jan24': 90, 'feb24': 101.2}
    )
    # Full history, by day: 10 * 1.1 = 11 on the 28th, and the 30th takes 1.2: 12.
    assert convert_history(
        {'2024-06-28': 10, '2024-06-30': 10}, {'2024-06-28': 1.1}, 1.2, 1
    ) == pytest.approx({'2024-06-28': 11, '2024-06-30': 12})


def test_a_history_keeps_its_order_and_the_history_given_is_unchanged():
    history = {'feb24': 2000, 'jan24': 1000}
    # Pence at 1.1: 2000 / 100 * 1.1 = 22, 1000 / 100 * 1.1 = 11.
    converted = convert_history(history, {}, 1.1, 100)
    assert list(converted) == ['feb24', 'jan24']
    assert converted == pytest.approx({'feb24': 22, 'jan24': 11})
    assert history == {'feb24': 2000, 'jan24': 1000}
