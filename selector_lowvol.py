"""
低波动选股 — 每月选过去 20 日波动率最低的 10 只

因子: 过去 20 日收益率标准差（取负号，低波动得高分）
调仓: 每月
选股: Top 10 等权
"""

from selector_base import *


def calc_lowvol(df, window=20):
    """计算波动率因子（取负号：越低得分越高）"""
    close = df['close'].unstack('stock')
    ret = close.pct_change()
    vol = ret.rolling(window).std().stack().rename('lowvol')
    return -vol  # 低波动得高分


def run():
    print("低波动选股回测")
    print("=" * 60)

    df = fetch_universe()
    lv = calc_lowvol(df)
    df['signal'] = lv

    df_result = df.dropna(subset=['signal'])
    portfolio, metrics, picks, signals = simulate_rebalance(df_result, signal_col='signal', top_n=10)

    print_selector_report("低波动选股 (Low Volatility)", metrics)

    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, "低波动选股")

    import matplotlib.pyplot as plt
    plt.figure(figsize=(14, 6))
    plt.plot(portfolio.index, portfolio['value'], label='组合净值', linewidth=1.5, color='green')
    plt.fill_between(portfolio.index, 1_000_000, portfolio['value'], alpha=0.15, color='green')
    plt.title('低波动选股 — 组合净值曲线')
    plt.xlabel('日期')
    plt.ylabel('组合价值 (元)')
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig('output/selector_lowvol.png', dpi=150)
    print("图表保存: output/selector_lowvol.png")
    plt.close()

    return metrics


if __name__ == '__main__':
    run()
