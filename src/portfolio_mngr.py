from datetime import datetime
from typing import Tuple

from src import performance
from src.holdings import holdings
from src.transactions import Transactions

# Price target -> multiple of the break-even price.
PRICE_TARGETS = {
    'price25': 1.25,
    'price50': 1.50,
    'price75': 1.75,
    'price100': 2.00,
    'price150': 2.50,
}

# A holding's figures, in the order portfolio.csv lists them.
HOLDING_COLUMNS = [
    'exchange',
    'amount',
    'value',
    'spending',
    'spending_percent',
    'profit_net',
    'profit_percent',
    'current_price',
    'break_even_price',
    *PRICE_TARGETS,
    'realized_profit',
]


class Portfolio:
    """The CLI's figures, in the shapes its files, report and snapshot read.

    The figures come from X12's parts, each with its method in its module: the ledger
    (src/ledger.py), the cost basis (src/cost_basis.py), the holdings (src/holdings.py) and the
    performance (src/performance.py). Prices are already in the default currency
    (src/currency.py).
    """

    def __init__(
        self, transactions: Transactions, market_data: dict, is_quiet: bool = False
    ) -> None:
        self.transactions = transactions
        self.portfolio = {}
        self.total = {
            'value': 0,
            'spending': 0,
            'profit_net': 0,
            'profit_percent': 0,
            'realized_profit': 0,
            'cash_out': 0,
            'time_interval_days': 0,
            'time_interval_months': 0,
            'time_interval_years': 0,
            'avg_day_roi': 0,
            'avg_month_roi': 0,
            'avg_year_roi': 0,
        }
        self.market_data = market_data
        self.wallet_fees = {}
        self.is_quiet = is_quiet

    def calculate(self) -> Tuple[dict, dict]:
        for symbol, held in holdings(self.transactions.get()).items():
            basis = held.basis
            self.total['realized_profit'] += basis.realized_profit
            if basis.quantity == 0:
                continue
            current_price = self.market_data[symbol]['price']
            now = performance.worth(basis.quantity, basis.cost, current_price)
            holding = dict.fromkeys(HOLDING_COLUMNS, 0) | {
                'exchange': held.exchange,
                'amount': basis.quantity,
                'value': now.value,
                'spending': basis.cost,
                'profit_net': now.profit,
                'profit_percent': now.profit_percent,
                'current_price': current_price,
                'break_even_price': basis.break_even_price,
                'realized_profit': basis.realized_profit,
            }
            for target, factor in PRICE_TARGETS.items():
                holding[target] = holding['break_even_price'] * factor
            self.portfolio[symbol] = holding
            self.total['value'] += holding['value']
            self.total['spending'] += holding['spending']

        for holding in self.portfolio.values():
            holding['spending_percent'] = (
                holding['spending'] / self.total['spending'] * 100
                if self.total['spending'] != 0
                else 0
            )

        if not self.is_quiet:
            for p in self.portfolio:
                print(f'{p}:')
                for pp in self.portfolio[p]:
                    print(f'\t{pp}: {self.portfolio[p][pp]}')
        self.total['profit_net'] = self.total['value'] - self.total['spending']
        self.total['profit_percent'] = performance.profit_percent(
            self.total['profit_net'], self.total['spending']
        )
        self.total['cash_out'] = self.total['value'] * 0.95
        trades = self.transactions.get()
        if trades:
            returns = performance.average_returns(
                self.total['profit_percent'],
                min(datetime.strptime(trade.date, '%Y-%m-%d') for trade in trades).date(),
                datetime.today().date(),
            )
            self.total['time_interval_days'] = returns.days
            self.total['time_interval_months'] = returns.months
            self.total['time_interval_years'] = returns.years
            self.total['avg_day_roi'] = returns.per_day
            self.total['avg_month_roi'] = returns.per_month
            self.total['avg_year_roi'] = returns.per_year

        if not self.is_quiet:
            print('Portfolio:')
            for tot in self.total:
                print(f'\t\t{tot.capitalize()}: ', self.total[tot])
        return self.portfolio, self.total

    def compute_spending_history(self) -> dict:
        return performance.monthly_spending(self.transactions.get())

    def get_entry_points_months(self) -> dict:
        return performance.entry_points(self.transactions.get())

    def compute_historical_valuation(self, historical_dict: dict) -> dict:
        """The market value of the holdings at the end of each month, up to this month."""
        return performance.month_end_valuation(
            self.transactions.get(), historical_dict, self.market_data, datetime.today().date()
        )

    def convert_dicts_to_lists(self) -> Tuple[list, list, list, list, list, list]:
        spending_list = []
        profit_percent_list = []
        symbols_list = []
        for entry in self.portfolio:
            spending_list.append(self.portfolio[entry]['spending_percent'])
            profit_percent_list.append(self.portfolio[entry]['profit_percent'])
            symbols_list.append(entry)
        profit_percent_list.append(self.total['profit_percent'])
        pp_list = symbols_list.copy()
        pp_list.append('Total')
        spending_dict = self.compute_spending_history()
        months_list = [month for month in spending_dict.keys()]
        spending_per_month_list = [spending_dict[month] for month in spending_dict.keys()]
        spending_percent_per_month_list = [
            100 * euros / sum(spending_per_month_list) for euros in spending_per_month_list
        ]
        return (
            spending_list,
            profit_percent_list,
            spending_percent_per_month_list,
            symbols_list,
            pp_list,
            months_list,
        )
