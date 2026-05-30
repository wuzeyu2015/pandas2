"""
多因子选股 — 动量 + 低波动 + EP(1/PE) 综合打分

因子:
  - momentum: 过去 20 日收益率 (趋势)
  - lowvol:   过去 20 日波动率取负 (低波动异象)
  - ep:       1/PE (估值，越便宜分越高)
合成: 等权标准化 → 选 Top 10
调仓: 每月
"""

from selector_base import *

# JQData 估值表
VALUATION = jqdatasdk.valuation


def fetch_pe_snapshot(stocks, date):
    """获取指定日期所有股票的 PE"""
    q = jqdatasdk.query(
        VALUATION.code, VALUATION.pe_ratio
    ).filter(
        VALUATION.code.in_(stocks)
    )
    df = jqdatasdk.get_fundamentals(q, date=date.strftime('%Y-%m-%d') if hasattr(date, 'strftime') else str(date))
    if df.empty:
        return {}
    return dict(zip(df['code'], df['pe_ratio']))


def calc_ep_signal(stocks, rebalance_dates):
    """
    获取各调仓日 EP 信号

    Returns:
        dict: {date: {stock: ep_zscore}}
    """
    ep_signals = {}
    for dt in rebalance_dates:
        pe_dict = fetch_pe_snapshot(stocks, dt)
        # EP = 1/PE, 去掉无效值
        ep_vals = {s: 1.0 / pe_dict[s] for s in pe_dict
                   if pd.notna(pe_dict[s]) and pe_dict[s] > 0}
        if not ep_vals:
            continue
        # 标准化
        values = pd.Series(ep_vals)
        ep_signals[dt] = zscore(values).to_dict()
    return ep_signals


def run():
    print("多因子选股回测")
    print("=" * 60)

    df = fetch_universe(max_stocks=100)
    all_stocks = df.index.get_level_values('stock').unique().tolist()

    close = df['close'].unstack('stock')
    ret = close.pct_change()

    # 动量 + 低波动
    mom = ret.rolling(20).mean()
    vol = -ret.rolling(20).std()

    # 确定调仓日
    dates = sorted(df.index.get_level_values('date').unique())
    monthly = pd.Series(dates).groupby(pd.Series(dates).dt.to_period('M')).last().tolist()
    rebalance_dates = monthly[::1]

    print(f"获取 PE 数据 ({len(rebalance_dates)} 个调仓日)...")
    ep_signals = calc_ep_signal(all_stocks, rebalance_dates)

    # 逐日计算综合得分
    signal_df = pd.DataFrame(index=df.index)
    signal_df['score'] = 0.0

    for dt in dates:
        factors = {}
        if dt in mom.index:
            factors['mom'] = mom.loc[dt]
        if dt in vol.index:
            factors['vol'] = vol.loc[dt]

        # EP 因子：使用最近一个调仓日的值
        past_rebal = [rd for rd in rebalance_dates if rd <= dt]
        if past_rebal and dt in ep_signals:
            factors['ep'] = pd.Series(ep_signals[dt])
        elif past_rebal and past_rebal[-1] in ep_signals:
            factors['ep'] = pd.Series(ep_signals[past_rebal[-1]])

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
    df_result = df.dropna(subset=['signal'])
    portfolio, metrics, picks, signals = simulate_rebalance(df_result, signal_col='signal', top_n=10)

    print_selector_report("多因子选股 (Momentum + LowVol + EP)", metrics)

    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, "多因子选股")

    import matplotlib.pyplot as plt
    plt.figure(figsize=(14, 6))
    plt.plot(portfolio.index, portfolio['value'], label='组合净值', linewidth=1.5, color='purple')
    plt.fill_between(portfolio.index, 1_000_000, portfolio['value'], alpha=0.15, color='purple')
    plt.title('多因子选股 (动量+低波动+EP) — 组合净值曲线')
    plt.xlabel('日期')
    plt.ylabel('组合价值 (元)')
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig('output/selector_multi.png', dpi=150)
    print("图表保存: output/selector_multi.png")
    plt.close()

    return metrics


if __name__ == '__main__':
    run()
