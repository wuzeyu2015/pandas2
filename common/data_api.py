"""Common 包 — 数据获取（AKShare 新浪源）"""
import os
import pandas as pd
from common.codes import _to_jqcode, _to_akcode
from common.utils import _SILENT, yesterday


def GetStockDatApi(code, start='20250501', end=None):
    """获取单只股票日线数据（AKShare 新浪源，前复权）"""
    if end is None:
        end = yesterday()
    ak_code = _to_akcode(code)
    try:
        import akshare as ak
        df = ak.stock_zh_a_daily(symbol=ak_code, adjust='qfq',
                                  start_date=start, end_date=end)
        if df.empty:
            return pd.DataFrame()
        df = df.set_index('date')
        df.index = pd.to_datetime(df.index)
        df = df[['open', 'high', 'low', 'close', 'volume']]
        for col in df.columns:
            df[col] = df[col].astype(float)
        if not _SILENT:
            print(f"  获取 {len(df)} 条 [AKShare] {df.index[0].date()} ~ {df.index[-1].date()}")
        return df
    except Exception as e:
        if not _SILENT:
            print(f"  AKShare 失败 [{ak_code}]: {e}")
        return pd.DataFrame()


def get_universe_stocks(index_code='000300', date=None):
    """获取指数成分股列表（从缓存读取，不自动调 API）"""
    import hashlib
    from datetime import datetime
    if date is None:
        today = datetime.now()
        date = today.replace(day=1).strftime("%Y%m%d")
    cache_key = hashlib.md5(f"{index_code}_{date}".encode()).hexdigest()[:12]
    cache_file = f"data/index_cache_{cache_key}.pkl"

    if os.path.exists(cache_file):
        stocks = pd.read_pickle(cache_file)
        if not _SILENT:
            print(f"获取 {len(stocks)} 只成分股 来自 {index_code} (缓存)")
        return stocks

    try:
        import akshare as ak
        sym = index_code.split('.')[0]
        df_cons = ak.index_stock_cons(symbol=sym)
        if df_cons is not None and not df_cons.empty:
            col = [c for c in df_cons.columns if '代码' in c or 'code' in c.lower()][0]
            stocks = df_cons[col].dropna().unique().tolist()
            stocks = [_to_jqcode(s) for s in stocks]
            pd.to_pickle(stocks, cache_file)
            if not _SILENT:
                print(f"获取 {len(stocks)} 只成分股 来自 {sym} (已缓存)")
            return stocks
    except Exception as e:
        if not _SILENT:
            print(f"获取成分股失败 {index_code}: {e}")
    return []


def fetch_multi_stock(codes, start='20250501', end=None):
    """批量获取多只股票的日线数据，返回 MultiIndex (date, stock)"""
    all_dfs = []
    for code in codes:
        df = GetStockDatApi(code, start, end)
        if not df.empty:
            df['stock'] = code
            all_dfs.append(df)
    if not all_dfs:
        return pd.DataFrame()
    df = pd.concat(all_dfs)
    df = df.reset_index().set_index(['index', 'stock'])
    df.index.names = ['date', 'stock']
    return df
