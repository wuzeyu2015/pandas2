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
    from selector_momentum import calc_momentum
    print("动量选股 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=300)
    mom = calc_momentum(df)
    df['signal'] = mom
    df = df.dropna(subset=['signal'])
    portfolio, metrics, picks, signals = simulate_rebalance(df, signal_col='signal', top_n=10)
    print_selector_report("动量选股 (Momentum)", metrics)
    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, "动量选股")
    _plot(portfolio, '动量选股 — 组合净值曲线', 'output/backtest_momentum.png')
    return metrics


def run_lowvol():
    """回测低波动选股"""
    from selector_lowvol import calc_lowvol
    print("低波动选股 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=300)
    lv = calc_lowvol(df)
    df['signal'] = lv
    df = df.dropna(subset=['signal'])
    portfolio, metrics, picks, signals = simulate_rebalance(df, signal_col='signal', top_n=10)
    print_selector_report("低波动选股 (Low Volatility)", metrics)
    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, "低波动选股")
    _plot(portfolio, '低波动选股 — 组合净值曲线', 'output/backtest_lowvol.png', color='green')
    return metrics


def run_multi():
    """回测多因子选股"""
    from selector_multi import fetch_pe_latest
    print("多因子选股 — 历史回测")
    print("=" * 60)

    df = fetch_universe(max_stocks=300)
    all_stocks = df.index.get_level_values('stock').unique().tolist()
    close = df['close'].unstack('stock')
    ret = close.pct_change()

    mom = ret.rolling(20).mean()
    vol = -ret.rolling(20).std()

    dates = sorted(df.index.get_level_values('date').unique())
    monthly = pd.Series(dates).groupby(pd.Series(dates).dt.to_period('M')).last().tolist()
    rebalance_dates = monthly[::1]

    print(f"获取 PE 数据 ({len(rebalance_dates)} 个调仓日)...")
    ep_signals = {}
    for dt in rebalance_dates:
        pe_dict = fetch_pe_latest(all_stocks)
        ep_vals = {s: 1.0 / pe_dict[s] for s in pe_dict if pd.notna(pe_dict[s]) and pe_dict[s] > 0}
        if ep_vals:
            ep_signals[dt] = zscore(pd.Series(ep_vals)).to_dict()

    signal_df = pd.DataFrame(index=df.index)
    signal_df['score'] = 0.0
    for dt in dates:
        factors = {}
        if dt in mom.index:
            factors['mom'] = mom.loc[dt]
        if dt in vol.index:
            factors['vol'] = vol.loc[dt]
        past = [rd for rd in rebalance_dates if rd <= dt]
        if past and past[-1] in ep_signals:
            factors['ep'] = pd.Series(ep_signals[past[-1]])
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

    print_selector_report("多因子选股 (Momentum + LowVol + EP)", metrics)
    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, "多因子选股")
    _plot(portfolio, '多因子选股 — 组合净值曲线', 'output/backtest_multi.png', color='purple')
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
