"""多因子合成：动量 + 低波动 等权组合"""
from selector_base import *
import factor.momentum as f_mom
import factor.lowvol as f_vol


def calc(df, window=20):
    """
    计算多因子得分，返回最新一日 Series(stock → score)
    动量 + 低波动 等权合成
    """
    close = df['close'].unstack('stock')
    ret = close.pct_change()

    # 动量(20日均值) + 低波动(负标准差)
    mom = ret.rolling(window).mean().iloc[-1]
    vol = (-ret.rolling(window).std()).iloc[-1]

    factors = pd.DataFrame({'mom': mom, 'vol': vol}).dropna()
    for col in factors.columns:
        factors[col] = zscore(factors[col])
    factors['score'] = factors.mean(axis=1)
    return factors['score'].sort_values(ascending=False)
