"""
价值选股 — PB-ROE + 破净高股息 双模式

数据:
  每股净资产 → stock_financial_abstract (Sina)
  实时 PB = 最新价 / 每股净资产
  ROE → stock_financial_analysis_indicator (同花顺)

用法:
    from selector_value import select
    select()                     # PB-ROE
    select(mode='pb_div')        # 破净高股息
"""

from selector_base import *
import pandas as pd
import numpy as np

FO_CACHE = '.fundamentals_cache.pkl'


def load_fundamentals(stocks, prices):
    """
    加载基本面数据，用最新股价算实时 PB

    Returns:
        (pb_dict, roe_dict, div_dict)
    """
    if not os.path.exists(FO_CACHE):
        print("  ⚠ .fundamentals_cache.pkl 缺失，请先运行 sync")
        return {}, {}, {}

    df_all = pd.read_pickle(FO_CACHE)
    df = df_all[df_all.index.isin(stocks)].copy()

    if df.empty:
        return {}, {}, {}

    pb = {}
    for stock in df.index:
        bvps = df.loc[stock, 'bvps'] if 'bvps' in df.columns else None
        if pd.notna(bvps) and bvps > 0 and stock in prices.columns:
            curr_price = prices[stock].iloc[-1]
            if pd.notna(curr_price) and curr_price > 0:
                pb[stock] = curr_price / bvps

    roe = df['roe'].to_dict() if 'roe' in df.columns else {}
    roe = {k: v for k, v in roe.items() if pd.notna(v) and v > 0}

    div = df['div_yield'].to_dict() if 'div_yield' in df.columns else {}
    div = {k: v for k, v in div.items() if pd.notna(v) and v > 0}

    return pb, roe, div


def select_pb_roe(stocks, pb_dict, roe_dict, top_n):
    data = {}
    for s in stocks:
        p = pb_dict.get(s)
        r = roe_dict.get(s)
        if p and 0 < p < 5 and r and r > 0:
            data[s] = {'bp': 1.0 / p, 'roe': r, 'pb': p}

    if not data:
        return [], {}

    factors = pd.DataFrame.from_dict(data, orient='index')
    factors['bp_z'] = zscore(factors['bp'])
    factors['roe_z'] = zscore(factors['roe'])
    factors['score'] = factors['bp_z'] * 0.4 + factors['roe_z'] * 0.6
    factors = factors.sort_values('score', ascending=False)

    picks = [(s, factors.loc[s, 'score']) for s in factors.head(top_n).index]
    pb_show = factors['pb'].to_dict()
    return picks, pb_show


def select_pb_div(stocks, pb_dict, div_dict, top_n):
    data = {}
    for s in stocks:
        p = pb_dict.get(s)
        d = div_dict.get(s)
        if p and 0 < p < 1 and d and d > 0:
            data[s] = {'bp': 1.0 / p, 'div': d, 'pb': p}

    if not data:
        return [], {}

    factors = pd.DataFrame.from_dict(data, orient='index')
    factors['score'] = zscore(factors['bp']) + zscore(factors['div'])
    factors = factors.sort_values('score', ascending=False)

    picks = [(s, factors.loc[s, 'score']) for s in factors.head(top_n).index]
    pb_show = factors['pb'].to_dict()
    return picks, pb_show


def select(top_n=10, index_code='000300', max_stocks=500, mode='pb_roe'):
    mode_name = {'pb_roe': 'PB-ROE', 'pb_div': '破净高股息'}
    print(f"价值选股 ({mode_name.get(mode, mode)})")
    print("=" * 60)

    df = fetch_universe(index_code=index_code, max_stocks=max_stocks)
    all_stocks = df.index.get_level_values('stock').unique().tolist()
    prices = df['close'].unstack('stock')

    pb_dict, roe_dict, div_dict = load_fundamentals(all_stocks, prices)

    if mode == 'pb_div':
        picks, pb_show = select_pb_div(all_stocks, pb_dict, div_dict, top_n)
        print(f"  筛选: PB < 1（破净）")
    else:
        picks, pb_show = select_pb_roe(all_stocks, pb_dict, roe_dict, top_n)
        print(f"  BP_zscore × 0.4 + ROE_zscore × 0.6")

    if not picks:
        print("  无符合条件的标的")
        return []

    print(f"\n{'排名':>4} {'代码':>12} {'名称':>10} {'收盘价':>8} {'得分':>10}")
    print("-" * 50)
    for i, (stock, score) in enumerate(picks, 1):
        name_str = ""
        try:
            info = jqdatasdk.get_security_info(stock)
            name_str = info.display_name if info else ""
        except Exception:
            pass
        close = prices[stock].iloc[-1] if stock in prices.columns else 0
        pb = pb_show.get(stock, 0)
        roe = roe_dict.get(stock, 0)
        div = div_dict.get(stock, 0)
        extra = f"  PB={pb:.2f}"
        if mode == 'pb_roe' and roe:
            extra += f"  ROE={roe:.1f}%"
        if mode == 'pb_div' and div:
            extra += f"  股息率={div:.2f}%"
        print(f"{i:>4} {stock:>12} {name_str:>10} {close:>8.2f} {score:>10.4f}{extra}")
    print()

    return picks


if __name__ == '__main__':
    import sys
    mode = sys.argv[1] if len(sys.argv) > 1 else 'pb_roe'
    select(mode=mode)
