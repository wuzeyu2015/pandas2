"""
双均线交叉策略 — 金叉买入 / 死叉卖出
支持 SMA 和 EMA，可自定义周期
"""

from common import *


class MaCrossStrategy(bt.Strategy):
    """均线交叉策略"""

    params = (
        ('fast', 10),      # 快线周期
        ('slow', 30),      # 慢线周期
        ('use_ema', False),  # True=EMA, False=SMA
    )

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        ma_cls = bt.indicators.EMA if self.params.use_ema else bt.indicators.SMA
        self.ma_fast = ma_cls(self.datas[0], period=self.params.fast)
        self.ma_slow = ma_cls(self.datas[0], period=self.params.slow)
        self.crossover = bt.indicators.CrossOver(self.ma_fast, self.ma_slow)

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
        if self.crossover[0] == 1 and not self.position:
            self.order = self.buy()
            self.log(f'金叉买入, 收盘:{self.dataclose[0]:.2f}', doprint=True)
        elif self.crossover[0] == -1 and self.position:
            self.order = self.sell()
            self.log(f'死叉卖出, 收盘:{self.dataclose[0]:.2f}', doprint=True)

    def stop(self):
        label = 'EMA' if self.params.use_ema else 'SMA'
        self.log(f'结束 [{label} {self.params.fast}/{self.params.slow}] 资金:{self.broker.getvalue():.2f}', doprint=True)


if __name__ == '__main__':
    run_backtest(MaCrossStrategy, code='000300.SH', start='20250218', end='20260225',
                 fast=10, slow=30, use_ema=False)
