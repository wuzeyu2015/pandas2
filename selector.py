"""
选股调度入口 — 策略编号 → 信号列 → 排序输出

策略逻辑统一在 strategy/ 目录中维护。
"""
from strategy.registry import get_strategy
from selector_base import *
import pandas as pd


def run(strategy_num, index_code=None, top_n=10, **kwargs):
    """按策略编号运行实时选股"""
    try:
        strategy = get_strategy(strategy_num)
    except KeyError:
        print(f"无效策略编号: {strategy_num}")
        return []

    print(f"{strategy.name}")
    print("=" * 60)

    df = fetch_universe(index_code=index_code)
    prices = df['close'].unstack('stock')

    # ── 超跌反弹（特殊展示因子明细）──
    if strategy_num == 9:
        return _run_oversold(df, prices, strategy.name, top_n)

    # ── 价值选股（读 fundamentals.pkl）──
    if strategy_num == 11:
        return _run_value(df, prices, strategy.name, top_n, **kwargs)

    # ── 通用流程 ──
    signal = strategy.compute_signal(df)
    signal = _latest_signal(signal)
    if signal.empty:
        print("  无符合条件的标的")
        return []

    ranking = signal.sort_values(ascending=False)
    picks = [(s, ranking[s]) for s in ranking.head(top_n).index]
    print_latest_picks(picks, prices, strategy.name)
    print()
    return picks


def _latest_signal(signal):
    """取 MultiIndex(date, stock) 信号的最新一天；stock-only 信号直接返回"""
    if signal.index.nlevels == 1:
        return signal.dropna()
    dates = signal.index.get_level_values('date').unique()
    signal = signal[signal.index.get_level_values('date') == dates[-1]]
    signal = signal.droplevel('date')
    return signal.dropna()


def _run_oversold(df, prices, label, top_n):
    """超跌反弹：展示 bias/RSI/回撤因子明细"""
    last = df.index.get_level_values('date').max()
    sub = df[df.index.get_level_values('date') == last]

    factors = pd.DataFrame({
        'bias': sub['bias_20'].droplevel('date'),
        'rsi': sub['rsi_6'].droplevel('date'),
        'dd': sub['dd_20'].droplevel('date'),
    }).dropna()
    scores = sub['oversold_score'].droplevel('date').dropna()

    if scores.empty:
        print("  当前无满足条件的超跌反弹标的")
        bias_only = factors[factors['bias'] < -0.05]
        if not bias_only.empty:
            print(f"  乖离率<-5% 的股票有 {len(bias_only)} 只，但 RSI 或回撤条件未满足")
            print(f"  最超跌的前5只:")
            for s in bias_only.nsmallest(5, 'bias').index:
                r = bias_only.loc[s]
                print(f"    {s:>12} {get_stock_name(s):>8}  乖离率 {r['bias']*100:+.1f}%  RSI {r['rsi']:.1f}  回撤 {r['dd']*100:.1f}%")
        return []

    picks = [(s, scores[s]) for s in scores.sort_values(ascending=False).head(top_n).index]
    print(f"\n  {'排名':>4} {'代码':>12} {'名称':>10} {'收盘价':>8} {'乖离率':>8} {'RSI':>6} {'回撤':>8} {'得分':>8}")
    print("  " + "-" * 70)
    for i, (s, sc) in enumerate(picks, 1):
        r = factors.loc[s]
        cp = prices[s].iloc[-1] if s in prices.columns else 0
        print(f"  {i:>4} {s:>12} {get_stock_name(s):>10} {cp:>8.2f} {r['bias']*100:>+7.1f}% {r['rsi']:>5.1f} {r['dd']*100:>5.1f}% {sc:>8.2f}")
    print()
    return picks


def _run_value(df, prices, label, top_n, **kwargs):
    """价值选股：读取 fundamentals.pkl"""
    import factor.value as fv
    mode = kwargs.get('mode', 'pb_roe')
    stocks = df.index.get_level_values('stock').unique().tolist()
    pb_dict, roe_dict, div_dict = fv.load_fundamentals(stocks, prices, need_div=(mode == 'pb_div'))

    if mode == 'pb_div':
        scores = fv.calc_pb_div(stocks, pb_dict, div_dict)
    else:
        scores = fv.calc_pb_roe(stocks, pb_dict, roe_dict)

    if scores.empty:
        print("  无符合条件的标的")
        return []

    ranking = scores.sort_values(ascending=False)
    picks = [(s, ranking[s]) for s in ranking.head(top_n).index]

    print(f"\n{'排名':>4} {'代码':>12} {'名称':>10} {'收盘价':>8} {'得分':>10}")
    print("-" * 50)
    for i, (stock, score) in enumerate(picks, 1):
        name_str = get_stock_name(stock)
        close = prices[stock].iloc[-1] if stock in prices.columns else 0
        pb = pb_dict.get(stock, 0)
        roe = roe_dict.get(stock, 0)
        extra = f"  PB={pb:.2f}"
        if mode == 'pb_roe' and roe:
            extra += f"  ROE={roe:.1f}%"
        if mode == 'pb_div':
            div_out = div_dict.get(stock, 0)
            extra += f"  股息率={div_out:.2f}%" if div_out else ""
        print(f"{i:>4} {stock:>12} {name_str:>10} {close:>8.2f} {score:>10.4f}{extra}")
    print()
    return picks
