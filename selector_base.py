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


def fetch_universe(index_code='000300', start='20250501', end=None, max_stocks=None):
    """
    从全 A 股缓存中按指数过滤成分股数据

    Args:
        index_code: 指数代码或简称 (hs300/zz2000/sw_bank/csi_finance 等)
        start: 开始日期
        end: 结束日期（默认昨日）
        max_stocks: 限制返回股票数
    """
    if end is None:
        end = yesterday()

    # 解析 index_code
    index_code = resolve_universe(index_code) if isinstance(index_code, str) else index_code

    # 检查缓存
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
            need_build = False  # 补充完成后不重建

    if need_build:
        print("首次构建全 A 股缓存...")
        _build_cache(start, end)

    df_cache = pd.read_pickle(CACHE_FILE)

    # 全A模式: 不过滤成分股
    if index_code is None:
        stocks = df_cache.index.get_level_values('stock').unique().tolist()
        df = df_cache[df_cache.index.get_level_values('stock').isin(stocks)]
        print(f"获取 {df.index.get_level_values('stock').nunique()} 只股票 (全A), "
              f"{df.index.get_level_values('date').nunique()} 个交易日")
        return df

    # 按指数成分股过滤
    stocks = get_universe_stocks(index_code, date=yesterday())
    if not stocks:
        print(f"  成分股列表为空，从全缓存取所有股票")
        stocks = df_cache.index.get_level_values('stock').unique().tolist()

    if max_stocks:
        stocks = stocks[:max_stocks]

    df = df_cache[df_cache.index.get_level_values('stock').isin(stocks)]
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


# ─── 因子工具 ───────────────────────────────────────

def zscore(s):
    """横截面标准化 (中位数-MAD)"""
    med = s.median()
    mad = (s - med).abs().median() * 1.4826
    return (s.clip(med - 3 * mad, med + 3 * mad) - med) / (mad + 1e-8)


def simulate_rebalance(df, signal_col, top_n=10, rebalance_months=1):
    """
    模拟定期调仓

    Args:
        df: MultiIndex(date, stock) 数据
        signal_col: 信号列名
        top_n: 每期选股数
        rebalance_months: 调仓间隔月数

    Returns:
        (portfolio_df, metrics_dict, latest_picks, signals)
    """
    dates = sorted(df.index.get_level_values('date').unique())
    prices = df['close'].unstack('stock')

    monthly = pd.Series(dates).groupby(pd.Series(dates).dt.to_period('M')).last().tolist()
    rebalance_dates = monthly[::rebalance_months]
    signals = df[signal_col].unstack('stock')

    cash = 1_000_000.0
    holdings = {}
    daily_values = []
    latest_picks = []

    for date in dates:
        if date in rebalance_dates and date in signals.index:
            ranking = signals.loc[date].dropna().sort_values(ascending=False)
            picks = ranking.head(top_n).index.tolist()
            latest_picks = [(s, ranking[s]) for s in picks]
            target_weight = 1.0 / len(picks)

            sell_value = 0
            for s in list(holdings.keys()):
                if s not in picks and s in prices.columns and pd.notna(prices.loc[date, s]):
                    sell_value += holdings[s] * prices.loc[date, s]
                    del holdings[s]
            cash += sell_value

            for s in picks:
                if s in prices.columns and pd.notna(prices.loc[date, s]):
                    target_value = cash * target_weight
                    holdings[s] = holdings.get(s, 0) + target_value / prices.loc[date, s]
                    cash -= target_value
            cash = max(cash, 0)

        total = cash
        for s, shares in list(holdings.items()):
            if s in prices.columns and pd.notna(prices.loc[date, s]):
                total += shares * prices.loc[date, s]
            else:
                del holdings[s]
        daily_values.append(total)

    portfolio = pd.DataFrame({'value': daily_values}, index=dates)
    ret = portfolio['value'].pct_change().dropna()
    total_ret = portfolio['value'].iloc[-1] / portfolio['value'].iloc[0] - 1

    metrics = {
        'start_date': dates[0].date(),
        'end_date': dates[-1].date(),
        'initial_cash': 1_000_000,
        'final_value': portfolio['value'].iloc[-1],
        'total_return': total_ret * 100,
        'annual_return': ((1 + total_ret) ** (252 / max(len(ret), 1)) - 1) * 100,
        'max_drawdown': (portfolio['value'] / portfolio['value'].cummax() - 1).min() * 100,
        'sharpe': (ret.mean() / ret.std() * np.sqrt(252)) if ret.std() > 0 else 0,
        'trade_count': len(rebalance_dates),
    }
    return portfolio, metrics, latest_picks, signals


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
