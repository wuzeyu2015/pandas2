"""数据层 — 缓存管理与股票池过滤

原 selector_base.py 拆分而来。
缓存文件:
  data/stocks.pkl               全 A 股 OHLCV
  data/stocks_with_factors.pkl  含因子列
"""
import os
import time
import threading
import pandas as pd
from common import _to_jqcode, resolve_universe, get_stock_name, get_universe_stocks
from config import BLACKLIST, MIN_PRICE, MAX_STALE_DAYS


class DataFeed:
    """数据源：全 A 股缓存 + 按指数过滤成分股"""

    CACHE_FILE = 'data/stocks.pkl'
    FACTOR_CACHE_FILE = 'data/stocks_with_factors.pkl'

    def __init__(self, cache_file: str = None, factor_cache_file: str = None):
        self.cache_file = cache_file or self.CACHE_FILE
        self.factor_cache_file = factor_cache_file or self.FACTOR_CACHE_FILE

    # ─── 对外接口 ──────────────────────────────────

    def fetch_universe(self, index_code='000300', start='20250701', end=None,
                       max_stocks=None, exclude_st=True, use_factors=True):
        """
        按指数过滤成分股数据

        Args:
            index_code: 指数代码或简称 (hs300/zz2000/sw_bank/csi_finance 等)
            start: 开始日期
            end: 结束日期（默认昨日）
            max_stocks: 限制返回股票数
            exclude_st: 是否过滤 ST/*ST/退市 股票
            use_factors: 是否使用因子缓存 (stocks_with_factors.pkl)
        """
        if end is None:
            from common import yesterday
            end = yesterday()

        # use_factors 模式：从因子缓存读取
        if use_factors:
            index_code = resolve_universe(index_code) if isinstance(index_code, str) else index_code
            if not os.path.exists(self.factor_cache_file):
                print(f"  因子缓存不存在，自动生成中...")
                from data.process import sync_factors
                sync_factors()
            df_cache = pd.read_pickle(self.factor_cache_file)
            print(f"  从 {self.factor_cache_file} 读取")
            return self._filter_universe(df_cache, index_code, start, end, max_stocks, exclude_st)

        # 原始模式：从 stocks.pkl 读取（缓存管理 + 过滤）
        index_code = resolve_universe(index_code) if isinstance(index_code, str) else index_code

        want_end = pd.Timestamp(end).date()
        need_build = True

        if os.path.exists(self.cache_file):
            df_cache = pd.read_pickle(self.cache_file)
            cached_end = df_cache.index.get_level_values('date').max().date()

            if cached_end >= want_end:
                need_build = False
            else:
                gap = (want_end - cached_end).days
                if gap >= 5 or (gap > 0 and self._has_trade_days(cached_end, want_end)):
                    print(f"缓存到 {cached_end}, 补充到 {want_end}...")
                    self._supplement_cache(df_cache, cached_end, want_end)
                need_build = False

        if need_build:
            print("首次构建全 A 股缓存...")
            self._build_cache(start, end)

        df_cache = pd.read_pickle(self.cache_file)
        return self._filter_universe(df_cache, index_code, start, end, max_stocks, exclude_st)

    # ─── 过滤 ──────────────────────────────────────

    def _filter_universe(self, df_cache, index_code, start, end, max_stocks, exclude_st):
        """按日期、成分股、ST/黑名单/酒 过滤"""
        start_ts = pd.Timestamp(start)
        end_ts = pd.Timestamp(end)
        df_cache = df_cache[(df_cache.index.get_level_values('date') >= start_ts) &
                            (df_cache.index.get_level_values('date') <= end_ts)]

        stocks = None
        if index_code is None:
            stocks = df_cache.index.get_level_values('stock').unique().tolist()
        else:
            stocks = get_universe_stocks(index_code)
            if not stocks:
                print(f"  成分股列表为空，从全缓存取所有股票")
                stocks = df_cache.index.get_level_values('stock').unique().tolist()
            if max_stocks:
                stocks = stocks[:max_stocks]

        df = df_cache[df_cache.index.get_level_values('stock').isin(stocks)]
        if exclude_st:
            df = df[~df.index.get_level_values('stock').map(
                lambda s: 'ST' in get_stock_name(s).upper() or '退' in get_stock_name(s))]
        if BLACKLIST:
            df = df[~df.index.get_level_values('stock').isin(BLACKLIST)]
        df = df[~df.index.get_level_values("stock").map(lambda s: "酒" in get_stock_name(s))]

        # 排除退市/仙股: 窗口内最新价低于面值退市线
        last_close = df['close'].groupby('stock').last()
        df = df[~df.index.get_level_values('stock').isin(
            last_close[last_close < MIN_PRICE].index)]

        # 排除停牌/退市: 距窗口末尾 MAX_STALE_DAYS 天无交易
        _dates = pd.Series(df.index.get_level_values('date'),
                           index=df.index.get_level_values('stock'))
        last_dates = _dates.groupby(level=0).max()
        window_end = df.index.get_level_values('date').max()
        stale = last_dates[last_dates < window_end - pd.Timedelta(days=MAX_STALE_DAYS)].index
        df = df[~df.index.get_level_values('stock').isin(stale)]

        tag = "全A" if index_code is None else ""
        print(f"获取 {df.index.get_level_values('stock').nunique()} 只股票 {tag}, "
              f"{df.index.get_level_values('date').nunique()} 个交易日")
        return df

    # ─── 缓存构建 ──────────────────────────────────

    def _has_trade_days(self, cached_end, want_end):
        """检查日期区间是否有交易日"""
        try:
            import akshare as ak
            df = ak.tool_trade_date_hist_sina()
            trade_days = pd.to_datetime(df['trade_date'])
            return any((cached_end < d.date() <= want_end) for d in trade_days)
        except Exception:
            return True

    def _get_all_stocks(self):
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

    def _build_cache(self, start, end):
        """全 A 股全量提取（AKShare 新浪源，前复权，16 线程并发）"""
        import akshare as ak
        import concurrent.futures
        from common import silence, yesterday

        silence(True)
        all_stocks = self._get_all_stocks()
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
        pd.to_pickle(df_hist, self.cache_file)
        print(f"  ✅ 已保存 {self.cache_file} ({len(df_hist)}行, "
              f"{df_hist.index.get_level_values('stock').nunique()}只)")

    def _supplement_cache(self, df_cache, cached_end, want_end):
        """AKShare 增量补充缺失交易日（前复权，16 线程并发）"""
        import akshare as ak
        import concurrent.futures
        from common import silence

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

        pd.to_pickle(df_full, self.cache_file)
        print(f"  缓存已更新 ({len(df_full)}行)")


# ─── 模块级单例（保持旧调用方简单） ────────────────
data_feed = DataFeed()
