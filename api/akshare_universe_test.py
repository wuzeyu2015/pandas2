"""
AKShare 统一数据源测试 — 测试所有需要替换的接口
"""
import time
import akshare as ak
import pandas as pd


def test(name, func):
    t0 = time.time()
    try:
        r = func()
        t = time.time() - t0
        if r is not None:
            n = len(r) if hasattr(r, '__len__') else 1
            print(f"  ✅ {name}: {n}条, {t:.1f}s")
            return r
        else:
            print(f"  ⚠️  {name}: 空, {t:.1f}s")
    except Exception as e:
        print(f"  ❌ {name}: {str(e)[:60]}, {time.time()-t0:.1f}s")


if __name__ == '__main__':
    print("\n" + "=" * 55)
    print("AKShare 统一数据源 — 全面测试")
    print("=" * 55)

    print("\n【1. 全市场列表】")
    df_list = test("stock_info_a_code_name", lambda: ak.stock_info_a_code_name())

    print("\n【2. 个股日线行情 — 需要替换get_price】")
    test("新浪 前复权(兴业)", lambda: ak.stock_zh_a_daily(
        symbol='sh601166', adjust='qfq', start_date='20260101', end_date='20260612'))
    test("新浪 后复权(兴业)", lambda: ak.stock_zh_a_daily(
        symbol='sh601166', adjust='hfq', start_date='20260101', end_date='20260612'))
    test("新浪 不复权(兴业)", lambda: ak.stock_zh_a_daily(
        symbol='sh601166', adjust='', start_date='20260101', end_date='20260612'))
    test("腾讯(兴业)", lambda: ak.stock_zh_a_hist_tx(
        symbol='sh601166', start_date='20260101', end_date='20260612'))

    print("\n【3. 批量拉取速度 — 替换全A日线缓存构建】")
    cons = ak.index_stock_cons(symbol='000300')
    sample = cons['品种代码'].head(20).tolist()
    t0 = time.time()
    ok = 0
    for sym in sample:
        prefix = 'sh' if sym.startswith('6') else 'sz'
        try:
            ak.stock_zh_a_daily(symbol=f'{prefix}{sym}', adjust='qfq',
                                start_date='20260101', end_date='20260612')
            ok += 1
        except:
            pass
    t = time.time() - t0
    per = t / len(sample)
    print(f"  单线程: {per:.2f}s/只, 全A5000≈{5000*per/60:.0f}分钟")

    import concurrent.futures
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        list(ex.map(lambda s: ak.stock_zh_a_daily(
            symbol=f'{"sh" if s.startswith("6") else "sz"}{s}', adjust='qfq',
            start_date='20260101', end_date='20260612'), sample[:10]))
    t = time.time() - t0
    per5 = t / 10
    print(f"  5线程: {per5:.2f}s/只, 全A5000≈{5000*per5/60:.0f}分钟")

    print("\n【4. ETF日线 — 已使用】")
    test("fund_etf_hist_sina(银行ETF)", lambda: ak.fund_etf_hist_sina(symbol='sh512800'))

    print("\n【5. 指数成分股 — 需要替换get_index_stocks】")
    test("index_stock_cons(沪深300)", lambda: ak.index_stock_cons(symbol='000300'))
    test("index_stock_cons(中证500)", lambda: ak.index_stock_cons(symbol='000905'))
    test("index_stock_cons(申万银行)", lambda: ak.index_stock_cons(symbol='801190'))

    print("\n【6. 基本面 — 已使用(需替换名称查询)】")
    test("stock_financial_abstract(兴业)", lambda: ak.stock_financial_abstract(symbol='601166'))
    test("stock_individual_info_em(兴业)", lambda: ak.stock_individual_info_em(symbol='601166'))

    print("\n【7. 分红数据 — 已使用】")
    test("stock_dividend_cninfo(兴业)", lambda: ak.stock_dividend_cninfo(symbol='601166'))

    print("\n【8. 交易日历 — 替换get_all_trade_days】")
    test("tool_trade_date_hist_sina", lambda: ak.tool_trade_date_hist_sina())

    print("\n【9. 股票名称 — 替换get_security_info】")
    test("stock_info_a_code_name(名称查)", lambda: ak.stock_info_a_code_name())

    print("\n【10. ETF持仓 — 已使用】")
    test("fund_portfolio_hold_em(银行ETF)", lambda: ak.fund_portfolio_hold_em(symbol='512800', date='2026'))
