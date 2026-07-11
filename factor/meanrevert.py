"""均值回归因子：布林带 Z-score"""
from selector_base import *


def calc(df, window=20, threshold=-1.5):
    """
    计算均值回归因子，返回最新一日 Series(stock → zscore)
    默认只返回 Z-score < -1.5 的股票
    """
    close = df['close'].unstack('stock')

    ma = close.rolling(window).mean()
    std = close.rolling(window).std()
    z = ((close - ma) / std).iloc[-1]

    candidates = z[z < threshold]
    return candidates  # 越负越好，select 中升序排列
