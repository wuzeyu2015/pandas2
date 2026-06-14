"""
MACD 策略 — DIF 上穿 DEA 买入 / 下穿卖出
"""

from common import *


class MacdStrategy(bt.Strategy):
    params = (
        ('fast', 12),
        ('slow', 26),
        ('signal', 9),
    )

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.macd = bt.indicators.MACD(self.datas[0],
                                       period_me1=self.params.fast,
                                       period_me2=self.params.slow,
                                       period_signal=self.params.signal)
        self.crossover = bt.indicators.CrossOver(self.macd.macd, self.macd.signal)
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
        if self.crossover[0] == 1 and self.macd.macd[0] > self.macd.signal[0] and not self.position:
            self.order = self.buy()
        elif self.crossover[0] == -1 and self.macd.macd[0] < self.macd.signal[0] and self.position:
            self.order = self.sell()

    def stop(self):
        trades = ', '.join(self.trades_log[-5:])
        print(f"  [MACD {self.params.fast}/{self.params.slow}/{self.params.signal}] "
              f"交易: {len(self.trades_log)}笔  资金: {self.broker.getvalue():.2f}  "
              f"({(self.broker.getvalue() - self.broker.startingcash) / self.broker.startingcash * 100:+.2f}%)")
        if self.trades_log:
            print(f"  最近交易: {trades}")


if __name__ == '__main__':
    run_backtest(MacdStrategy, code='000300.SH', start='20250501', end='20260529',
                 fast=12, slow=26, signal=9)
