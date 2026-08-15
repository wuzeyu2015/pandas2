"""多因子选股策略"""
import pandas as pd
from strategy.base import Strategy


class MultiFactorStrategy(Strategy):
    @property
    def name(self) -> str:
        return '多因子选股'

    @property
    def strategy_number(self) -> int:
        return 7

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        return df['multi_score']
