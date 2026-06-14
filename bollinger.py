"""
布林带策略 — 下轨买入 / 上轨卖出
"""

from common import *


class BollingerStrategy(bt.Strategy):
    params = (
        ('period', 20),
        ('devfactor', 2.0),
    )

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.boll = bt.indicators.BollingerBands(self.datas[0],
                                                 period=self.params.period,
                                                 devfactor=self.params.devfactor)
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
        top = self.boll.lines.top[0]
        mid = self.boll.lines.mid[0]
        bot = self.boll.lines.bot[0]

        if not self.position:
            if close <= bot:
                cash = self.broker.getcash()
                size = (cash * 0.95) / close
                self.order = self.buy(size=size)
        else:
            if close >= top:
                self.order = self.sell(size=self.position.size)
            elif close <= mid and self.position.size > 0:
                self.order = self.sell(size=self.position.size // 2)

    def stop(self):
        trades = ', '.join(self.trades_log[-5:])
        print(f"  [布林带 {self.params.period}/{self.params.devfactor}] "
              f"交易: {len(self.trades_log)}笔  资金: {self.broker.getvalue():.2f}  "
              f"({(self.broker.getvalue() - self.broker.startingcash) / self.broker.startingcash * 100:+.2f}%)")
        if self.trades_log:
            print(f"  最近交易: {trades}")


if __name__ == '__main__':
    run_backtest(BollingerStrategy, code='000300.SH', start='20250501', end='20260529',
                 period=20, devfactor=2.0)
