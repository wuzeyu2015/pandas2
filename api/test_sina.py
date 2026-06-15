"""
AKShare (新浪源) 接口测试 — 验证各 API 可用性和返回格式
"""
import time
import akshare as ak
import pandas as pd


def test(name, func):
    try:
        df = func()
        if df is not None and not df.empty:
            print(f"  ✅ {name}: {len(df)} 行")
            if isinstance(df, pd.DataFrame):
                print(f"     列: {df.columns.tolist()[:8]}")
            return df
        else:
            print(f"  ⚠️  {name}: 返回空")
    except Exception as e:
        print(f"  ❌ {name}: {str(e)[:80]}")
    return None


if __name__ == '__main__':
    print("\n=== ETF 行情 ===")
    test("fund_etf_hist_sina(银行ETF)", lambda: ak.fund_etf_hist_sina(symbol='sh512800'))

    print("\n=== 指数成分股 ===")
    test("index_stock_cons(沪深300)", lambda: ak.index_stock_cons(symbol='000300'))
    test("index_stock_cons(中证500)", lambda: ak.index_stock_cons(symbol='000905'))
    test("index_stock_cons(申万银行)", lambda: ak.index_stock_cons(symbol='801190'))
    test("index_stock_cons(中证金融)", lambda: ak.index_stock_cons(symbol='000914'))

    print("\n=== 财务数据 ===")
    test("stock_financial_abstract(兴业)", lambda: ak.stock_financial_abstract(symbol='601166'))
    test("stock_financial_analysis_indicator(兴业)", lambda: ak.stock_financial_analysis_indicator(symbol='601166', start_year='2025'))

    print("\n=== 分红数据 ===")
    test("stock_history_dividend_detail(兴业)", lambda: ak.stock_history_dividend_detail(symbol='601166', indicator='分红'))
    # ★ 股息率 TTM: stock_dividend_cninfo 有报告时间字段, 可准确算最近完整财年
    test("stock_dividend_cninfo(兴业)", lambda: ak.stock_dividend_cninfo(symbol='601166'))
    test("stock_dividend_cninfo(光大)", lambda: ak.stock_dividend_cninfo(symbol='601818'))
    test("stock_dividend_cninfo(长川科技)", lambda: ak.stock_dividend_cninfo(symbol='300604'))
    test("stock_dividend_cninfo(中科曙光)", lambda: ak.stock_dividend_cninfo(symbol='603019'))

    print("\n=== 个股行情 ===")
    test("stock_zh_a_daily(兴业,复权)", lambda: ak.stock_zh_a_daily(symbol='sh601166', adjust='qfq',
                                        start_date='20260601', end_date='20260612'))
    test("stock_zh_a_daily(光大,不复权)", lambda: ak.stock_zh_a_daily(symbol='sh601818', adjust='',
                                        start_date='20260601', end_date='20260612'))

    print("\n=== 基金持仓(板块轮选用) ===")
    test("fund_portfolio_hold_em(银行ETF)", lambda: ak.fund_portfolio_hold_em(symbol='512800', date='2026'))
    test("fund_portfolio_hold_em(芯片ETF)", lambda: ak.fund_portfolio_hold_em(symbol='159995', date='2026'))
