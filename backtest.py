"""
选股策略回测引擎 — 历史模拟 + 收益曲线
"""
import sys
from selector_base import *
import factor.value as f_value


# ─── 信号列映射 ─────────────────────────────────────
SIGNAL_COL = {
    'momentum': 'momentum_20',
    'lowvol':   'lowvol_20',
    'multi':    'multi_score',
    'reversal': 'momentum_5',
    'oversold': 'oversold_score',
    'meanrevert': 'bb_z_20',
    'trend_pullback': 'trend_pullback_score',
}


def run_momentum():
    print("动量选股 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=300)
    df['signal'] = df['momentum_20']
    _do_backtest(df, "动量选股 (Momentum)", 'backtest_momentum.png')


def run_lowvol():
    print("低波动选股 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=300)
    df['signal'] = df['lowvol_20']
    _do_backtest(df, "低波动选股 (Low Volatility)", 'backtest_lowvol.png', 'green')


def run_multi():
    print("多因子选股 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=300)
    df['signal'] = df['multi_score']
    _do_backtest(df, "多因子选股 (Momentum + LowVol)", 'backtest_multi.png', 'purple')


def run_reversal():
    print("短期反转 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=300)
    # momentum_5 是 5 日收益率，取负使跌幅最大→信号最高
    df['signal'] = -df['momentum_5']
    _do_backtest(df, "短期反转 (Reversal)", 'backtest_reversal.png', 'orange')


def run_oversold():
    """回测超跌反弹：阈值过滤 + oversold_score"""
    print("超跌反弹 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=500)
    dates = sorted(df.index.get_level_values('date').unique())
    idx = pd.DatetimeIndex(dates)
    rebalance_dates = pd.Series(dates).groupby(idx.to_period('M')).last().tolist()

    signal_df = pd.DataFrame(index=df.index)
    signal_df['signal'] = 0.0
    for dt in rebalance_dates:
        sub = df[df.index.get_level_values('date') == dt]
        if sub.empty:
            continue
        bias = sub['bias_20']
        rsi = sub['rsi_6']
        dd = sub['dd_20']
        score = sub['oversold_score']
        # 阈值: 乖离率<-5%, RSI<30, 回撤>15%
        mask = (bias < -0.05) & (rsi < 30) & (dd > 0.15)
        for idx in sub.index[mask]:
            signal_df.loc[idx, 'signal'] = score.loc[idx]

    df['signal'] = signal_df['signal']
    df = df.dropna(subset=['signal'])
    if (df['signal'] == 0).all():
        print("  回测区间无满足条件的标的")
        return
    _do_backtest(df, "超跌反弹 (Oversold)", 'backtest_oversold.png', 'red',
                 stop_loss_atr=0, stop_loss_pct=0.1)


def run_meanrevert():
    print("均值回归 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=500)
    # bb_z_20 越负越超卖，取负使最超卖→信号最高
    df['signal'] = -df['bb_z_20']
    _do_backtest(df, "均值回归 (Mean Revert)", 'backtest_meanrevert.png', 'brown')


def run_value():
    """回测价值选股：读 fundamentals.pkl"""
    print("价值选股 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=500)
    stocks = df.index.get_level_values('stock').unique().tolist()
    prices = df['close'].unstack('stock')
    pb_dict, roe_dict, _ = f_value.load_fundamentals(stocks, prices)
    scores = f_value.calc_pb_roe(stocks, pb_dict, roe_dict)
    df['signal'] = scores  # stock-only Series, broadcast to all dates
    _do_backtest(df, "价值选股 (Value)", 'backtest_value.png', 'darkgreen')


def run_trend_pullback():
    """回测趋势回调：趋势向上+短期回调"""
    print("趋势回调 — 历史回测")
    print("=" * 60)
    df = fetch_universe(max_stocks=500)
    df['signal'] = df['trend_pullback_score']
    _do_backtest(df, "趋势回调 (Trend Pullback)", 'backtest_trend_pullback.png', 'cyan')


# ─── 共用 ────────────────────────────────────────────

def _do_backtest(df, name, img_file, color='blue', stop_loss_pct=0, stop_loss_atr=None):
    """回测 + 报告 + 绘图"""
    portfolio, metrics, picks, signals = simulate_rebalance(
        df, signal_col='signal', top_n=1, verbose=True, stop_loss_pct=stop_loss_pct,
        stop_loss_atr=stop_loss_atr)
    print_selector_report(name, metrics)
    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, name)
    _plot(portfolio, f'{name} — 组合净值曲线', f'output/png/{img_file}', color)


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
        'momentum': run_momentum, 'lowvol': run_lowvol, 'multi': run_multi,
        'reversal': run_reversal, 'oversold': run_oversold,
        'meanrevert': run_meanrevert, 'value': run_value, 'trend_pullback': run_trend_pullback,
        '5': run_momentum, '6': run_lowvol, '7': run_multi,
        '8': run_reversal, '9': run_oversold, '10': run_meanrevert, '11': run_value,
        '12': run_trend_pullback,
    }
    fn = runners.get(name)
    if fn:
        fn()
    else:
        print(f"用法: python backtest.py [momentum|lowvol|multi|...|5|6|7|8|9|10|11]")
