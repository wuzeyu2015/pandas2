"""
低波动选股 — 纯选股，不做回测

用法:
    from selector_lowvol import select
    select()   # 输出当前 Top 10
"""

from selector_base import *


def calc_lowvol(df, window=20):
    """计算波动率因子（取负号：越低得分越高）"""
    close = df['close'].unstack('stock')
    ret = close.pct_change()
    vol = ret.rolling(window).std().stack().rename('lowvol')
    return -vol


def select(top_n=10, index_code='hs300'):
    """纯选股：获取最新数据，算因子，输出当前 Top 10"""
    print("低波动选股 (Low Volatility)")
    print("=" * 60)

    df = fetch_universe(index_code=index_code, max_stocks=300)
    lv = calc_lowvol(df)
    df['signal'] = lv
    df = df.dropna(subset=['signal'])

    prices = df['close'].unstack('stock')
    signals = df['signal'].unstack('stock')
    last_date = signals.index[-1]

    ranking = signals.loc[last_date].dropna().sort_values(ascending=False)
    picks = [(s, ranking[s]) for s in ranking.head(top_n).index]
    print_latest_picks(picks, prices, "低波动选股")

    return picks


if __name__ == '__main__':
    select()
