"""多因子选股策略"""
import pandas as pd
from strategy.base import Strategy
from factor.tools import cross_zscore


class MultiFactorStrategy(Strategy):
    @property
    def name(self) -> str:
        return '多因子选股'

    @property
    def strategy_number(self) -> int:
        return 7

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        """动量 + 低波动 每日横截面 zscore 等权平均 (同行=传入 df 的股票池)"""
        return (cross_zscore(df, 'momentum_20') + cross_zscore(df, 'lowvol_20')) / 2
