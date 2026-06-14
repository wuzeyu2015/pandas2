"""
通道突破策略 — 唐奇安通道
"""

from common import *


class DonchianChannel(bt.Indicator):
    lines = ('h', 'l', 'mid')
    params = (('period', 20),)

    def __init__(self):
        self.l.h = bt.indicators.Highest(self.data.high, period=self.params.period)
        self.l.l = bt.indicators.Lowest(self.data.low, period=self.params.period)
        self.l.mid = (self.l.h + self.l.l) / 2.0


class BreakoutStrategy(bt.Strategy):
    params = (
        ('period', 20),
        ('exit_period', 10),
    )

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.entry_ch = DonchianChannel(self.datas[0], period=self.params.period)
        self.exit_ch = DonchianChannel(self.datas[0], period=self.params.exit_period)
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
        close = self.dataclose[0]
        if not self.position:
            if close > self.entry_ch.h[0]:
                self.order = self.buy()
        else:
            if close < self.exit_ch.l[0]:
                self.order = self.sell()

    def stop(self):
        trades = ', '.join(self.trades_log[-5:])
        print(f"  [通道突破 {self.params.period}/{self.params.exit_period}] "
              f"交易: {len(self.trades_log)}笔  资金: {self.broker.getvalue():.2f}  "
              f"({(self.broker.getvalue() - self.broker.startingcash) / self.broker.startingcash * 100:+.2f}%)")
        if self.trades_log:
            print(f"  最近交易: {trades}")


if __name__ == '__main__':
    run_backtest(BreakoutStrategy, code='000300.SH', start='20250501', end='20260529',
                 period=20, exit_period=10)
