"""
选股策略回测引擎 — 历史模拟 + 收益曲线

用法:
    python backtest.py momentum    # 回测动量选股
    python backtest.py multi       # 回测多因子选股
"""

import sys
from selector_base import *


def run_momentum():
    """回测动量选股"""
    from factor.momentum import calc
    print("动量选股 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=300)
    mom = calc(df)
    df['signal'] = mom
    df = df.dropna(subset=['signal'])
    portfolio, metrics, picks, signals = simulate_rebalance(df, signal_col='signal', top_n=10)
    print_selector_report("动量选股 (Momentum)", metrics)
    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, "动量选股")
    _plot(portfolio, '动量选股 — 组合净值曲线', 'output/png/backtest_momentum.png')
    return metrics


def run_lowvol():
    """回测低波动选股"""
    from factor.lowvol import calc
    print("低波动选股 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=300)
    lv = calc(df)
    df['signal'] = lv
    df = df.dropna(subset=['signal'])
    portfolio, metrics, picks, signals = simulate_rebalance(df, signal_col='signal', top_n=10)
    print_selector_report("低波动选股 (Low Volatility)", metrics)
    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, "低波动选股")
    _plot(portfolio, '低波动选股 — 组合净值曲线', 'output/png/backtest_lowvol.png', color='green')
    return metrics


def run_multi():
    """回测多因子选股 (动量+低波动)"""
    print("多因子选股 — 历史回测")
    print("=" * 60)

    df = fetch_universe(max_stocks=300)
    close = df['close'].unstack('stock')
    ret = close.pct_change()

    mom = ret.rolling(20).mean()
    vol = -ret.rolling(20).std()

    signal_df = pd.DataFrame(index=df.index)
    dates = sorted(df.index.get_level_values('date').unique())
    for dt in dates:
        factors = {}
        if dt in mom.index:
            factors['mom'] = mom.loc[dt]
        if dt in vol.index:
            factors['vol'] = vol.loc[dt]
        if not factors:
            continue
        s = pd.DataFrame(factors).dropna()
        if s.empty:
            continue
        for col in s.columns:
            s[col] = zscore(s[col])
        s['score'] = s.mean(axis=1)
        for stock in s.index:
            signal_df.loc[(dt, stock), 'score'] = s.loc[stock, 'score']

    df['signal'] = signal_df['score']
    df = df.dropna(subset=['signal'])
    portfolio, metrics, picks, signals = simulate_rebalance(df, signal_col='signal', top_n=10)

    print_selector_report("多因子选股 (Momentum + LowVol)", metrics)
    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, "多因子选股")
    _plot(portfolio, '多因子选股 — 组合净值曲线', 'output/png/backtest_multi.png', color='purple')
    return metrics


def _plot(portfolio, title, savepath, color='blue'):
    """绘制收益曲线"""
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    fig, ax = plt.subplots(figsize=(14, 6))
    ax.plot(portfolio.index, portfolio['value'], label='组合净值', linewidth=1.5, color=color)
    ax.fill_between(portfolio.index, 1_000_000, portfolio['value'], alpha=0.15, color=color)
    ax.set_title(title)
    ax.set_xlabel('日期')
    ax.set_ylabel('组合价值 (元)')
    ax.legend()
    ax.grid(alpha=0.3)
    # 格式化日期横轴
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
    plt.tight_layout()
    plt.savefig(savepath, dpi=150)
    print(f"图表保存: {savepath}")
    plt.close()


if __name__ == '__main__':
    name = sys.argv[1] if len(sys.argv) > 1 else 'multi'
    runners = {
        'momentum': run_momentum,
        'lowvol': run_lowvol,
        'multi': run_multi,
        '5': run_momentum,
        '6': run_lowvol,
        '7': run_multi,
    }
    fn = runners.get(name)
    if fn:
        fn()
    else:
        print(f"用法: python backtest.py [momentum|lowvol|multi|5|6|7]")
