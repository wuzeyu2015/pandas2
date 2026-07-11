"""动量因子：过去 N 日收益率"""
from selector_base import *


def calc(df, window=20):
    """计算动量因子，返回 MultiIndex(date, stock) → signal"""
    close = df['close'].unstack('stock')
    mom = close.pct_change(window).stack().rename('signal')
    return mom
