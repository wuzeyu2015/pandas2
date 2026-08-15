"""低波动选股策略"""
import pandas as pd
from strategy.base import Strategy


class LowVolStrategy(Strategy):
    @property
    def name(self) -> str:
        return '低波动选股'

    @property
    def strategy_number(self) -> int:
        return 6

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        return df['lowvol_20']
