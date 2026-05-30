"""
MACD 策略 — DIF 上穿 DEA 买入 / 下穿卖出
做多信号：金叉 + MACD 柱线 > 0
做空信号：死叉 + MACD 柱线 < 0
"""

from common import *


class MacdStrategy(bt.Strategy):
    """MACD 策略"""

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

    def log(self, txt, dt=None, doprint=False):
        if doprint:
            dt = dt or self.datas[0].datetime.date(0)
            print(f'{dt.isoformat()} | {txt}')

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status in [order.Completed]:
            self.log(f'{"买入" if order.isbuy() else "卖出"} {order.executed.size:.0f} @ {order.executed.price:.2f}', doprint=True)
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单异常', doprint=True)
        self.order = None

    def next(self):
        if self.order:
            return
        if self.crossover[0] == 1 and self.macd.macd[0] > self.macd.signal[0] and not self.position:
            self.order = self.buy()
            self.log(f'MACD金叉买入, 收盘:{self.dataclose[0]:.2f}', doprint=True)
        elif self.crossover[0] == -1 and self.macd.macd[0] < self.macd.signal[0] and self.position:
            self.order = self.sell()
            self.log(f'MACD死叉卖出, 收盘:{self.dataclose[0]:.2f}', doprint=True)

    def stop(self):
        self.log(f'结束 [{self.params.fast}/{self.params.slow}/{self.params.signal}] 资金:{self.broker.getvalue():.2f}', doprint=True)


if __name__ == '__main__':
    run_backtest(MacdStrategy, code='000300.SH', start='20250218', end='20260225',
                 fast=12, slow=26, signal=9)
