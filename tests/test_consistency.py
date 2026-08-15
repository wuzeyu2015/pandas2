"""一致性测试

需要 data/stocks_with_factors.pkl 缓存文件。
如果缓存不存在，测试自动跳过。
"""
import os
import pandas as pd
import pytest

skip_if_no_cache = pytest.mark.skipif(
    not os.path.exists('data/stocks_with_factors.pkl'),
    reason='需要 data/stocks_with_factors.pkl 缓存文件'
)


@skip_if_no_cache
class TestDeterministic:
    """相同数据多次运行应产生相同结果"""

    @pytest.fixture
    def df(self):
        df_all = pd.read_pickle('data/stocks_with_factors.pkl')
        stocks = df_all.index.get_level_values('stock').unique().tolist()[:30]
        start = df_all.index.get_level_values('date').max() - pd.Timedelta(days=60)
        df = df_all[df_all.index.get_level_values('stock').isin(stocks)]
        df = df[df.index.get_level_values('date') >= start]
        return df

    def test_deterministic_momentum(self, df):
        from core.engine import BacktestEngine
        r1 = BacktestEngine(strategy_num=5, top_n=1).run(df)
        r2 = BacktestEngine(strategy_num=5, top_n=1).run(df)
        assert (r1.daily_values['value'] - r2.daily_values['value']).abs().max() < 1e-4

    def test_deterministic_stop_loss(self, df):
        from core.engine import BacktestEngine
        r1 = BacktestEngine(strategy_num=5, top_n=1, stop_loss_pct=0.05).run(df)
        r2 = BacktestEngine(strategy_num=5, top_n=1, stop_loss_pct=0.05).run(df)
        assert (r1.daily_values['value'] - r2.daily_values['value']).abs().max() < 1e-4

    def test_deterministic_nontrivial(self, df):
        """多个策略确定性验证"""
        from core.engine import BacktestEngine
        for num in [6, 7, 8, 10, 12]:
            r1 = BacktestEngine(strategy_num=num, top_n=1).run(df)
            r2 = BacktestEngine(strategy_num=num, top_n=1).run(df)
            diff = (r1.daily_values['value'] - r2.daily_values['value']).abs().max()
            assert diff < 1e-4, f'策略{num} 结果不一致: diff={diff}'
