"""
均值回归选股 — 布林带 Z-score

逻辑:
  价格大幅偏离 20 日均线时，统计上倾向于回归均值。
  用 Z-score = (close - MA20) / std20 衡量偏离程度。
  Z-score < -1.5 时视为超卖，偏离越远回归概率越高。

用法:
    from selector_meanrevert import select
    select()
"""

from selector_base import *


def select(top_n=10, index_code='000300', max_stocks=500):
    """均值回归选股"""
    print("均值回归选股 (Mean Reversion)")
    print("=" * 60)

    df = fetch_universe(index_code=index_code, max_stocks=max_stocks)
    close = df['close'].unstack('stock')

    # Z-score = (close - MA20) / std20
    ma20 = close.rolling(20).mean()
    std20 = close.rolling(20).std()
    z = ((close - ma20) / std20).iloc[-1].rename('zscore')

    z = z.dropna()

    # 筛选 Z-score < -1.5（显著低于均值）
    candidates = z[z < -1.5].sort_values()  # 升序，越负越好

    if candidates.empty:
        print("  当前无满足条件的均值回归标的（Z-score < -1.5）")
        looser = z[z < -1.0]
        if not looser.empty:
            print(f"  Z-score < -1.0 的有 {len(looser)} 只，最偏离的前5:")
            for s in looser.head(5).items():
                print(f"    {s[0]}  Z-score {s[1]:.2f}")
        return []

    picks = [(s, candidates[s]) for s in candidates.head(top_n).index]
    prices = close

    print(f"\n  筛选条件: Z-score < -1.5（布林带下轨以下）")
    print(f"  满足条件: {len(candidates)} 只")
    print_latest_picks(picks, prices, "均值回归选股")

    # 显示 Z-score 明细
    print(f"\n  {'代码':>12} {'Z-score':>8}")
    print("  " + "-" * 22)
    for s, zval in picks:
        print(f"  {s:>12} {zval:>8.2f}")

    return picks


if __name__ == '__main__':
    select()
