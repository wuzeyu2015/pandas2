"""超跌反弹因子：乖离率+RSI+回撤三重筛选"""
from selector_base import *


def calc_rsi(series, period=6):
    """计算 RSI"""
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / (loss + 1e-10)
    return 100 - 100 / (1 + rs)


def calc(df, bias_threshold=-0.05, rsi_threshold=30, dd_threshold=0.15):
    """
    计算超跌反弹因子，返回最新一日 Series(stock → score)
    只返回满足条件的股票，不满足的返回空 Series
    """
    close = df['close'].unstack('stock')
    high = df['high'].unstack('stock')

    # 乖离率 = (close - MA20) / MA20
    ma20 = close.rolling(20).mean()
    bias = ((close - ma20) / ma20).iloc[-1]

    # RSI(6)
    rsi = calc_rsi(close, 6).iloc[-1]

    # 最大回撤 = (近20日最高 - 当前) / 近20日最高
    high_20 = high.rolling(20).max()
    drawdown = ((high_20 - close) / high_20).iloc[-1]

    factors = pd.DataFrame({'bias': bias, 'rsi': rsi, 'dd': drawdown}).dropna()

    # 筛选条件
    mask = (factors['bias'] < bias_threshold) & (factors['rsi'] < rsi_threshold) & (factors['dd'] > dd_threshold)
    candidates = factors[mask].copy()

    if candidates.empty:
        return pd.Series(dtype=float)

    # 综合打分
    candidates['score'] = (
        zscore(-candidates['bias']) +
        zscore(-candidates['rsi']) +
        zscore(candidates['dd'])
    )
    return candidates['score']
