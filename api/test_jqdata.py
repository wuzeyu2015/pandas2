"""
JQData (聚宽) 接口测试 — 验证各 API 可用性和返回格式
"""
import jqdatasdk
import pandas as pd

# auth
jq_user = '18380280516'
jq_pass = '306116315yY'
jqdatasdk.auth(jq_user, jq_pass)


def test(name, func):
    t0 = time.time()
    try:
        result = func()
        t = time.time() - t0
        if result is not None:
            if isinstance(result, pd.DataFrame):
                print(f"  ✅ {name}: {len(result)} 行 x {len(result.columns)} 列, {t:.1f}s")
                print(f"     列: {result.columns.tolist()[:8]}")
            elif isinstance(result, list):
                print(f"  ✅ {name}: {len(result)} 条, 前3={result[:3]}, {t:.1f}s")
            else:
                print(f"  ✅ {name}: {type(result).__name__} = {str(result)[:60]}, {t:.1f}s")
            return result
        else:
            print(f"  ⚠️  {name}: 返回空, {t:.1f}s")
    except Exception as e:
        t = time.time() - t0
        msg = str(e)
        if '超过' in msg and '查询限制' in msg:
            print(f"  ⏳ {name}: 日限额超限, {t:.1f}s")
        else:
            print(f"  ❌ {name}: {msg[:80]}, {t:.1f}s")
    return None


if __name__ == '__main__':
    print("\n=== 基础信息 ===")
    test("get_all_securities(股票)", lambda: jqdatasdk.get_all_securities(['stock']))
    test("get_security_info(兴业)", lambda: jqdatasdk.get_security_info('601166.XSHG'))
    test("get_all_trade_days", lambda: jqdatasdk.get_all_trade_days())

    print("\n=== 行情数据 ===")
    test("get_price(兴业,近5日)", lambda: jqdatasdk.get_price(
        '601166.XSHG', start_date='20260601', end_date='20260612',
        frequency='1d', fields=['open', 'close', 'low', 'high', 'volume']))

    print("\n=== 指数成分股 ===")
    test("get_index_stocks(沪深300)", lambda: jqdatasdk.get_index_stocks('000300.XSHG', date='20260225'))
    test("get_index_stocks(中证500)", lambda: jqdatasdk.get_index_stocks('000905.XSHG', date='20260225'))

    print("\n=== 基本面(估值) ===")
    q_val = jqdatasdk.query(
        jqdatasdk.valuation.code,
        jqdatasdk.valuation.pe_ratio,
        jqdatasdk.valuation.pb_ratio,
        jqdatasdk.valuation.market_cap,
    ).filter(jqdatasdk.valuation.code.in_(['601166.XSHG', '601818.XSHG']))
    test("valuation(兴业+光大)", lambda: jqdatasdk.get_fundamentals(q_val))

    # ★ 股息率 TTM — 直接取值
    q_div = jqdatasdk.query(
        jqdatasdk.valuation.code,
        jqdatasdk.valuation.dividend_ratio,  # 股息率 TTM(%)
    ).filter(jqdatasdk.valuation.code.in_(['601166.XSHG', '601818.XSHG', '300604.XSHE', '603019.XSHG']))
    test("valuation.dividend_ratio(4只)", lambda: jqdatasdk.get_fundamentals(q_div, date='2026-03-01'))

    print("\n=== 基本面(财务指标) ===")
    q_ind = jqdatasdk.query(
        jqdatasdk.indicator.code,
        jqdatasdk.indicator.roe,
        jqdatasdk.indicator.eps,
    ).filter(jqdatasdk.indicator.code.in_(['601166.XSHG', '601818.XSHG']))
    test("indicator(兴业+光大)", lambda: jqdatasdk.get_fundamentals(q_ind))

    print("\n=== 行业分类 ===")
    test("get_industry_stocks(申万银行)", lambda: jqdatasdk.get_industry_stocks('sw_bank', date='2026-01-04'))
    test("get_industry_stocks(申万食品饮料)", lambda: jqdatasdk.get_industry_stocks('sw_food_and_beverage', date='2026-01-04'))

    print("\n=== 交易日 ===")
    test("get_trade_days", lambda: jqdatasdk.get_trade_days(start_date='20260601', end_date='20260612'))
    test("is_trade_day(今天)", lambda: jqdatasdk.is_trade_day('2026-06-14'))
