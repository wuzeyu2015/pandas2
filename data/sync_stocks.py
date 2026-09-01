"""A 股 / ETF 缓存同步"""
import os, time
import pandas as pd
from common import yesterday
from core.data import data_feed


def sync_a_shares():
    """同步 A 股行情缓存"""
    from common import yesterday
    want_end = pd.Timestamp(yesterday()).date()
    log = []

    if not os.path.exists(data_feed.cache_file):
        print("  缓存不存在，首次构建...")
        data_feed._build_cache('20250501', yesterday())
        df = pd.read_pickle(data_feed.cache_file)
        log.append(f"A股: 新建 ({df.index.get_level_values('date').nunique()}天, {df.index.get_level_values('stock').nunique()}只)")
    else:
        df = pd.read_pickle(data_feed.cache_file)
        cached_end = df.index.get_level_values('date').max().date()
        if cached_end < want_end:
            data_feed._supplement_cache(df, cached_end, want_end)
            df = pd.read_pickle(data_feed.cache_file)
            log.append(f"A股: {df.index.get_level_values('date').max().date()} ({len(df)}行)")
        else:
            log.append(f"A股: 已最新 ({cached_end})")
    return log


def sync_etf():
    """同步 ETF 缓存"""
    from common import yesterday
    import akshare as ak
    from sector.sector import ETF_POOL
    want_end = pd.Timestamp(yesterday()).date()
    etf_cache = 'data/etf.pkl'
    log = []

    def _sina_sym(code):
        return f"sh{code}" if code.startswith(('5', '6', '9')) else f"sz{code}"

    if os.path.exists(etf_cache):
        df_etf = pd.read_pickle(etf_cache)
        cached_end_etf = df_etf.index.get_level_values('date').max().date()
    else:
        df_etf = pd.DataFrame()
        cached_end_etf = None

    all_new = []
    for code, name in ETF_POOL:
        try:
            df = ak.fund_etf_hist_sina(symbol=_sina_sym(code))
            if df.empty:
                continue
            df['date'] = pd.to_datetime(df['date'])
            if cached_end_etf:
                df = df[df['date'] > pd.Timestamp(cached_end_etf)]
            if df.empty:
                continue
            df = df[df['date'] <= pd.Timestamp(want_end)]
            if df.empty:
                continue
            df['etf'] = code
            all_new.append(df[['date', 'etf', 'open', 'high', 'low', 'close', 'volume']])
        except Exception:
            pass
        time.sleep(0.25)

    if all_new:
        df_new = pd.concat(all_new).set_index(['date', 'etf']).sort_index()
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df_new[col] = df_new[col].astype(float)
        if not df_etf.empty:
            df_full = pd.concat([df_etf, df_new])
            df_full = df_full[~df_full.index.duplicated(keep='last')].sort_index()
        else:
            df_full = df_new
        pd.to_pickle(df_full, etf_cache)
        n_etf = df_full.index.get_level_values('etf').nunique()
        n_day = df_full.index.get_level_values('date').nunique()
        log.append(f"ETF: {df_full.index.get_level_values('date').max().date()} ({n_etf}只×{n_day}天)")
    else:
        log.append(f"ETF: 已最新 ({cached_end_etf})")
    return log
