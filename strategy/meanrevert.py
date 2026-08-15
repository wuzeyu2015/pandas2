"""均值回归策略"""
import pandas as pd
from strategy.base import Strategy


class MeanRevertStrategy(Strategy):
    @property
    def name(self) -> str:
        return '均值回归'

    @property
    def strategy_number(self) -> int:
        return 10

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        # 取负：最超卖（最负的 bb_z）→ 信号最高
        return -df['bb_z_20']
