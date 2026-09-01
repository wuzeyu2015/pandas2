"""价值选股策略（基本面数据）"""
import pandas as pd
from strategy.base import Strategy
from common import get_stock_name
from factor.value import load_fundamentals, calc_pb_roe, calc_pb_div


class ValueStrategy(Strategy):
    def __init__(self, mode='pb_roe'):
        self._mode = mode
        self._pb = {}
        self._roe = {}
        self._div = {}

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def name(self) -> str:
        return '价值选股' if self._mode == 'pb_roe' else '破净高股息'

    @property
    def strategy_number(self) -> int:
        return 11

    def backtest_defaults(self) -> dict:
        return {'max_stocks': 500, 'stop_loss_pct': 0.0, 'stop_loss_atr': None}

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        """计算 PB-ROE / PB-股息 得分，并缓存基本面数据供展示用"""
        stocks = df.index.get_level_values('stock').unique().tolist()
        prices = df['close'].unstack('stock')
        self._pb, self._roe, self._div = load_fundamentals(
            stocks, prices, need_div=(self._mode == 'pb_div'))
        if self._mode == 'pb_div':
            return calc_pb_div(stocks, self._pb, self._div)
        return calc_pb_roe(stocks, self._pb, self._roe)

    def display_picks(self, picks: list, prices: pd.DataFrame, df: pd.DataFrame = None):
        """展示价值选股：PB / ROE / 股息率 明细"""
        if not picks:
            from core.report import Reporter
            Reporter.print_latest_picks(picks, prices, self.name)
            return

        # 确保基本面数据已加载（若未经过 compute_signal）
        if not self._pb and df is not None:
            stocks = df.index.get_level_values('stock').unique().tolist()
            self._pb, self._roe, self._div = load_fundamentals(
                stocks, prices, need_div=(self._mode == 'pb_div'))

        print(f"\n{'排名':>4} {'代码':>12} {'名称':>10} {'收盘价':>8} {'得分':>10}")
        print("-" * 50)
        for i, (stock, score) in enumerate(picks, 1):
            name_str = get_stock_name(stock)
            close = prices[stock].iloc[-1] if stock in prices.columns else 0
            pb = self._pb.get(stock, 0)
            roe = self._roe.get(stock, 0)
            extra = f"  PB={pb:.2f}"
            if self._mode == 'pb_roe' and roe:
                extra += f"  ROE={roe:.1f}%"
            if self._mode == 'pb_div':
                div_out = self._div.get(stock, 0)
                extra += f"  股息率={div_out:.2f}%" if div_out else ""
            print(f"{i:>4} {stock:>12} {name_str:>10} {close:>8.2f} {score:>10.4f}{extra}")
        print()
