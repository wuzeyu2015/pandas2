"""短期反转因子：过去 N 日涨幅取负（跌幅最大优先）"""
from selector_base import *


def calc(df, window=5):
    """计算反转因子，返回最新一日 Series(stock → signal)"""
    close = df['close'].unstack('stock')
    ret = close.pct_change(window).iloc[-1].rename('signal')
    return ret  # select 中升序排列，跌幅最大排最前
