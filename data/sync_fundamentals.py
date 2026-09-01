"""基本面数据 / 股息率同步"""
import os, time, threading
import pandas as pd
from common import yesterday
from core.data import data_feed

FO_CACHE = 'data/fundamentals.pkl'


def sync_fundamentals():
    """同步 BVPS / PB / ROE 基本面数据"""
    df_cache = pd.read_pickle(data_feed.cache_file)
    all_stocks = df_cache.index.get_level_values('stock').unique().tolist()
    prices = df_cache['close'].unstack('stock')
    log = []

    if os.path.exists(FO_CACHE):
        df_fund = pd.read_pickle(FO_CACHE)
        print(f"  已缓存 {len(df_fund)} 只, 用最新价重算 PB...")
        for stock in df_fund.index:
            bvps = df_fund.loc[stock, 'bvps'] if 'bvps' in df_fund.columns else None
            if pd.notna(bvps) and bvps > 0 and stock in prices.columns:
                cp = prices[stock].iloc[-1]
                if pd.notna(cp):
                    df_fund.loc[stock, 'pb'] = cp / bvps
        latest_date = df_cache.index.get_level_values('date').max().strftime('%Y-%m-%d')
        df_fund['fund_date'] = latest_date
        pd.to_pickle(df_fund, FO_CACHE)
        log.append(f"基本面: BVPS缓存+最新价→实时PB ({len(df_fund)}只, {latest_date})")
    else:
        # 首次：从 Sina stock_financial_abstract 构建
        print(f"  首次构建 BVPS+ROE 缓存, {len(all_stocks)} 只, 启动 16 线程...")
        import akshare as ak
        import concurrent.futures
        records = []
        lock = threading.Lock()
        t0 = time.time()

        def _fetch_one(stock):
            sym = stock.split('.')[0]
            try:
                df = ak.stock_financial_abstract(symbol=sym)
                cols = [c for c in df.columns if c.isdigit() and len(c) == 8]
                if not cols:
                    return None
                latest = cols[0]
                bvps = df[df['指标'] == '每股净资产'][latest].values[0]
                bvps = float(bvps) if pd.notna(bvps) else None
                if not bvps or bvps <= 0:
                    return None
                ni = df[df['指标'] == '净利润'][latest].values[0]
                na = df[df['指标'] == '股东权益合计(净资产)'][latest].values[0]
                roe = (float(ni) / float(na)) * 100 if pd.notna(ni) and pd.notna(na) and float(na) > 0 else None
                cp = prices[stock].iloc[-1] if stock in prices.columns else None
                pb = cp / bvps if pd.notna(cp) and cp > 0 else None
                return {'stock': stock, 'bvps': bvps, 'pb': pb, 'roe': roe}
            except Exception:
                pass
            return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
            futures = [executor.submit(_fetch_one, s) for s in all_stocks]
            for i, f in enumerate(concurrent.futures.as_completed(futures), 1):
                result = f.result()
                if result is not None:
                    with lock:
                        records.append(result)
                if i % 500 == 0:
                    print(f"  进度: {i}/{len(all_stocks)} (成功{len(records)}只, {time.time()-t0:.0f}s)")

        df_fund = pd.DataFrame(records).set_index('stock')
        df_fund['fund_date'] = df_cache.index.get_level_values('date').max().strftime('%Y-%m-%d')
        pd.to_pickle(df_fund, FO_CACHE)
        print(f"  BVPS缓存完成: {len(df_fund)} 只")
        log.append(f"基本面: Sina BVPS+ROE 缓存 ({len(df_fund)}只)")
    return log, df_fund


def sync_dividend(df_fund):
    """同步股息率"""
    import concurrent.futures
    from common import yesterday
    prices = pd.read_pickle(data_feed.cache_file)['close'].unstack('stock')

    print(f"  全量更新 {len(df_fund)} 只, 启动 16 线程...")
    import akshare as ak
    results = []
    lock = threading.Lock()
    t0 = time.time()

    def _fetch_one(stock):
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
                                return {'stock': stock, 'div_yield': total_div / 10 / cp * 100}
        except Exception:
            pass
        return {'stock': stock, 'div_yield': None}

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
        futures = [executor.submit(_fetch_one, s) for s in df_fund.index]
        for i, f in enumerate(concurrent.futures.as_completed(futures), 1):
            with lock:
                results.append(f.result())
            if i % 500 == 0:
                _ok = sum(1 for r in results if r['div_yield'] is not None)
                print(f"  进度: {i}/{len(df_fund)} (成功{_ok}只, {time.time()-t0:.0f}s)")

    for r in results:
        if r['div_yield'] is not None:
            df_fund.loc[r['stock'], 'div_yield'] = r['div_yield']
        else:
            df_fund.loc[r['stock'], 'div_yield'] = None

    pd.to_pickle(df_fund, FO_CACHE)
    n_have = df_fund['div_yield'].notna().sum()
    return f"股息率: {n_have}只有数据, {time.time()-t0:.0f}s"
