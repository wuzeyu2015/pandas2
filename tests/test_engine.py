"""测试回测引擎 — 合成数据"""
import pandas as pd
import numpy as np
import pytest
from core.engine import BacktestEngine
from strategy.registry import get_strategy


@pytest.fixture
def synthetic_df():
    """合成 3 只股票 × 60 天的回测数据"""
    np.random.seed(42)
    stocks = ['600519.XSHG', '000858.XSHE', '000001.XSHE']
    dates = pd.date_range('2026-04-01', periods=60, freq='B')
    index = pd.MultiIndex.from_product([dates, stocks], names=['date', 'stock'])

    n = len(index)
    data = {
        'open': np.random.randn(n) * 2 + 100,
        'high': np.random.randn(n) * 2 + 102,
        'low': np.random.randn(n) * 2 + 98,
        'close': np.random.randn(n) * 5 + 100,  # 有一定波动
        'volume': np.random.randint(1_000_000, 10_000_000, n),
        'atr_14': np.random.randn(n) * 0.5 + 2.0,
        # 原始指标 (合成打分由策略自算)
        'momentum_20': np.random.randn(n) * 0.1,
        'momentum_60': np.random.randn(n) * 0.1,
        'momentum_5': np.random.randn(n) * 0.05,
        'lowvol_20': np.random.randn(n) * 0.01 - 0.02,
        'bias_20': np.random.randn(n) * 0.1,
        'rsi_6': np.random.randn(n) * 20 + 50,
        'dd_20': np.random.randn(n) * 0.1 + 0.1,
        'bb_z_20': np.random.randn(n),
        'ma_60': np.random.randn(n) * 5 + 100,
    }
    return pd.DataFrame(data, index=index)


class TestBacktestEngine:
    def test_run_default(self, synthetic_df):
        """默认运行：策略 5，top_n=1，应返回 valid BacktestResult"""
        engine = BacktestEngine(strategy_num=5, top_n=1)
        result = engine.run(synthetic_df)
        assert result.metrics['initial_cash'] == 1_000_000
        assert result.metrics['final_value'] > 0
        assert result.metrics['total_return'] != 0
        assert result.metrics['trade_count'] > 0
        assert len(result.daily_values) > 0

    def test_run_with_stop_loss(self, synthetic_df):
        """带固定百分比止损"""
        engine = BacktestEngine(strategy_num=5, top_n=1, stop_loss_pct=0.05)
        result = engine.run(synthetic_df)
        assert result.metrics['final_value'] > 0

    def test_run_with_atr_stop(self, synthetic_df):
        """带 ATR 动态止损"""
        engine = BacktestEngine(strategy_num=5, top_n=1,
                                 stop_loss_pct=0, stop_loss_atr=3.0)
        result = engine.run(synthetic_df)
        assert result.metrics['final_value'] > 0

    def test_run_multiple_strategies(self, synthetic_df):
        """多个策略都能跑通"""
        for num in [5, 6, 7, 8, 10, 12]:
            engine = BacktestEngine(strategy_num=num, top_n=1)
            result = engine.run(synthetic_df)
            assert result.metrics['final_value'] > 0

    def test_trade_record(self, synthetic_df):
        """交易记录应有买卖"""
        engine = BacktestEngine(strategy_num=5, top_n=1)
        result = engine.run(synthetic_df, verbose=False)
        trades = result.trades
        assert len(trades) > 0
        sides = [t.side for t in trades]
        assert 'buy' in sides
        assert 'sell' in sides

    def test_result_structure(self, synthetic_df):
        """BacktestResult 结构完整"""
        engine = BacktestEngine(strategy_num=5, top_n=1)
        result = engine.run(synthetic_df)
        assert hasattr(result, 'daily_values')
        assert hasattr(result, 'metrics')
        assert hasattr(result, 'latest_picks')
        assert hasattr(result, 'signals')
        assert hasattr(result, 'trades')
        assert hasattr(result, 'portfolio')
