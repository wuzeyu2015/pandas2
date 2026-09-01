"""超跌反弹策略（含每期阈值过滤）"""
import pandas as pd
from strategy.base import Strategy
from common import get_stock_name
from factor.tools import cross_zscore


class OversoldStrategy(Strategy):
    @property
    def name(self) -> str:
        return '超跌反弹'

    @property
    def strategy_number(self) -> int:
        return 9

    def backtest_defaults(self) -> dict:
        """回测默认参数：扩大股票池 + 固定 10% 止损"""
        return {'max_stocks': 500, 'stop_loss_pct': 0.10, 'stop_loss_atr': 0}

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        """超跌合成: zscore(-bias_20) + zscore(-rsi_6) + zscore(dd_20), 每日横截面"""
        return (-cross_zscore(df, 'bias_20') -
                cross_zscore(df, 'rsi_6') +
                cross_zscore(df, 'dd_20'))

    def compute_signal_for_backtest(self, df: pd.DataFrame,
                                     rebalance_dates: list) -> pd.Series:
        """
        回测：阈值过滤 (引擎只读调仓日, 向量化结果等价于逐日过滤)。
        条件: bias_20 < -0.05 AND rsi_6 < 30 AND dd_20 > 0.15
        """
        base = self.compute_signal(df)
        mask = ((df['bias_20'] < -0.05) &
                (df['rsi_6'] < 30) &
                (df['dd_20'] > 0.15))
        return base.where(mask)

    def display_picks(self, picks: list, prices: pd.DataFrame, df: pd.DataFrame = None):
        """展示超跌反弹：乖离率/RSI/回撤因子明细"""
        if df is None or not picks:
            from core.report import Reporter
            Reporter.print_latest_picks(picks, prices, self.name)
            return

        last = df.index.get_level_values('date').max()
        sub = df[df.index.get_level_values('date') == last]
        factors = pd.DataFrame({
            'bias': sub['bias_20'].droplevel('date'),
            'rsi': sub['rsi_6'].droplevel('date'),
            'dd': sub['dd_20'].droplevel('date'),
        }).dropna()
        # 合成得分由策略自算 (oversold_score 已不在因子缓存中)
        scores = self.compute_signal(df)
        scores = scores[scores.index.get_level_values('date') == last].droplevel('date').dropna()

        if scores.empty:
            print("  当前无满足条件的超跌反弹标的")
            bias_only = factors[factors['bias'] < -0.05]
            if not bias_only.empty:
                print(f"  乖离率<-5% 的股票有 {len(bias_only)} 只，但 RSI 或回撤条件未满足")
                print(f"  最超跌的前5只:")
                for s in bias_only.nsmallest(5, 'bias').index:
                    r = bias_only.loc[s]
                    print(f"    {s:>12} {get_stock_name(s):>8}  "
                          f"乖离率 {r['bias']*100:+.1f}%  RSI {r['rsi']:.1f}  "
                          f"回撤 {r['dd']*100:.1f}%")
            return

        print(f"\n  {'排名':>4} {'代码':>12} {'名称':>10} {'收盘价':>8} "
              f"{'乖离率':>8} {'RSI':>6} {'回撤':>8} {'得分':>8}")
        print("  " + "-" * 70)
        for i, (s, sc) in enumerate(picks, 1):
            r = factors.loc[s]
            cp = prices[s].iloc[-1] if s in prices.columns else 0
            print(f"  {i:>4} {s:>12} {get_stock_name(s):>10} {cp:>8.2f} "
                  f"{r['bias']*100:>+7.1f}% {r['rsi']:>5.1f} {r['dd']*100:>5.1f}% {sc:>8.2f}")
        print()
