"""Month keys: the short keys like 'jan24' that monthly figures and lite history are keyed by.

Moved from src/portfolio_mngr.py for X12, unchanged. src/market_mngr.py keeps its own copy of
convert_date_to_short_str until Phase 2 merges the two (tests/test_month_key.py pins both).
"""

from datetime import date, datetime


def history_key_date(key: str) -> date:
    """The day a price-history key stands for.

    Full (daily) history is keyed YYYY-MM-DD. Lite history is keyed by month keys like 'jan24',
    which stand for the 1st of their month.
    """
    try:
        return datetime.strptime(key, '%Y-%m-%d').date()
    except ValueError:
        month = [convert_date_to_short_str(month=m) for m in range(1, 13)].index(key[:3]) + 1
        return date(2000 + int(key[3:]), month, 1)


def convert_date_to_short_str(**kwargs) -> str:
    months = [
        'January',
        'February',
        'March',
        'April',
        'May',
        'June',
        'July',
        'August',
        'September',
        'October',
        'November',
        'December',
    ]
    month = kwargs.get('month', None)
    year = kwargs.get('year', None)
    date = kwargs.get('date', None)
    if month is not None and (month < 1 or month > 12):
        return ''
    if month is None and year is None:
        if date is not None:
            month = date.month
            year = date.year
            if month < 1 or month > 12:
                return ''
            return months[month - 1][:3].lower() + str(year)[2:]
    elif month is not None and year is None:
        return months[month - 1][:3].lower()
    elif month is None and year is not None:
        return str(year)[2:]
    else:
        return months[month - 1][:3].lower() + str(year)[2:]
