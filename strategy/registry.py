"""策略注册表 — 所有策略集中注册"""
from strategy.base import Strategy

_registry: dict[int, Strategy] = {}


def register(strategy: Strategy):
    """注册策略到全局注册表"""
    _registry[strategy.strategy_number] = strategy


def get_strategy(num: int) -> Strategy:
    """按编号获取策略实例"""
    s = _registry.get(num)
    if s is None:
        raise KeyError(f'未知策略编号: {num}')
    return s


def get_all_strategies() -> list[Strategy]:
    """获取所有已注册策略"""
    return list(_registry.values())


# ─── 自动注册所有策略 ──────────────────────────────────
from strategy.momentum import MomentumStrategy
from strategy.lowvol import LowVolStrategy
from strategy.multi import MultiFactorStrategy
from strategy.reversal import ReversalStrategy
from strategy.oversold import OversoldStrategy
from strategy.meanrevert import MeanRevertStrategy
from strategy.value import ValueStrategy
from strategy.trend_pullback import TrendPullbackStrategy

register(MomentumStrategy())
register(LowVolStrategy())
register(MultiFactorStrategy())
register(ReversalStrategy())
register(OversoldStrategy())
register(MeanRevertStrategy())
register(ValueStrategy(mode='pb_roe'))
register(TrendPullbackStrategy())
