"""
选股调度入口 — 策略编号 → 信号计算 → 排序输出

策略逻辑（信号计算 + 展示）统一在 strategy/ 中维护。
"""
from strategy.registry import get_strategy
from strategy.value import ValueStrategy
from core.data import data_feed
import pandas as pd


def run(strategy_num, index_code=None, top_n=10, **kwargs):
    """按策略编号运行实时选股"""
    strategy = _resolve_strategy(strategy_num, kwargs)
    if strategy is None:
        return []

    print(f"{strategy.name}")
    print("=" * 60)

    df = data_feed.fetch_universe(index_code=index_code)
    prices = df['close'].unstack('stock')

    signal = strategy.compute_signal(df)
    signal = _latest_signal(signal)
    if signal.empty:
        # 让策略有机会展示诊断信息（如超跌反弹的因子明细）
        strategy.display_picks([], prices, df)
        print()
        return []

    ranking = signal.sort_values(ascending=False)
    picks = [(s, ranking[s]) for s in ranking.head(top_n).index]
    strategy.display_picks(picks, prices, df)
    print()
    return picks


def _resolve_strategy(strategy_num, kwargs):
    """按编号解析策略。价值选股支持 mode 参数。"""
    if strategy_num == 11:
        mode = kwargs.get('mode', 'pb_roe')
        return ValueStrategy(mode=mode)
    try:
        return get_strategy(strategy_num)
    except KeyError:
        print(f"无效策略编号: {strategy_num}")
        return None


def _latest_signal(signal):
    """取 MultiIndex(date, stock) 信号的最新一天；stock-only 信号直接返回"""
    if signal.index.nlevels == 1:
        return signal.dropna()
    dates = signal.index.get_level_values('date').unique()
    signal = signal[signal.index.get_level_values('date') == dates[-1]]
    signal = signal.droplevel('date')
    return signal.dropna()
