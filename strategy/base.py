"""策略抽象基类"""
from abc import ABC, abstractmethod
import pandas as pd


class Strategy(ABC):
    """选股策略基类。所有策略遵循"信号越高越值得买入"的约定。"""

    @property
    @abstractmethod
    def name(self) -> str:
        """策略中文名，如 '动量选股'"""

    @property
    @abstractmethod
    def strategy_number(self) -> int:
        """策略编号 (5-12)"""

    @abstractmethod
    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        """
        计算信号值。

        返回:
            MultiIndex(date, stock) Series 或 stock-only Index Series（如价值选股）
        约定: 返回值越高 → 越值得买入
        """

    def compute_signal_for_backtest(self, df: pd.DataFrame,
                                     rebalance_dates: list) -> pd.Series:
        """
        回测专用的信号计算（默认委托给 compute_signal）。

        覆盖此方法用于需要在每个调仓日做额外处理的策略
        （如超跌反弹的每期阈值过滤）。
        """
        return self.compute_signal(df)

    def backtest_defaults(self) -> dict:
        """回测默认参数（可覆写）。"""
        return {'max_stocks': 300, 'stop_loss_pct': 0.0, 'stop_loss_atr': None}

    def display_picks(self, picks: list, prices: pd.DataFrame, df: pd.DataFrame = None):
        """
        展示选股结果。默认用通用表格。

        覆盖此方法用于展示策略特有的因子明细列
        （如超跌反弹的乖离率/RSI/回撤）。
        """
        from core.report import Reporter
        Reporter.print_latest_picks(picks, prices, self.name)
