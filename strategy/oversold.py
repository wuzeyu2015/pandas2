"""超跌反弹策略（含每期阈值过滤）"""
import pandas as pd
import numpy as np
from strategy.base import Strategy


class OversoldStrategy(Strategy):
    @property
    def name(self) -> str:
        return '超跌反弹'

    @property
    def strategy_number(self) -> int:
        return 9

    # 默认选股参数
    @property
    def default_max_stocks(self) -> int:
        return 500

    @property
    def default_stop_loss_pct(self) -> float:
        return 0.10

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        """实时选股：直接返回分数"""
        return df['oversold_score']

    def compute_signal_for_backtest(self, df: pd.DataFrame,
                                     rebalance_dates: list) -> pd.Series:
        """
        回测：每个调仓日做阈值过滤。
        条件: bias_20 < -0.05 AND rsi_6 < 30 AND dd_20 > 0.15
        """
        signal_df = pd.DataFrame(0.0, index=df.index, columns=['signal'])
        for dt in rebalance_dates:
            sub = df[df.index.get_level_values('date') == dt]
            if sub.empty:
                continue
            mask = (sub['bias_20'] < -0.05) & (sub['rsi_6'] < 30) & (sub['dd_20'] > 0.15)
            for idx, score_val in zip(sub.index[mask], sub.loc[mask, 'oversold_score']):
                signal_df.loc[idx, 'signal'] = score_val
        return signal_df['signal']
