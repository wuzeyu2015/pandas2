"""测试策略注册表和基本信号计算"""
import pandas as pd
import numpy as np
import pytest
from strategy.registry import get_strategy, get_all_strategies


class TestRegistry:
    def test_get_all_strategies(self):
        """注册表应包含 8 个策略"""
        all_s = get_all_strategies()
        assert len(all_s) == 8

    def test_strategy_numbers(self):
        """策略编号应为 5-12"""
        nums = sorted(s.strategy_number for s in get_all_strategies())
        assert nums == [5, 6, 7, 8, 9, 10, 11, 12]

    def test_get_strategy(self):
        """按编号获取策略"""
        s = get_strategy(5)
        assert s.name == '动量选股'

    def test_get_strategy_invalid(self):
        """无效编号应抛 KeyError"""
        with pytest.raises(KeyError):
            get_strategy(99)


class TestStrategySignals:
    """用合成数据测试各策略的信号计算"""

    @pytest.fixture
    def df(self):
        """合成 3 只股票 × 100 天的 MultiIndex 数据"""
        np.random.seed(42)
        stocks = ['600519.XSHG', '000858.XSHE', '000001.XSHE']
        dates = pd.date_range('2026-01-01', periods=100, freq='B')
        index = pd.MultiIndex.from_product([dates, stocks], names=['date', 'stock'])

        data = {
            'close': np.random.randn(len(index)) * 10 + 100,
            'momentum_20': np.random.randn(len(index)) * 0.1,
            'lowvol_20': np.random.randn(len(index)) * 0.01 - 0.02,
            'multi_score': np.random.randn(len(index)),
            'momentum_5': np.random.randn(len(index)) * 0.05,
            'oversold_score': np.random.randn(len(index)) * 0.5,
            'bb_z_20': np.random.randn(len(index)),
            'bias_20': np.random.randn(len(index)) * 0.1,
            'rsi_6': np.random.randn(len(index)) * 20 + 50,
            'dd_20': np.random.randn(len(index)) * 0.1 + 0.1,
            'trend_pullback_score': np.random.choice(
                [np.nan] + list(np.random.randn(10) * 0.5), size=len(index)),
        }
        df = pd.DataFrame(data, index=index)
        return df

    def test_momentum_signal(self, df):
        """动量选股：信号来自 momentum_20"""
        s = get_strategy(5)
        signal = s.compute_signal(df)
        assert isinstance(signal, pd.Series)
        assert len(signal) == len(df)

    def test_lowvol_signal(self, df):
        """低波动选股：信号来自 lowvol_20"""
        s = get_strategy(6)
        signal = s.compute_signal(df)
        assert isinstance(signal, pd.Series)

    def test_reversal_signal(self, df):
        """短期反转：信号为 -momentum_5（取负后越高越好）"""
        s = get_strategy(8)
        signal = s.compute_signal(df)
        # 反转取负后，momentum_5 最负的股票应得到最高分
        assert isinstance(signal, pd.Series)

    def test_oversold_backtest_filter(self, df):
        """超跌反弹回测：阈值过滤"""
        s = get_strategy(9)
        dates = sorted(df.index.get_level_values('date').unique())
        rebalance_dates = pd.Series(dates).groupby(
            pd.DatetimeIndex(dates).to_period('M')).last().tolist()
        signal = s.compute_signal_for_backtest(df, rebalance_dates)
        assert isinstance(signal, pd.Series)
        assert len(signal) == len(df)

    def test_value_strategy(self, df):
        """价值选股：需要 fundamentals.pkl，信号为 stock-only 索引"""
        s = get_strategy(11)
        signal = s.compute_signal(df)
        # 如果 fundamentals.pkl 缺失，返回空 Series
        assert isinstance(signal, pd.Series)
