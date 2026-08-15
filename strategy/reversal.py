"""短期反转策略"""
import pandas as pd
from strategy.base import Strategy


class ReversalStrategy(Strategy):
    @property
    def name(self) -> str:
        return '短期反转'

    @property
    def strategy_number(self) -> int:
        return 8

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        # 取负：跌幅最大 → 信号最高
        return -df['momentum_5']
