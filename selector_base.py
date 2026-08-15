"""
选股策略基类 — 提供共用函数

数据缓存:
  全 A 股 ~5500 只 OHLCV 统一缓存，按指数过滤
"""

import os
import time
import threading
import numpy as np
import pandas as pd
from common import *
from common import _to_jqcode, resolve_universe, get_stock_name

CACHE_FILE = 'data/stocks.pkl'
FACTOR_CACHE_FILE = 'data/stocks_with_factors.pkl'


def fetch_universe(index_code='000300', start='20250701', end=None,
                   max_stocks=None, exclude_st=True, use_factors=True):
    """
    从全 A 股缓存中按指数过滤成分股数据

    Args:
        index_code: 指数代码或简称 (hs300/zz2000/sw_bank/csi_finance 等)
        start: 开始日期
        end: 结束日期（默认昨日）
        max_stocks: 限制返回股票数
        exclude_st: 是否过滤 ST/*ST/退市 股票
        use_factors: 是否使用因子缓存 (stocks_with_factors.pkl)
    """
    if end is None:
        end = yesterday()

    # use_factors 模式：从因子缓存读取
    if use_factors:
        index_code = resolve_universe(index_code) if isinstance(index_code, str) else index_code
        if not os.path.exists(FACTOR_CACHE_FILE):
            print(f"  因子缓存不存在，自动生成中...")
            from data.process import sync_factors
            sync_factors()
        df_cache = pd.read_pickle(FACTOR_CACHE_FILE)
        print(f"  从 {FACTOR_CACHE_FILE} 读取")
        return _filter_universe(df_cache, index_code, start, end, max_stocks, exclude_st)

    # 原始模式：从 stocks.pkl 读取（缓存管理 + 过滤）
    index_code = resolve_universe(index_code) if isinstance(index_code, str) else index_code

    want_end = pd.Timestamp(end).date()
    need_build = True

    if os.path.exists(CACHE_FILE):
        df_cache = pd.read_pickle(CACHE_FILE)
        cached_end = df_cache.index.get_level_values('date').max().date()
        cached_count = df_cache.index.get_level_values('stock').nunique()

        if cached_end >= want_end:
            need_build = False
        else:
            gap = (want_end - cached_end).days
            if gap >= 5 or (gap > 0 and _has_trade_days(cached_end, want_end)):
                print(f"缓存到 {cached_end}, 补充到 {want_end}...")
                _supplement_cache(df_cache, cached_end, want_end)
            need_build = False

    if need_build:
        print("首次构建全 A 股缓存...")
        _build_cache(start, end)

    df_cache = pd.read_pickle(CACHE_FILE)
    return _filter_universe(df_cache, index_code, start, end, max_stocks, exclude_st)


def _filter_universe(df_cache, index_code, start, end, max_stocks, exclude_st):
    """按日期、成分股、ST/黑名单/酒 过滤"""
    start_ts = pd.Timestamp(start)
    end_ts = pd.Timestamp(end)
    df_cache = df_cache[(df_cache.index.get_level_values('date') >= start_ts) &
                         (df_cache.index.get_level_values('date') <= end_ts)]

    if index_code is None:
        stocks = df_cache.index.get_level_values('stock').unique().tolist()
        df = df_cache[df_cache.index.get_level_values('stock').isin(stocks)]
        if exclude_st:
            df = df[~df.index.get_level_values('stock').map(lambda s: 'ST' in get_stock_name(s).upper() or '退' in get_stock_name(s))]
        if BLACKLIST:
            df = df[~df.index.get_level_values('stock').isin(BLACKLIST)]
        df = df[~df.index.get_level_values("stock").map(lambda s: "酒" in get_stock_name(s))]
        print(f"获取 {df.index.get_level_values('stock').nunique()} 只股票 (全A), "
              f"{df.index.get_level_values('date').nunique()} 个交易日")
        return df

    stocks = get_universe_stocks(index_code)
    if not stocks:
        print(f"  成分股列表为空，从全缓存取所有股票")
        stocks = df_cache.index.get_level_values('stock').unique().tolist()

    if max_stocks:
        stocks = stocks[:max_stocks]

    df = df_cache[df_cache.index.get_level_values('stock').isin(stocks)]
    if exclude_st:
        df = df[~df.index.get_level_values('stock').map(lambda s: 'ST' in get_stock_name(s).upper() or '退' in get_stock_name(s))]
    if BLACKLIST:
        df = df[~df.index.get_level_values('stock').isin(BLACKLIST)]
    df = df[~df.index.get_level_values("stock").map(lambda s: "酒" in get_stock_name(s))]
    print(f"获取 {df.index.get_level_values('stock').nunique()} 只股票, "
          f"{df.index.get_level_values('date').nunique()} 个交易日")
    return df


def _has_trade_days(cached_end, want_end):
    """检查日期区间是否有交易日"""
    try:
        import akshare as ak
        df = ak.tool_trade_date_hist_sina()
        trade_days = pd.to_datetime(df['trade_date'])
        return any((cached_end < d.date() <= want_end) for d in trade_days)
    except Exception:
        return True


def _get_all_stocks():
    """获取全市场股票列表（沪市+深市，兼容北交所故障）"""
    import akshare as ak
    try:
        df = ak.stock_info_a_code_name()
        return df['code'].tolist()
    except Exception:
        pass
    # 备用：沪市+深市
    stocks = []
    try:
        df_sh = ak.stock_info_sh_name_code()
        stocks.extend(df_sh['证券代码'].tolist())
    except Exception:
        pass
    try:
        df_sz = ak.stock_info_sz_name_code()
        stocks.extend(df_sz['A股代码'].tolist())
    except Exception:
        pass
    return stocks


def _build_cache(start, end):
    """全 A 股全量提取（AKShare 新浪源，前复权，16 线程并发）"""
    import akshare as ak
    import concurrent.futures
    silence(True)

    all_stocks = _get_all_stocks()
    if not all_stocks:
        print("  ❌ 无法获取A股列表")
        return
    print(f"  共 {len(all_stocks)} 只 A 股, 启动 16 线程...")

    all_dfs = []
    lock = threading.Lock()
    t0 = time.time()

    def _fetch_one(sym_raw):
        sym = str(sym_raw).split('.')[0]
        prefix = 'sh' if sym.startswith(('6', '9')) else 'sz'
        try:
            df = ak.stock_zh_a_daily(symbol=f'{prefix}{sym}', adjust='qfq',
                                      start_date=start, end_date=end)
            if not df.empty:
                df['stock'] = _to_jqcode(sym_raw)
                return df[['date', 'stock', 'open', 'high', 'low', 'close', 'volume']]
        except Exception:
            pass
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
        futures = [executor.submit(_fetch_one, s) for s in all_stocks]
        for i, f in enumerate(concurrent.futures.as_completed(futures), 1):
            result = f.result()
            if result is not None:
                with lock:
                    all_dfs.append(result)
            if i % 500 == 0:
                print(f"  进度: {i}/{len(all_stocks)} 成功 {len(all_dfs)} 只, {time.time()-t0:.0f}s")

    if not all_dfs:
        print("  ❌ AKShare 无有效数据返回")
        return

    df_hist = pd.concat(all_dfs)
    df_hist['date'] = pd.to_datetime(df_hist['date'])
    for col in ['open', 'close', 'low', 'high', 'volume']:
        df_hist[col] = df_hist[col].astype(float)
    df_hist = df_hist.set_index(['date', 'stock']).sort_index()
    pd.to_pickle(df_hist, CACHE_FILE)
    print(f"  ✅ 已保存 {CACHE_FILE} ({len(df_hist)}行, {df_hist.index.get_level_values("stock").nunique()}只)")

def _supplement_cache(df_cache, cached_end, want_end):
    """AKShare 增量补充缺失交易日（前复权，16 线程并发）"""
    import akshare as ak
    import concurrent.futures
    silence(True)

    all_stocks = df_cache.index.get_level_values('stock').unique().tolist()
    print(f"  补充 {len(all_stocks)} 只, {cached_end}~{want_end}, 启动 16 线程...")

    all_new = []
    lock = threading.Lock()
    t0 = time.time()
    start_str = cached_end.strftime('%Y%m%d')
    end_str = want_end.strftime('%Y%m%d')

    def _fetch_one(stock):
        sym = stock.split('.')[0]
        prefix = 'sh' if sym.startswith(('6', '9')) else 'sz'
        try:
            df = ak.stock_zh_a_daily(symbol=f'{prefix}{sym}', adjust='qfq',
                                      start_date=start_str, end_date=end_str)
            if not df.empty:
                df = df[pd.to_datetime(df['date']).dt.date > cached_end]
                if not df.empty:
                    df['stock'] = stock
                    return df[['date', 'stock', 'open', 'high', 'low', 'close', 'volume']]
        except Exception:
            pass
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
        futures = [executor.submit(_fetch_one, s) for s in all_stocks]
        for i, f in enumerate(concurrent.futures.as_completed(futures), 1):
            result = f.result()
            if result is not None:
                with lock:
                    all_new.append(result)
            if i % 500 == 0:
                print(f"  进度: {i}/{len(all_stocks)} ({len(all_new)}成功, {time.time()-t0:.0f}s)")

    if not all_new:
        print("  无需补充")
        return

    df_new = pd.concat(all_new)
    df_new['date'] = pd.to_datetime(df_new['date'])
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df_new[col] = df_new[col].astype(float)
    df_new = df_new.set_index(['date', 'stock']).sort_index()

    if df_cache is not None:
        df_full = pd.concat([df_cache, df_new])
        df_full = df_full[~df_full.index.duplicated(keep='last')].sort_index()
    else:
        df_full = df_new

    pd.to_pickle(df_full, CACHE_FILE)
    print(f"  缓存已更新 ({len(df_full)}行)")


# ─── 因子工具（从 factor/tools 导入）───────────────
from factor.tools import zscore
from config import BLACKLIST


def print_selector_report(name, metrics):
    """打印选股回测报告"""
    print(f"\n{'='*60}")
    print(f"{name}")
    print(f"{'='*60}")
    print(f"期间: {metrics['start_date']} ~ {metrics['end_date']}")
    print(f"初始资金: {metrics['initial_cash']:,.0f}")
    print(f"最终资产: {metrics['final_value']:,.2f}")
    print(f"总收益率: {metrics['total_return']:+.2f}%")
    print(f"年化收益: {metrics['annual_return']:+.2f}%")
    print(f"最大回撤: {metrics['max_drawdown']:.2f}%")
    print(f"夏普比率: {metrics['sharpe']:.4f}")
    print(f"调仓次数: {metrics['trade_count']}")
    print('='*60)


def print_latest_picks(picks, prices, name):
    """打印最新一期选股结果"""
    if not picks:
        return
    last_dt = prices.index[-1]
    last_str = last_dt.date() if hasattr(last_dt, 'date') else str(last_dt)[:10]
    print(f"\n▶ {name} — 最新持仓 ({last_str}):")
    print(f"{'排名':>4} {'代码':>12} {'名称':>10} {'收盘价':>8} {'信号值':>10}")
    print("-" * 50)
    for i, (stock, score) in enumerate(picks, 1):
        name_str = get_stock_name(stock)
        close = prices[stock].iloc[-1] if stock in prices.columns else 0
        print(f"{i:>4} {stock:>12} {name_str:>10} {close:>8.2f} {score:>10.4f}")
    print()
