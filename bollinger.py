"""
布林带策略 — 下轨买入 / 上轨卖出 / 中轨减仓

均值回归逻辑：价格远离均线后会回归
"""

from common import *


class BollingerStrategy(bt.Strategy):
    """布林带均值回归策略"""

    params = (
        ('period', 20),       # 中轨周期
        ('devfactor', 2.0),   # 标准差倍数
    )

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.boll = bt.indicators.BollingerBands(self.datas[0],
                                                 period=self.params.period,
                                                 devfactor=self.params.devfactor)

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
        close = self.dataclose[0]
        top = self.boll.lines.top[0]
        mid = self.boll.lines.mid[0]
        bot = self.boll.lines.bot[0]

        if not self.position:
            if close <= bot:
                cash = self.broker.getcash()
                size = (cash * 0.95) / close
                self.order = self.buy(size=size)
                self.log(f'下轨买入 ({close:.2f} ≤ {bot:.2f})', doprint=True)
        else:
            if close >= top:
                self.order = self.sell(size=self.position.size)
                self.log(f'上轨卖出 ({close:.2f} ≥ {top:.2f})', doprint=True)
            elif close <= mid and self.position.size > 0:
                self.order = self.sell(size=self.position.size // 2)
                self.log(f'中轨减仓', doprint=True)

    def stop(self):
        self.log(f'结束 [{self.params.period}, {self.params.devfactor}] 资金:{self.broker.getvalue():.2f}', doprint=True)


if __name__ == '__main__':
    run_backtest(BollingerStrategy, code='000300.SH', start='20250218', end='20260225',
                 period=20, devfactor=2.0)
