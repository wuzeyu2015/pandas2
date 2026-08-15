"""动量选股策略"""
import pandas as pd
from strategy.base import Strategy


class MomentumStrategy(Strategy):
    @property
    def name(self) -> str:
        return '动量选股'

    @property
    def strategy_number(self) -> int:
        return 5

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        return df['momentum_20']
