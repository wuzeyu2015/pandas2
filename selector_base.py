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


def simulate_rebalance(df, signal_col, top_n=10, rebalance_freq='M', verbose=False, stop_loss_pct=0.10, stop_loss_atr=None):
    """
    模拟定期调仓

    Args:
        df: MultiIndex(date, stock) 数据
        signal_col: 信号列名
        top_n: 每期选股数
        rebalance_freq: 调仓频率，'M'=每月, 'W'=每周, '2W'=每两周
        verbose: 打印调仓明细
        stop_loss_pct: 止损阈值，如 0.15 表示跌破成本价15%清仓

    Returns:
        (portfolio_df, metrics_dict, latest_picks, signals)
    """
    dates = sorted(df.index.get_level_values('date').unique())
    prices = df['close'].unstack('stock')
    atr = df['atr_14'].unstack('stock') if stop_loss_atr else None

    # 按频率取调仓日（每个周期最后一个交易日）
    idx = pd.DatetimeIndex(dates)
    rebalance_dates = pd.Series(dates).groupby(idx.to_period(rebalance_freq)).last().tolist()
    signals = df[signal_col].unstack('stock')

    cash = 1_000_000.0
    pos = {}  # {stock: {'shares': N, 'cost': total_cost}}
    daily_values = []
    latest_picks = []

    for date in dates:
        curr = prices.loc[date] if date in prices.index else None

        # 止损检查（每日）
        if curr is not None and (stop_loss_pct > 0 or stop_loss_atr):
            for s in list(pos.keys()):
                entry = pos[s]['cost'] / pos[s]['shares']
                cp = curr[s] if s in curr.index and pd.notna(curr[s]) else None
                if cp is None:
                    continue
                # ATR 动态止损优先
                if stop_loss_atr and atr is not None:
                    a = atr.loc[date, s] if s in atr.columns and pd.notna(atr.loc[date, s]) else None
                    if a is not None and cp < entry - stop_loss_atr * a:
                        sv = pos[s]['shares'] * cp
                        profit = sv - pos[s]['cost']
                        profit_pct = profit / pos[s]['cost'] * 100
                        cash += sv
                        if verbose:
                            print(f"  \u26d4ATR\u6b62\u635f {get_stock_name(s):>8} {s:>12}  \u5356\u51fa\u4ef7 {cp:.2f}  ATR={a:.2f}  \u4e8f\u635f {profit_pct:.2f}%")
                        del pos[s]
                        continue
                # 固定百分比止损
                if stop_loss_pct > 0 and cp / entry - 1 < -stop_loss_pct:
                    sv = pos[s]['shares'] * cp
                    profit = sv - pos[s]['cost']
                    profit_pct = profit / pos[s]['cost'] * 100
                    cash += sv
                    if verbose:
                        print(f"  \u26d4\u6b62\u635f {get_stock_name(s):>8} {s:>12}  \u5356\u51fa\u4ef7 {cp:.2f}  \u4e8f\u635f {profit_pct:.2f}%")
                    del pos[s]

        # 调仓
        if date in rebalance_dates and date in signals.index:
            ranking = signals.loc[date].dropna().sort_values(ascending=False)
            picks = ranking.head(top_n).index.tolist()
            latest_picks = [(s, ranking[s]) for s in picks]
            if picks:
                target_weight = 1.0 / len(picks)

                sell_value = 0
                sold = []
                for s in list(pos.keys()):
                    if s in prices.columns and pd.notna(prices.loc[date, s]):
                        cp = prices.loc[date, s]
                        sv = pos[s]['shares'] * cp
                        profit = sv - pos[s]['cost']
                        profit_pct = profit / pos[s]['cost'] * 100
                        sell_value += sv
                        sold.append((s, cp, sv, profit_pct))
                        del pos[s]
                cash += sell_value
    
                bought = []
                for s in picks:
                    if s in prices.columns and pd.notna(prices.loc[date, s]):
                        cp = prices.loc[date, s]
                        target_value = cash * target_weight
                        shares = target_value / cp
                        pos[s] = {'shares': pos.get(s, {}).get('shares', 0) + shares,
                                  'cost': pos.get(s, {}).get('cost', 0) + target_value}
                        cash -= target_value
                        bought.append((s, cp, shares, target_value))
                cash = max(cash, 0)
    
                if verbose:
                    total_value = cash + sum(pos[s]['shares'] * prices.loc[date, s]
                                            for s in pos if s in prices.columns)
                    ret_since_start = (total_value / 1_000_000 - 1) * 100
                    print(f"\n  {date.date()}  {'='*40}")
                    if sold:
                        for s, cp, sv, pp in sold:
                            sign = "+" if pp >= 0 else ""
                            print(f"    \u5356\u51fa {get_stock_name(s):>8} {s:>12}  \u4ef7\u683c {cp:>8.2f}  \u6536\u5165 {sv:>8,.0f}  \u6536\u76ca {sign}{pp:.2f}%")
                    print(f"    \u73b0\u91d1: {cash:>10,.0f}")
                    for s, cp, shares, cost in bought:
                        print(f"    \u4e70\u5165 {get_stock_name(s):>8} {s:>12}  \u4ef7\u683c {cp:>8.2f}  {shares:>6.0f}\u80a1  \u82b1\u8d39 {cost:>8,.0f}")
                    print(f"    \u7ec4\u5408\u4ef7\u503c: {total_value:>10,.0f}  \u7d2f\u8ba1\u6536\u76ca: {ret_since_start:>+6.2f}%")
    
        total = cash
        for s, p in list(pos.items()):
            if s in prices.columns and pd.notna(prices.loc[date, s]):
                total += p['shares'] * prices.loc[date, s]
            else:
                del pos[s]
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
