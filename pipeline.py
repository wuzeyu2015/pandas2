"""
Pipeline — 串联 ①板块轮动 → ②α选股 → ③择时

用法:
    python pipeline.py                 # 全流程
    python pipeline.py --no-timing     # 不跑择时
"""

import sys
from common import yesterday


def step1_sector(top_n=5):
    """① 板块轮动：选方向"""
    print("\n" + "=" * 60)
    print("第一步：板块轮动 — 选方向")
    print("=" * 60)

    from selector_sector import select_etf, fetch_etf_data
    # 先算动量排序
    df = fetch_etf_data()
    if df.empty:
        print("  无 ETF 数据")
        return []

    close = df['close'].unstack('etf')
    daily_ret = close.pct_change().clip(-0.20, 0.20)
    mom = (1 + daily_ret).rolling(20).apply(lambda x: x.prod(), raw=True) - 1
    ranking = mom.iloc[-1].dropna().sort_values(ascending=False)

    print(f"  最新日期: {ranking.index.name or mom.index[-1].date()}")
    print(f"  Top {top_n} 强势板块:")
    picks = []
    for i, (code, score) in enumerate(ranking.head(top_n).items(), 1):
        from selector_sector import ETF_POOL
        name = dict(ETF_POOL).get(code, '')
        price = close[code].iloc[-1]
        print(f"    {i}. {code} {name}  动量 {score:.4f}  现价 {price:.4f}")
        picks.append((code, score))

    return picks


def step2_alpha(etf_picks, top_n_stock=3):
    """② α选股：在板块方向内选个股"""
    print("\n" + "=" * 60)
    print("第二步：α选股 — 方向内选个股")
    print("=" * 60)

    from selector_sector import select_stocks_from_sectors
    picks = select_stocks_from_sectors(etf_picks=etf_picks, top_n_stock=top_n_stock)

    if picks:
        print(f"\n  ▶ 合计推荐 {len(picks)} 只个股")
    return picks


def step3_timing():
    """③ 择时：判断当前是否适合进场"""
    print("\n" + "=" * 60)
    print("第三步：择时 — 大盘状态判断")
    print("=" * 60)

    try:
        import akshare as ak
        import pandas as pd

        df = ak.stock_zh_index_daily(symbol='sh000300')
        df['date'] = pd.to_datetime(df['date'])
        df = df[(df['date'] >= '20260301') & (df['date'] <= yesterday())]
        if df.empty:
            print("  无法获取大盘数据")
            return

        close = df.set_index('date')['close']
        ma20 = close.rolling(20).mean().iloc[-1]
        ma60 = close.rolling(60).mean().iloc[-1]
        current = close.iloc[-1]
        last_date = close.index[-1].date()

        print(f"  沪深300 ({last_date}): 收盘 {current:.0f}")
        print(f"  MA20: {ma20:.0f}  MA60: {ma60:.0f}")

        if current > ma60 and current > ma20:
            print(f"  ✅ 趋势向上 — 适合进场")
        elif current < ma60 and current < ma20:
            print(f"  ⚠️ 趋势向下 — 建议观望或减仓")
        else:
            print(f"  🔶 震荡格局 — 谨慎参与")
    except Exception as e:
        print(f"  择时判断失败: {e}")


def run_pipeline(do_timing=True):
    """运行完整 Pipeline"""
    print("\n📊 量化策略 Pipeline")
    print(f"   日期: {yesterday()}")

    etf_picks = step1_sector()
    if not etf_picks:
        print("\n❌ 无板块数据，终止")
        return

    stock_picks = step2_alpha(etf_picks)

    if do_timing:
        step3_timing()

    print("\n" + "=" * 60)
    print("Pipeline 完成")
    print("=" * 60)
    if stock_picks:
        print(f"推荐个股: {len(stock_picks)} 只")
    print(f"\n后续可单独运行:")
    print(f"  python run.py sector etf          # 只看板块")
    print(f"  python run.py select 5            # 单独选股")
    print(f"  python run.py timing 1 512800     # 择时回测")


if __name__ == '__main__':
    do_timing = '--no-timing' not in sys.argv
    run_pipeline(do_timing=do_timing)
