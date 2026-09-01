"""测试 Portfolio 类"""
import pytest
import pandas as pd
import numpy as np
from core.portfolio import Portfolio, Position, Trade


class TestPortfolio:
    def test_initial_state(self):
        """初始化：现金 1M，无持仓，无交易"""
        p = Portfolio(1_000_000.0)
        assert p.cash == 1_000_000.0
        assert p.position_count == 0
        assert len(p.trades) == 0

    def test_buy(self):
        """买入：现金减少，持仓增加"""
        p = Portfolio(1_000_000.0)
        date = pd.Timestamp('2026-01-15')
        shares = p.buy('600519.XSHG', 100.0, 50_000.0, date)
        assert shares == 500.0  # 50000 / 100
        assert abs(p.cash - 950_000.0) < 0.01
        assert p.position_count == 1

    def test_sell_all(self):
        """全仓卖出：现金恢复，持仓消失"""
        p = Portfolio(1_000_000.0)
        date = pd.Timestamp('2026-01-15')
        p.buy('600519.XSHG', 100.0, 50_000.0, date)
        sell_date = pd.Timestamp('2026-02-15')
        proceeds = p.sell_all('600519.XSHG', 110.0, sell_date)
        # 500 shares * 110 = 55000
        assert abs(proceeds - 55_000.0) < 0.01
        assert p.position_count == 0

    def test_sell_partial(self):
        """部分卖出：剩余持仓正确"""
        p = Portfolio(1_000_000.0)
        date = pd.Timestamp('2026-01-15')
        p.buy('600519.XSHG', 100.0, 50_000.0, date)  # 500 shares at 100
        sell_date = pd.Timestamp('2026-01-20')
        proceeds = p.sell('600519.XSHG', 110.0, 200, sell_date)
        assert abs(proceeds - 22_000.0) < 0.01  # 200 * 110
        assert p.position_count == 1
        assert abs(p.positions['600519.XSHG'].shares - 300) < 0.01
        # 剩余成本 = 50000 * (300/500) = 30000
        assert abs(p.positions['600519.XSHG'].cost - 30_000.0) < 0.01

    def test_total_value(self):
        """总资产计算"""
        p = Portfolio(1_000_000.0)
        date = pd.Timestamp('2026-01-15')
        p.buy('600519.XSHG', 100.0, 50_000.0, date)  # 500 shares
        prices = pd.Series({'600519.XSHG': 110.0})
        # 现金: 950000 + 市值: 500*110 = 55000 → 1,005,000
        tv = p.total_value(prices)
        assert abs(tv - 1_005_000.0) < 0.01

    def test_stop_loss(self):
        """止损卖出记录 reason"""
        p = Portfolio(1_000_000.0)
        date = pd.Timestamp('2026-01-15')
        p.buy('600519.XSHG', 100.0, 50_000.0, date)  # 500 shares
        sell_date = pd.Timestamp('2026-01-20')
        p.sell_all('600519.XSHG', 110.0, sell_date, reason='stop_loss')
        assert p.trades[-1].reason == 'stop_loss'

    def test_total_value_keeps_missing_stock(self):
        """总价值计算时不删除持仓 (停牌由引擎用 ffill 价格估值, 市值暂不计)"""
        p = Portfolio(1_000_000.0)
        date = pd.Timestamp('2026-01-15')
        p.buy('000002.XSHE', 10.0, 50_000.0, date)
        # 不包含 000002 的 prices → 持仓保留, 该股市值不计
        prices = pd.Series({'other': 100.0})
        tv = p.total_value(prices)
        assert p.position_count == 1
        assert abs(tv - 950_000.0) < 0.01

    def test_multiple_buys(self):
        """多次买入独立持仓"""
        p = Portfolio(1_000_000.0)
        dt = pd.Timestamp('2026-01-15')
        p.buy('A', 100.0, 50_000.0, dt)
        p.buy('B', 50.0, 30_000.0, dt)
        assert p.position_count == 2
        assert abs(p.cash - 920_000.0) < 0.01
        prices = pd.Series({'A': 110.0, 'B': 55.0})
        # 500*110 + 600*55 + 920000 = 55000 + 33000 + 920000 = 1,008,000
        tv = p.total_value(prices)
        assert abs(tv - 1_008_000.0) < 0.01
