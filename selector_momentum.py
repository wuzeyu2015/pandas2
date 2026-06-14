"""
动量选股 — 纯选股，不做回测

用法:
    from selector_momentum import select
    select()   # 输出当前 Top 10
"""

from selector_base import *


def calc_momentum(df, window=20):
    """计算过去 N 日收益率"""
    close = df['close'].unstack('stock')
    mom = close.pct_change(window).stack().rename('momentum')
    return mom


def select(top_n=10, index_code='000300.XSHG'):
    """纯选股：获取最新数据，算因子，输出当前 Top 10"""
    print("动量选股 (Momentum)")
    print("=" * 60)

    df = fetch_universe(index_code=index_code, max_stocks=300)
    mom = calc_momentum(df)
    df['signal'] = mom
    df = df.dropna(subset=['signal'])

    prices = df['close'].unstack('stock')
    signals = df['signal'].unstack('stock')
    last_date = signals.index[-1]

    ranking = signals.loc[last_date].dropna().sort_values(ascending=False)
    picks = [(s, ranking[s]) for s in ranking.head(top_n).index]
    print_latest_picks(picks, prices, "动量选股")

    return picks


if __name__ == '__main__':
    select()
