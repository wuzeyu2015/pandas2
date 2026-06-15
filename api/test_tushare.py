"""
Tushare 接口测试 — 验证各 API 可用性和频率限制
"""
import time
import tushare as ts
import pandas as pd

pro = ts.pro_api('68bfb2cf8339b7530d8285e5929f6bfd240ce0adae5b2bc1e69632b0')


def test(name, func):
    """测试接口并打印结果"""
    try:
        df = func()
        if df is not None and not df.empty:
            print(f"  ✅ {name}: {len(df)} 行, 列={df.columns.tolist()[:6]}")
            return df
        else:
            print(f"  ⚠️  {name}: 返回空")
    except Exception as e:
        msg = str(e)
        if '频率超限' in msg:
            print(f"  ⏳ {name}: 频率超限")
        elif '权限' in msg:
            print(f"  🔒 {name}: 无权限 - {msg[:50]}")
        else:
            print(f"  ❌ {name}: {msg[:80]}")
    return None


if __name__ == '__main__':
    print("\n=== 行情接口 ===")
    # ★ 股息率 TTM: dv_ttm (全市场一次调用)
    #   频率限制: 免费版 1次/小时, 按接口名不限单只股票
    #   用法: pro.daily_basic(trade_date='20260612', fields='ts_code,dv_ttm')
    test("daily_basic(单只)", lambda: pro.daily_basic(
        ts_code='601166.SH', trade_date='20260612',
        fields='ts_code,trade_date,close,dv_ttm,dv_ratio'))

    test("daily_basic(全市场)", lambda: pro.daily_basic(
        trade_date='20260612',
        fields='ts_code,trade_date,close,dv_ttm,dv_ratio'))

    test("daily(单只)", lambda: pro.daily(
        ts_code='601166.SH', start_date='20260601', end_date='20260612'))

    test("daily(全市场按日期)", lambda: pro.daily(
        trade_date='20260612'))

    print("\n=== 财务接口 ===")
    test("dividend", lambda: pro.dividend(
        ts_code='601166.SH', start_date='20250101', end_date='20260601'))

    test("fin_indicator", lambda: pro.fin_indicator(
        ts_code='601166.SH', start_date='20250101', end_date='20260601'))

    test("fina_indicator", lambda: pro.fina_indicator(
        ts_code='601166.SH', start_date='20250101', end_date='20260601'))

    test("income", lambda: pro.income(
        ts_code='601166.SH', start_date='20250101', end_date='20260601'))

    print("\n=== 参考数据 ===")
    test("stock_basic", lambda: pro.stock_basic(
        exchange='', list_status='L',
        fields='ts_code,symbol,name,area,industry,list_date'))

    test("trade_cal", lambda: pro.trade_cal(
        exchange='SSE', start_date='20260601', end_date='20260614'))

    print("\n=== 指数 ===")
    test("index_daily", lambda: pro.index_daily(
        ts_code='000300.SH', start_date='20260601', end_date='20260612'))

    test("index_member", lambda: pro.index_member(
        index_code='000300.SH'))
