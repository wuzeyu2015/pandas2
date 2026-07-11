"""低波动因子：过去 N 日波动率（取负号，低波动得分高）"""
from selector_base import *


def calc(df, window=20):
    """计算低波动因子，返回 MultiIndex(date, stock) → signal"""
    close = df['close'].unstack('stock')
    ret = close.pct_change()
    vol = ret.rolling(window).std().stack().rename('signal')
    return -vol
