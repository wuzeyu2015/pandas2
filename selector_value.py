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


def load_fundamentals(stocks, prices, need_div=False):
    """
    加载基本面数据，用最新股价算实时 PB

    Args:
        stocks: 股票代码列表
        prices: 价格 DataFrame
        need_div: 是否懒加载股息率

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

    # 懒加载股息率：只补缺数据的
    if need_div:
        import akshare as ak
        import time as _time
        need_fetch = [s for s in stocks if s not in div]
        changed = False
        df_fund = pd.read_pickle(FO_CACHE)
        for i, stock in enumerate(need_fetch):
            sym = stock.split('.')[0]
            try:
                detail = ak.stock_history_dividend_detail(symbol=sym, indicator='分红')
                if not detail.empty:
                    detail['ann_date'] = pd.to_datetime(detail['公告日期'], errors='coerce')
                    detail['ex_date'] = pd.to_datetime(detail['除权除息日'], errors='coerce')
                    # 按公告日期归属财年：1-6月归上一财年(年终分红)，7-12月归当年(中期)
                    detail['fy'] = detail['ann_date'].apply(
                        lambda d: d.year - 1 if d.month <= 6 else d.year if pd.notna(d) else -1
                    )
                    # 去重：同一笔分红有预案+实施两条，按(派息, 财年)去重保留实施
                    detail['进度'] = pd.Categorical(detail['进度'], categories=['预案', '实施'], ordered=True)
                    detail = detail.sort_values('进度')
                    detail = detail.drop_duplicates(subset=['派息', 'fy'], keep='last')
                    # 取最近完整财年
                    cur_year = pd.Timestamp.now().year
                    fy_div = detail[detail['fy'] > 0].groupby('fy')['派息'].sum()
                    complete_fy = fy_div[fy_div.index < cur_year]
                    if not complete_fy.empty:
                        latest_fy = complete_fy.index[-1]
                        annual_div = complete_fy[latest_fy]
                    else:
                        annual_div = detail.iloc[-1]['派息']
                    dps = annual_div / 10  # 元/股/年
                    if dps > 0 and stock in prices.columns:
                        cp = prices[stock].iloc[-1]
                        if pd.notna(cp) and cp > 0:
                            div_yield = dps / cp * 100
                            div[stock] = div_yield
                            df_fund.loc[stock, 'div_yield'] = div_yield
                            changed = True
            except Exception:
                pass
            _time.sleep(0.15)
            if (i+1) % 10 == 0:
                print(f"  股息率进度: {i+1}/{len(need_fetch)}", end='\r')
        if changed:
            pd.to_pickle(df_fund, FO_CACHE)
            print(f"  懒加载股息率: {sum(1 for v in div.values() if v>0)} 只")
        else:
            print("  无新股息率数据")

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

    pb_dict, roe_dict, div_dict = load_fundamentals(all_stocks, prices, need_div=(mode=='pb_div'))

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
        name_str = get_stock_name(stock)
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
