"""
选股调度入口 — 策略编号 → 调用 factor 模块 → 排序输出

统一处理 fetch_universe、调用因子、排序、打印结果。
各因子只负责计算信号值，不处理选股逻辑。
"""
from selector_base import *

# 策略映射: 编号 → (factor模块名, 显示名称)
STRATEGY_MAP = {
    5:  ('momentum',   '动量选股'),
    6:  ('lowvol',     '低波动选股'),
    7:  ('multi',      '多因子选股'),
    8:  ('reversal',   '短期反转'),
    9:  ('oversold',   '超跌反弹'),
    10: ('meanrevert', '均值回归'),
    11: ('value',      '价值选股'),
}


def run(strategy_num, index_code=None, top_n=10, **kwargs):
    """
    选股入口

    Args:
        strategy_num: 策略编号 (5-11)
        index_code: 选股范围 (None=全A)
        top_n: 输出只数
        **kwargs: 传递给 factor.calc() 的额外参数（如 value 的 mode）
    """
    if strategy_num not in STRATEGY_MAP:
        print(f"无效策略编号: {strategy_num}")
        return []

    mod_name, label = STRATEGY_MAP[strategy_num]
    print(f"{label}")
    print("=" * 60)

    # 获取数据
    import importlib
    mod = importlib.import_module(f'factor.{mod_name}')

    # 特殊处理：value 和 oversold 需要额外的数据处理
    if strategy_num == 11:  # value
        return _run_value(mod, index_code, top_n, kwargs.get('mode', 'pb_roe'))
    if strategy_num == 9:  # oversold
        return _run_oversold(mod, index_code, top_n, **kwargs)

    # 通用流程：取数据 → 算因子 → 排序 → 输出
    df = fetch_universe(index_code=index_code)
    prices = df['close'].unstack('stock')

    signal = mod.calc(df)
    # 如果是 MultiIndex Series，取最新一天
    if isinstance(signal, pd.Series) and isinstance(signal.index, pd.MultiIndex):
        dates = signal.index.get_level_values('date').unique()
        last_date = dates[-1]
        signal = signal[signal.index.get_level_values('date') == last_date].droplevel('date')

    signal = signal.dropna()

    # reversal 升序（跌幅最大排最前），其他降序
    ascending = (strategy_num == 8 or strategy_num == 10)  # reversal, meanrevert
    ranking = signal.sort_values(ascending=ascending)
    picks = [(s, ranking[s]) for s in ranking.head(top_n).index]
    print_latest_picks(picks, prices, label)
    return picks


def _run_value(mod, index_code, top_n, mode):
    """价值选股特殊处理：需加载基本面数据"""
    df = fetch_universe(index_code=index_code)
    all_stocks = df.index.get_level_values('stock').unique().tolist()
    prices = df['close'].unstack('stock')

    pb_dict, roe_dict, div_dict = mod.load_fundamentals(all_stocks, prices, need_div=(mode == 'pb_div'))

    if mode == 'pb_div':
        scores = mod.calc_pb_div(all_stocks, pb_dict, div_dict)
        print(f"  筛选: PB < 1（破净）")
    else:
        scores = mod.calc_pb_roe(all_stocks, pb_dict, roe_dict)
        print(f"  BP_zscore × 0.4 + ROE_zscore × 0.6")

    if scores.empty:
        print("  无符合条件的标的")
        return []

    picks = [(s, scores[s]) for s in scores.head(top_n).index]
    print(f"\n{'排名':>4} {'代码':>12} {'名称':>10} {'收盘价':>8} {'得分':>10}")
    print("-" * 50)
    for i, (stock, score) in enumerate(picks, 1):
        name_str = get_stock_name(stock)
        close = prices[stock].iloc[-1] if stock in prices.columns else 0
        pb = pb_dict.get(stock, 0)
        roe = roe_dict.get(stock, 0)
        div = 0
        if 'div_dict' in dir():
            div = div_dict.get(stock, 0) if 'div_dict' in dir() else 0

        extra = f"  PB={pb:.2f}"
        if mode == 'pb_roe' and roe:
            extra += f"  ROE={roe:.1f}%"
        if mode == 'pb_div':
            div_out = div_dict.get(stock, 0)
            extra += f"  股息率={div_out:.2f}%" if div_out else ""

        print(f"{i:>4} {stock:>12} {name_str:>10} {close:>8.2f} {score:>10.4f}{extra}")
    print()
    return picks


def _run_oversold(mod, index_code, top_n, **kwargs):
    """超跌反弹特殊处理：需展示因子明细"""
    df = fetch_universe(index_code=index_code)
    high = df['high'].unstack('stock')
    close = df['close'].unstack('stock')
    prices = close

    scores = mod.calc(df)
    if scores.empty:
        # 展示最接近的几只
        bias = ((close - close.rolling(20).mean()) / close.rolling(20).mean()).iloc[-1]
        rsi = mod.calc_rsi(close, 6).iloc[-1]
        high_20 = high.rolling(20).max()
        dd = ((high_20 - close) / high_20).iloc[-1]
        factors = pd.DataFrame({'bias': bias, 'rsi': rsi, 'dd': dd}).dropna()
        bias_only = factors[factors['bias'] < -0.05]
        print("  当前无满足条件的超跌反弹标的（乖离率<-5% 且 RSI<30 且 回撤>15%）")
        if not bias_only.empty:
            print(f"  乖离率<-5% 的股票有 {len(bias_only)} 只，但 RSI 或回撤条件未满足")
            print(f"  最超跌的前5只:")
            for s in bias_only.nsmallest(5, 'bias').index:
                r = bias_only.loc[s]
                print(f"    {s:>12} {get_stock_name(s):>8}  乖离率 {r['bias']*100:+.1f}%  RSI {r['rsi']:.1f}  回撤 {r['dd']*100:.1f}%")
        return []

    picks = [(s, scores[s]) for s in scores.head(top_n).index]
    print_latest_picks(picks, prices, "超跌反弹选股")
    # 因子明细
    print(f"\n  {'代码':>12} {'名称':>8} {'乖离率':>8} {'RSI':>6} {'回撤':>6} {'得分':>8}")
    print("  " + "-" * 54)
    bias = ((close - close.rolling(20).mean()) / close.rolling(20).mean()).iloc[-1]
    rsi = mod.calc_rsi(close, 6).iloc[-1]
    high_20 = high.rolling(20).max()
    dd = ((high_20 - close) / high_20).iloc[-1]
    for s, sc in picks:
        print(f"  {s:>12} {get_stock_name(s):>8} {bias[s]*100:>+7.1f}% {rsi[s]:>5.1f} {dd[s]*100:>5.1f}% {sc:>8.2f}")
    print()
    return picks
