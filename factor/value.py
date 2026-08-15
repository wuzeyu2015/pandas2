"""价值因子：PB-ROE / 破净高股息"""
import os
import pandas as pd
import numpy as np
from common import get_stock_name, _to_jqcode, resolve_universe
from factor.tools import zscore

FO_CACHE = 'data/fundamentals.pkl'


def load_fundamentals(stocks, prices, need_div=False):
    """加载基本面数据，用最新股价算实时 PB"""
    if not os.path.exists(FO_CACHE):
        print("  ⚠ data/fundamentals.pkl 缺失，请先运行 sync")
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
        need_fetch = [s for s in stocks if s not in div]
        changed = False
        df_fund = pd.read_pickle(FO_CACHE)
        for i, stock in enumerate(need_fetch):
            sym = stock.split('.')[0]
            try:
                df_d = ak.stock_dividend_cninfo(symbol=sym)
                if not df_d.empty and '分红类型' in df_d.columns:
                    annual = df_d[df_d['分红类型'].str.contains('年度', na=False)]
                    if not annual.empty:
                        years = annual['报告时间'].str.extract(r'(\d{4})')[0].unique()
                        if len(years) > 0:
                            latest_fy = sorted(years)[-1]
                            fy_data = df_d[df_d['报告时间'].str.contains(latest_fy)]
                            total_div = fy_data['派息比例'].sum()
                            if total_div > 0 and stock in prices.columns:
                                cp = prices[stock].iloc[-1]
                                if pd.notna(cp) and cp > 0:
                                    div_yield = total_div / 10 / cp * 100
                                    div[stock] = div_yield
                                    df_fund.loc[stock, 'div_yield'] = div_yield
                                    changed = True
            except Exception:
                pass
            if (i+1) % 10 == 0:
                print(f"  股息率进度: {i+1}/{len(need_fetch)}", end='\r')
        if changed:
            pd.to_pickle(df_fund, FO_CACHE)

    return pb, roe, div


def calc_pb_roe(stocks, pb_dict, roe_dict):
    """
    PB-ROE 因子打分
    返回 Series(stock → score)，不满足条件的返回 NaN
    """
    data = {}
    for s in stocks:
        p = pb_dict.get(s)
        r = roe_dict.get(s)
        if p and 0 < p < 5 and r and r > 0:
            data[s] = {'bp': 1.0 / p, 'roe': r}

    if not data:
        return pd.Series(dtype=float)

    factors = pd.DataFrame.from_dict(data, orient='index')
    factors['score'] = zscore(factors['bp']) * 0.4 + zscore(factors['roe']) * 0.6
    return factors['score'].sort_values(ascending=False)


def calc_pb_div(stocks, pb_dict, div_dict):
    """
    破净高股息因子打分
    返回 Series(stock → score)，不满足条件的返回 NaN
    """
    data = {}
    for s in stocks:
        p = pb_dict.get(s)
        d = div_dict.get(s)
        if p and 0 < p < 1 and d and d > 0:
            data[s] = {'bp': 1.0 / p, 'div': d}

    if not data:
        return pd.Series(dtype=float)

    factors = pd.DataFrame.from_dict(data, orient='index')
    factors['score'] = zscore(factors['bp']) + zscore(factors['div'])
    return factors['score'].sort_values(ascending=False)


def calc(df, mode='pb_roe'):
    """
    统一入口：接受 OHLCV DataFrame，返回 Series(stock → score)

    Args:
        df: MultiIndex(date, stock) OHLCV DataFrame
        mode: 'pb_roe' 或 'pb_div'

    Returns:
        Series(stock → score)
    """
    stocks = df.index.get_level_values('stock').unique().tolist()
    prices = df['close'].unstack('stock')

    pb_dict, roe_dict, div_dict = load_fundamentals(stocks, prices, need_div=(mode == 'pb_div'))

    if mode == 'pb_div':
        return calc_pb_div(stocks, pb_dict, div_dict)
    return calc_pb_roe(stocks, pb_dict, roe_dict)
