"""趋势回调策略"""
import pandas as pd
from strategy.base import Strategy
from factor.tools import cross_zscore


class TrendPullbackStrategy(Strategy):
    @property
    def name(self) -> str:
        return '趋势回调'

    @property
    def strategy_number(self) -> int:
        return 12

    def backtest_defaults(self) -> dict:
        return {'max_stocks': 500, 'stop_loss_pct': 0.0, 'stop_loss_atr': None}

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        """
        趋势向上 + 短期回调: 合成 = zscore(-momentum_5) + zscore(-bias_20),
        再套"趋势前提 + 软回调门槛", 不满足为 NaN (条件在此处可调)。

        诊断(000300, 2026-08): 硬门槛(rsi<40 等)联合命中接近 0,
        故用"趋势前提 + 软回调门槛", 再按回调深度合成分排名。
        """
        score = (-cross_zscore(df, 'momentum_5') -
                 cross_zscore(df, 'bias_20'))
        mask = ((df['close'] > df['ma_60']) &          # 中长期趋势向上
                (df['momentum_60'] > 0) &              # 60日正收益
                (df['momentum_5'] < 0))                # 近5日回调(软门槛)
        return score.where(mask)
