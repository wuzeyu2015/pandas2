"""
Tushare 接口测试 — 验证各 API 可用性和频率限制
成功返回的数据写入 output/test_tushare/ 目录，避免因频率限制丢失结果
"""
import os, time
from datetime import datetime, timedelta
import tushare as ts
import pandas as pd

pro = ts.pro_api('68bfb2cf8339b7530d8285e5929f6bfd240ce0adae5b2bc1e69632b0')

OUT_DIR = 'output/test_tushare'
os.makedirs(OUT_DIR, exist_ok=True)

_today = datetime.now()
_yesterday = (_today - timedelta(days=1)).strftime('%Y%m%d')
_90d_ago = (_today - timedelta(days=90)).strftime('%Y%m%d')
_365d_ago = (_today - timedelta(days=365)).strftime('%Y%m%d')

# 探测最新可用交易日（Tushare 免费版有数据延迟）
_latest_trade_date = _yesterday
try:
    _probe = pro.daily(ts_code='601166.SH', start_date=_90d_ago, end_date=_yesterday)
    if _probe is not None and not _probe.empty:
        _latest_trade_date = str(_probe['trade_date'].max())
        print(f"[信息] 最新可用交易日: {_latest_trade_date}")
except Exception:
    pass


def _safe_name(name):
    """将中文名转为安全的文件名"""
    return name.replace('/', '_').replace(' ', '_').replace('(', '').replace(')', '')


def test(name, func):
    """测试接口并打印结果，成功时保存到文件"""
    t0 = time.time()
    try:
        result = func()
        t = time.time() - t0
        if result is not None and not (isinstance(result, pd.DataFrame) and result.empty):
            # 打印
            if isinstance(result, pd.DataFrame):
                print(f"  ✅ {name}: {len(result)} 行 x {len(result.columns)} 列, {t:.1f}s")
                print(f"     列: {result.columns.tolist()[:6]}")
            elif isinstance(result, list):
                print(f"  ✅ {name}: {len(result)} 条, 前3={result[:3]}, {t:.1f}s")
            else:
                print(f"  ✅ {name}: {type(result).__name__} = {str(result)[:60]}, {t:.1f}s")

            # 保存到文件
            fname = _safe_name(name) + '.md'
            fpath = os.path.join(OUT_DIR, fname)
            if isinstance(result, pd.DataFrame):
                result.to_markdown(fpath, index=False)
            elif isinstance(result, list):
                with open(fpath, 'w') as f:
                    f.write('\n'.join(str(x) for x in result))
            else:
                with open(fpath, 'w') as f:
                    f.write(str(result))
            print(f"     └─ 已保存: {fpath}")

            return result
        else:
            print(f"  ⚠️  {name}: 返回空, {t:.1f}s")
    except Exception as e:
        t = time.time() - t0
        msg = str(e)
        if '频率超限' in msg:
            print(f"  ⏳ {name}: 频率超限, {t:.1f}s")
        elif '权限' in msg:
            print(f"  🔒 {name}: 无权限 - {msg[:50]}, {t:.1f}s")
        else:
            print(f"  ❌ {name}: {msg[:80]}, {t:.1f}s")
    return None


if __name__ == '__main__':
    print(f"\n输出目录: {OUT_DIR}/")

    print("\n=== 行情接口 ===")
    # ★ 股息率 TTM: dv_ttm (全市场一次调用)
    #   频率限制: 免费版 1次/小时, 按接口名不限单只股票
    #   用法: pro.daily_basic(trade_date='20260612', fields='ts_code,dv_ttm')

    # test("daily_basic(单只)", lambda: pro.daily_basic(
    #     ts_code='601166.SH', trade_date=_latest_trade_date,
    #     fields='ts_code,trade_date,close,dv_ttm,dv_ratio'))

    test("daily_basic(全市场)", lambda: pro.daily_basic(
        trade_date=_latest_trade_date,
        fields='ts_code,trade_date,close,dv_ttm,dv_ratio'))

    test("daily(单只)", lambda: pro.daily(
        ts_code='601166.SH', start_date=_90d_ago, end_date=_latest_trade_date))

    test("daily(全市场按日期)", lambda: pro.daily(
        trade_date=_latest_trade_date))

    test("pro_bar(前复权)", lambda: ts.pro_bar(
        ts_code='601166.SH', adj='qfq', start_date=_90d_ago, end_date=_latest_trade_date))

    print("\n=== 财务接口 ===")
    test("dividend", lambda: pro.dividend(
        ts_code='601166.SH', start_date=_365d_ago, end_date=_latest_trade_date))

    test("fin_indicator", lambda: pro.fin_indicator(
        ts_code='601166.SH', start_date='20250101', end_date=_latest_trade_date))

    test("fina_indicator", lambda: pro.fina_indicator(
        ts_code='601166.SH', start_date='20250101', end_date=_latest_trade_date))

    test("income", lambda: pro.income(
        ts_code='601166.SH', start_date='20250101', end_date=_latest_trade_date))

    print("\n=== 参考数据 ===")
    test("stock_basic", lambda: pro.stock_basic(
        exchange='', list_status='L',
        fields='ts_code,symbol,name,area,industry,list_date'))

    test("trade_cal", lambda: pro.trade_cal(
        exchange='SSE', start_date=_90d_ago, end_date=_latest_trade_date))

    print("\n=== 指数 ===")
    test("index_daily", lambda: pro.index_daily(
        ts_code='000300.SH', start_date=_90d_ago, end_date=_latest_trade_date))

    test("index_member", lambda: pro.index_member(
        index_code='000300.SH'))
