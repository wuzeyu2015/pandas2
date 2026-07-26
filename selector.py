"""
选股调度入口 — 策略编号 → 信号列 → 排序输出
"""
from selector_base import *
import factor.value as f_value

# 策略配置: (显示名称, 信号列, 升序排列)
STRATEGY_CONF = {
    5:  ('动量选股',   'momentum_20',    False),
    6:  ('低波动选股', 'lowvol_20',      False),
    7:  ('多因子选股', 'multi_score',    False),
    8:  ('短期反转',   'momentum_5',     True),
    9:  ('超跌反弹',   'oversold_score', False),
    10: ('均值回归',   'bb_z_20',        True),
    11: ('价值选股',   None,             False),
    12: ('趋势回调',   'trend_pullback_score', False),
}


def run(strategy_num, index_code=None, top_n=10, **kwargs):
    if strategy_num not in STRATEGY_CONF:
        print(f"无效策略编号: {strategy_num}")
        return []

    label, signal_col, ascending = STRATEGY_CONF[strategy_num]
    print(f"{label}")
    print("=" * 60)

    df = fetch_universe(index_code=index_code)
    prices = df['close'].unstack('stock')

    # ── 价值选股（特殊处理，读 fundamentals.pkl）──
    if strategy_num == 11:
        return _run_value(index_code, top_n, df, prices, **kwargs)

    # ── 超跌反弹（特殊展示因子明细）──
    if strategy_num == 9:
        return _run_oversold(df, prices, label, top_n)

    # ── 通用流程：读信号列 → 取最新一天 → 排序输出 ──
    signal = df[signal_col]
    # 取最新一天
    dates = signal.index.get_level_values('date').unique()
    signal = signal[signal.index.get_level_values('date') == dates[-1]].droplevel('date')
    signal = signal.dropna()

    if signal.empty:
        print("  无符合条件的标的")
        return []

    ranking = signal.sort_values(ascending=ascending)
    picks = [(s, ranking[s]) for s in ranking.head(top_n).index]
    print_latest_picks(picks, prices, label)
    print()
    return picks


def _run_oversold(df, prices, label, top_n):
    """超跌反弹：展示 bias/RSI/回撤因子明细"""
    last = df.index.get_level_values('date').max()
    sub = df[df.index.get_level_values('date') == last]

    # 读取预计算列（去掉 date 层级，只剩 stock）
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


def _run_value(index_code, top_n, df, prices, **kwargs):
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
