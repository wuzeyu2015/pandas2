"""
AKShare API 接口测试 — 覆盖生产代码用到的全部 11 个接口

参考: common.py / selector_base.py / selector_sector.py / selector_value.py / main.py
"""
import time
import akshare as ak
import pandas as pd


def test(name, func):
    t0 = time.time()
    try:
        df = func()
        t = time.time() - t0
        if df is not None and not df.empty:
            print(f"  ✅ {name}: {len(df)} 行, {t:.1f}s")
            if isinstance(df, pd.DataFrame):
                print(f"     列: {df.columns.tolist()[:8]}")
            return df
        else:
            print(f"  ⚠️  {name}: 返回空, {t:.1f}s")
    except Exception as e:
        print(f"  ❌ {name}: {str(e)[:80]}, {time.time()-t0:.1f}s")
    return None


if __name__ == '__main__':
    print("\n" + "=" * 55)
    print("AKShare 接口测试 — 生产代码覆盖")
    print("=" * 55)

    # 1. A股日线行情（前复权）— common.py / selector_base.py
    print("\n--- stock_zh_a_daily (A股日线前复权) ---")
    test("日线(贵州茅台)", lambda: ak.stock_zh_a_daily(symbol='sh600519', adjust='qfq',
                                         start_date='20260601', end_date='20260617'))

    # 2. 全市场股票列表 — common.py / selector_base.py
    print("\n--- stock_info_a_code_name (全市场股票) ---")
    test("全市场代码名称", lambda: ak.stock_info_a_code_name())

    # 3. 沪市股票列表（备用）— common.py / selector_base.py
    print("\n--- stock_info_sh_name_code (沪市) ---")
    test("沪市股票", lambda: ak.stock_info_sh_name_code())

    # 4. 深市股票列表（备用）— common.py / selector_base.py
    print("\n--- stock_info_sz_name_code (深市) ---")
    test("深市股票", lambda: ak.stock_info_sz_name_code())

    # 5. 指数成分股 — common.py
    print("\n--- index_stock_cons (指数成分股) ---")
    test("沪深300", lambda: ak.index_stock_cons(symbol='000300'))
    test("中证500", lambda: ak.index_stock_cons(symbol='000905'))
    test("申万银行", lambda: ak.index_stock_cons(symbol='801190'))
    test("中证金融", lambda: ak.index_stock_cons(symbol='000914'))
    test("中证芯片", lambda: ak.index_stock_cons(symbol='H30007'))

    # 6. ETF 日线行情 — selector_sector.py / main.py
    print("\n--- fund_etf_hist_sina (ETF日线) ---")
    test("银行ETF(512800)", lambda: ak.fund_etf_hist_sina(symbol='sh512800'))
    test("芯片ETF(159995)", lambda: ak.fund_etf_hist_sina(symbol='sz159995'))
    test("红利ETF(510880)", lambda: ak.fund_etf_hist_sina(symbol='sh510880'))

    # 7. ETF 持仓 — selector_sector.py
    print("\n--- fund_portfolio_hold_em (ETF持仓) ---")
    test("银行ETF持仓", lambda: ak.fund_portfolio_hold_em(symbol='512800', date='2026'))
    test("芯片ETF持仓", lambda: ak.fund_portfolio_hold_em(symbol='159995', date='2026'))

    # 8. 财务摘要(BVPS/ROE) — main.py
    print("\n--- stock_financial_abstract (财务摘要) ---")
    test("贵州茅台", lambda: ak.stock_financial_abstract(symbol='600519'))
    test("招商银行", lambda: ak.stock_financial_abstract(symbol='600036'))

    # 9. 分红数据 — main.py
    print("\n--- stock_dividend_cninfo (分红) ---")
    test("贵州茅台", lambda: ak.stock_dividend_cninfo(symbol='600519'))
    test("招商银行", lambda: ak.stock_dividend_cninfo(symbol='600036'))

    # 10. 分红明细 — selector_value.py
    print("\n--- stock_history_dividend_detail (分红明细) ---")
    test("贵州茅台", lambda: ak.stock_history_dividend_detail(symbol='600519', indicator='分红'))

    # 11. 交易日历 — selector_base.py
    print("\n--- tool_trade_date_hist_sina (交易日历) ---")
    test("交易日历", lambda: ak.tool_trade_date_hist_sina())

    # 12. 多线程全 A 股拉取测试（benchmark）
    print("\n--- stock_zh_a_daily 多线程全量拉取 ---")
    _df_names = test("获取全市场列表", lambda: ak.stock_info_a_code_name())
    if _df_names is not None and not _df_names.empty:
        _codes = _df_names['code'].tolist()
        print(f"  共 {len(_codes)} 只 A 股, 启动 16 线程全量拉取...")

        import concurrent.futures, json
        _results = []
        _t0 = time.time()
        _out_path = 'output/full_a_share_data.md'

        def _fetch(sym):
            sym = str(sym).split('.')[0]
            prefix = 'sh' if sym.startswith(('6', '9')) else 'sz'
            try:
                df = ak.stock_zh_a_daily(symbol=f'{prefix}{sym}', adjust='qfq',
                                          start_date='20260501', end_date='20260617')
                if not df.empty:
                    return {'code': sym, 'rows': len(df), 'start': str(df['date'].iloc[0])[:10],
                            'end': str(df['date'].iloc[-1])[:10]}
            except Exception:
                pass
            return {'code': sym, 'rows': 0, 'start': '', 'end': ''}

        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
            futures = [executor.submit(_fetch, c) for c in _codes]
            for i, f in enumerate(concurrent.futures.as_completed(futures), 1):
                _results.append(f.result())
                if i % 500 == 0:
                    _ok = sum(1 for r in _results if r['rows'] > 0)
                    print(f"    进度: {i}/{len(futures)} 成功 {_ok} 只, {time.time()-_t0:.0f}s")

        _ok = sum(1 for r in _results if r['rows'] > 0)
        _total_rows = sum(r['rows'] for r in _results)
        _t = time.time() - _t0

        # 写入文件
        _lines = [f"# 全 A 股多线程拉取报告\n",
                  f"- 线程数: 16",
                  f"- 总股票数: {len(_codes)}",
                  f"- 成功: {_ok}",
                  f"- 总行数: {_total_rows}",
                  f"- 耗时: {_t:.1f}s",
                  f"- 平均: {_t/max(_ok,1):.2f}s/只\n",
                  f"| 代码 | 行数 | 起始日期 | 截止日期 |",
                  f"|------|------|---------|---------|"]
        for r in sorted(_results, key=lambda x: x['code']):
            _lines.append(f"| {r['code']} | {r['rows']} | {r['start']} | {r['end']} |")

        with open(_out_path, 'w') as f:
            f.write('\n'.join(_lines))
        print(f"  ✅ 全量拉取完成: {_ok}/{len(_codes)} 成功, 共 {_total_rows} 行, {_t:.1f}s")
        print(f"     └─ 已保存: {_out_path}")

    print("\n" + "=" * 55)
    print("测试完成")
    print("=" * 55)
