"""趋势回调策略"""
import pandas as pd
from strategy.base import Strategy


class TrendPullbackStrategy(Strategy):
    @property
    def name(self) -> str:
        return '趋势回调'

    @property
    def strategy_number(self) -> int:
        return 12

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        return df['trend_pullback_score']
