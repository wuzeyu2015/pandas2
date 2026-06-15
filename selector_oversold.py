"""
超跌反弹选股 — 乖离率 + RSI + 最大回撤

因子:
  - 乖离率 (BIAS): (close - MA20) / MA20，衡量价格偏离均线程度
  - RSI(6): 6 日相对强弱指标，判断超卖
  - 最大回撤: (近20日最高价 - 当前价) / 近20日最高价

选股条件:
  乖离率 < -5% 且 RSI < 30 且 回撤 > 15%

用法:
    from selector_oversold import select
    select()
"""

from selector_base import *


def calc_rsi(series, period=6):
    """计算 RSI"""
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / (loss + 1e-10)
    return 100 - 100 / (1 + rs)


def select(top_n=10, index_code='000300', max_stocks=500):
    """超跌反弹选股"""
    print("超跌反弹选股 (Oversold Bounce)")
    print("=" * 60)

    df = fetch_universe(index_code=index_code, max_stocks=max_stocks)
    close = df['close'].unstack('stock')
    high = df['high'].unstack('stock')

    # 标记除权日：单日涨跌 > 18% 视为数据跳空
    daily_ret = close.pct_change()
    bad_mask = daily_ret.abs() > 0.18
    # 除权后20天内排除（MA20窗口被除权前高价扭曲）
    exclude_stocks = set()
    for col in close.columns:
        bad_dates = bad_mask.index[bad_mask[col]]
        if not bad_dates.empty:
            latest_bad = bad_dates[-1]
            # 如果最近20天内有除权，排除该股票
            if (close.index[-1] - latest_bad).days <= 25:
                exclude_stocks.add(col)
    # 排除有除权的股票
    stocks_clean = [c for c in close.columns if c not in exclude_stocks]
    close = close[stocks_clean]
    high = high[stocks_clean]
    if close.empty:
        print("  所有股票均因除权被排除")
        return []

    # 乖离率 = (close - MA20) / MA20
    ma20 = close.rolling(20).mean()
    bias = ((close - ma20) / ma20).iloc[-1].rename('bias')

    # RSI(6)
    rsi = calc_rsi(close, 6).iloc[-1].rename('rsi')

    # 最大回撤 = (近20日最高 - 当前) / 近20日最高
    high_20 = high.rolling(20).max()
    drawdown = ((high_20 - close) / high_20).iloc[-1].rename('dd')

    # 合成 DataFrame
    factors = pd.DataFrame({'bias': bias, 'rsi': rsi, 'dd': drawdown}).dropna()

    # 筛选条件：乖离率 < -5% 且 RSI < 30 且 回撤 > 15%
    mask = (factors['bias'] < -0.05) & (factors['rsi'] < 30) & (factors['dd'] > 0.15)
    candidates = factors[mask].copy()

    if candidates.empty:
        print("  当前无满足条件的超跌反弹标的（乖离率<-5% 且 RSI<30 且 回撤>15%）")
        # 放宽条件作为提示
        bias_only = factors[factors['bias'] < -0.05]
        if not bias_only.empty:
            print(f"  乖离率<-5% 的股票有 {len(bias_only)} 只，但 RSI 或回撤条件未满足")
            print(f"  最超跌的前5只:")
            for s in bias_only.nsmallest(5, 'bias').index:
                r = bias_only.loc[s]
                print(f"    {s}  乖离率 {r['bias']*100:+.1f}%  RSI {r['rsi']:.1f}  回撤 {r['dd']*100:.1f}%")
        return []

    # 综合打分：乖离率越负越好、RSI越低越好、回撤越大越好
    candidates['score'] = (
        zscore(-candidates['bias']) +  # 取负让大跌的得高分
        zscore(-candidates['rsi']) +    # RSI越低越好
        zscore(candidates['dd'])         # 回撤越大越好
    )
    candidates = candidates.sort_values('score', ascending=False)

    best = candidates.head(top_n)
    picks = [(s, best.loc[s, 'score']) for s in best.index]
    prices = close

    print(f"\n  筛选条件: 乖离率<-5%  RSI<30  回撤>15%")
    print(f"  满足条件: {len(candidates)} 只")
    print_latest_picks(picks, prices, "超跌反弹选股")

    # 额外打印因子明细
    print(f"\n  {'代码':>12} {'乖离率':>8} {'RSI':>6} {'回撤':>6} {'得分':>8}")
    print("  " + "-" * 44)
    for s, _ in picks:
        r = best.loc[s]
        print(f"  {s:>12} {r['bias']*100:>+7.1f}% {r['rsi']:>5.1f} {r['dd']*100:>5.1f}% {r['score']:>8.2f}")

    return picks


if __name__ == '__main__':
    select()
