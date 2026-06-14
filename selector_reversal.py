"""
短期反转选股 — 过去5日跌幅最大的股票（动量取负）

逻辑:
  A 股短期反转效应显著：过去 1~4 周涨幅最高的股票后续往往走弱，
  跌幅最大的反而可能反弹。本质是动量因子的对立面。

用法:
    from selector_reversal import select
    select()   # 输出当前 Top 10
"""

from selector_base import *


def select(top_n=10, index_code='000300'):
    """纯选股：过去 5 日跌幅最大的 Top N"""
    print("短期反转选股 (Short-term Reversal)")
    print("=" * 60)

    df = fetch_universe(index_code=index_code, max_stocks=300)
    close = df['close'].unstack('stock')

    # 过去5日涨幅取负 = 反转因子
    ret_5d = close.pct_change(5).iloc[-1].rename('reversal')

    signals = ret_5d.dropna().sort_values()  # 升序，跌幅最大排最前
    picks = [(s, signals[s]) for s in signals.head(top_n).index]
    prices = close

    print_latest_picks(picks, prices, "短期反转选股")
    return picks


if __name__ == '__main__':
    select()
