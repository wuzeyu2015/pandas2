"""组合/仓位管理"""
from dataclasses import dataclass, field
from typing import Optional
import pandas as pd
import numpy as np


@dataclass
class Position:
    """单个股票持仓"""
    shares: float
    cost: float  # 总成本（元）

    @property
    def avg_price(self) -> float:
        return self.cost / self.shares if self.shares > 0 else 0.0

    def market_value(self, price: float) -> float:
        return self.shares * price

    def unrealized_pnl(self, price: float) -> float:
        return self.market_value(price) - self.cost

    def unrealized_pnl_pct(self, price: float) -> float:
        return (self.unrealized_pnl(price) / self.cost * 100) if self.cost > 0 else 0.0


@dataclass
class Trade:
    """单笔成交"""
    date: pd.Timestamp
    stock: str
    side: str                    # 'buy' / 'sell'
    price: float
    shares: float
    value: float                 # shares * price
    pnl: Optional[float] = None  # 卖出时才计算
    pnl_pct: Optional[float] = None
    reason: str = ''             # 'rebalance' / 'stop_loss'


class Portfolio:
    """账户：现金 + 持仓 + 交易记录"""

    def __init__(self, initial_cash: float = 1_000_000.0):
        self._cash: float = initial_cash
        self._initial_cash: float = initial_cash
        self._positions: dict[str, Position] = {}
        self._trades: list[Trade] = []

    # ─── 属性 ──────────────────────────────────

    @property
    def cash(self) -> float:
        return self._cash

    @property
    def positions(self) -> dict[str, Position]:
        return dict(self._positions)

    @property
    def trades(self) -> list[Trade]:
        return list(self._trades)

    @property
    def position_count(self) -> int:
        return len(self._positions)

    def has_position(self, stock: str) -> bool:
        return stock in self._positions

    # ─── 操作 ──────────────────────────────────

    def buy(self, stock: str, price: float, value: float,
            date: pd.Timestamp, reason: str = '') -> float:
        """买入。返回买入股数。"""
        if price <= 0 or value <= 0:
            return 0.0
        shares = value / price
        if self._cash < value:
            shares = self._cash / price
            value = self._cash
        self._cash -= value
        self._positions[stock] = Position(shares=shares, cost=value)
        self._trades.append(Trade(date, stock, 'buy', price, shares, value, reason=reason))
        return shares

    def sell(self, stock: str, price: float, shares: float,
             date: pd.Timestamp, reason: str = '') -> float:
        """卖出指定数量。返回现金收入。"""
        pos = self._positions.get(stock)
        if pos is None or shares <= 0:
            return 0.0
        sell_shares = min(shares, pos.shares)
        sell_value = sell_shares * price
        # 按比例计算成本
        sell_cost = pos.cost * (sell_shares / pos.shares)
        pnl = sell_value - sell_cost
        pnl_pct = (pnl / sell_cost * 100) if sell_cost > 0 else 0.0

        self._cash += sell_value
        pos.shares -= sell_shares
        pos.cost -= sell_cost

        if pos.shares <= 1e-8:
            del self._positions[stock]

        self._trades.append(Trade(date, stock, 'sell', price, sell_shares, sell_value,
                                  pnl, pnl_pct, reason))
        return sell_value

    def sell_all(self, stock: str, price: float,
                 date: pd.Timestamp, reason: str = '') -> float:
        """清仓某股票。返回现金收入。"""
        pos = self._positions.get(stock)
        if pos is None:
            return 0.0
        return self.sell(stock, price, pos.shares, date, reason)

    # ─── 估值 ──────────────────────────────────

    def total_value(self, prices: pd.Series) -> float:
        """现金 + 所有持仓市值。prices: stock → price"""
        mv = 0.0
        for s, p in list(self._positions.items()):
            if s in prices.index and pd.notna(prices[s]):
                mv += p.shares * prices[s]
            else:
                del self._positions[s]
        return self._cash + mv

    def summary(self, current_value: float) -> dict:
        """返回 metrics dict（与旧 simulate_rebalance 格式一致）"""
        total_ret = current_value / self._initial_cash - 1
        return {
            'initial_cash': self._initial_cash,
            'final_value': current_value,
            'total_return': total_ret * 100,
            'trade_count': len([t for t in self._trades if t.side == 'sell']),
        }
