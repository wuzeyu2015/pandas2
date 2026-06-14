"""
双均线交叉策略 — 金叉买入 / 死叉卖出
"""

from common import *


class MaCrossStrategy(bt.Strategy):
    params = (
        ('fast', 10),
        ('slow', 30),
        ('use_ema', False),
    )

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        ma_cls = bt.indicators.EMA if self.params.use_ema else bt.indicators.SMA
        self.ma_fast = ma_cls(self.datas[0], period=self.params.fast)
        self.ma_slow = ma_cls(self.datas[0], period=self.params.slow)
        self.crossover = bt.indicators.CrossOver(self.ma_fast, self.ma_slow)
        self.trades_log = []

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status in [order.Completed]:
            action = '买入' if order.isbuy() else '卖出'
            self.trades_log.append(f'{action} @ {order.executed.price:.2f}')
        self.order = None

    def next(self):
        if self.order:
            return
        if self.crossover[0] == 1 and not self.position:
            self.order = self.buy()
        elif self.crossover[0] == -1 and self.position:
            self.order = self.sell()

    def stop(self):
        label = 'EMA' if self.params.use_ema else 'SMA'
        trades = ', '.join(self.trades_log[-5:])  # 最近5笔
        print(f"  [{label} {self.params.fast}/{self.params.slow}] "
              f"交易: {len(self.trades_log)}笔  资金: {self.broker.getvalue():.2f}  "
              f"({(self.broker.getvalue() - self.broker.startingcash) / self.broker.startingcash * 100:+.2f}%)")
        if self.trades_log:
            print(f"  最近交易: {trades}")


if __name__ == '__main__':
    run_backtest(MaCrossStrategy, code='000300.SH', start='20250501', end='20260529',
                 fast=10, slow=30, use_ema=False)
