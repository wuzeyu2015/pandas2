"""
个股策略工具箱 — CLI 入口

用法:
    python run.py                        # 交互式菜单
    python run.py sync                   # 同步数据到最新
    python run.py clean                  # 删除所有缓存
    python run.py select 5               # 动量选股
    python run.py select 5 zz500         # 中证500动量选股
    python run.py backtest 5             # 动量选股回测
    python run.py timing 1 600519        # 双均线择时
    python run.py pipeline               # 全流程
    python run.py sector etf             # ETF轮动
    python run.py sector history         # 板块历史
"""

import sys, os
from common import resolve_universe, yesterday


# ─── 策略配置 ──────────────────────────────────────────
SELECTORS = [
    ('5', 'selector_momentum', '动量选股', '选过去涨幅最高的 10 只'),
    ('6', 'selector_lowvol', '低波动选股', '选波动率最低的 10 只'),
    ('7', 'selector_multi', '多因子选股', '动量+低波动+EP 综合打分'),
    ('8', 'selector_reversal', '短期反转', '过去5日跌幅最大的10只'),
    ('9', 'selector_oversold', '超跌反弹', '乖离率+RSI+回撤 超卖标的'),
    ('10', 'selector_meanrevert', '均值回归', '布林带Z-score < -1.5'),
    ('11', 'selector_value', '价值选股', 'PB-ROE / 破净高股息'),
]

TIMING_STRATS = [
    ('1', 'ma_cross', 'MaCrossStrategy', '双均线交叉', '金叉买入/死叉卖出', {'fast': 10, 'slow': 30}),
    ('2', 'breakout', 'BreakoutStrategy', '通道突破', '突破N日高点买入/跌破低点卖出', {'period': 20, 'exit_period': 10}),
    ('3', 'macd_strategy', 'MacdStrategy', 'MACD 策略', 'MACD金叉/死叉', {'fast': 12, 'slow': 26, 'signal': 9}),
    ('4', 'bollinger', 'BollingerStrategy', '布林带', '下轨买入/上轨卖出', {'period': 20, 'devfactor': 2.0}),
]


# ─── 调度函数 ─────────────────────────────────────────

def run_select(choice, index_code=None, **kwargs):
    """运行选股"""
    idx = resolve_universe(index_code)
    for num, mod_name, *_ in SELECTORS:
        if num == choice:
            mod = __import__(mod_name)
            mod.select(index_code=idx, **kwargs)
            return
    print("无效选择")


def run_backtest(choice):
    """运行选股回测"""
    mapping = {'5': 'momentum', '6': 'lowvol', '7': 'multi',
               '8': 'reversal', '9': 'oversold', '10': 'meanrevert', '11': 'value'}
    import backtest
    fn_name = f'run_{mapping.get(choice, "multi")}'
    getattr(backtest, fn_name)()


def run_timing(choice, code):
    """运行择时回测"""
    for num, mod_name, cls_name, *_ in TIMING_STRATS:
        if num == choice:
            mod = __import__(mod_name)
            cls = getattr(mod, cls_name)
            from common import run_backtest
            run_backtest(cls, code=code, start='20250501', end=None)
            return
    print("无效选择")


def run_sector(cmd, *args):
    """运行板块轮动"""
    import selector_sector as ss
    if cmd in ('etf', 'select'):
        ss.select_etf()
    elif cmd == 'history':
        period = args[0] if args else 'month'
        count = int(args[1]) if len(args) > 1 else 12
        ss.export_history(period=period, count=count)
    else:
        print("  sector etf              — ETF 动量轮动")
        print("  sector history [month|week|day] [期数] — 导出轮动走势 MD")


def run_pipeline():
    import pipeline
    pipeline.run_pipeline()


def run_sync():
    """同步所有数据到最新"""
    import time
    import pandas as pd
    from common import yesterday

    want_end = pd.Timestamp(yesterday()).date()
    cache_log = []

    # ─── A 股 ───
    print("\n▶ 同步 A 股缓存...")
    from selector_base import _supplement_cache, CACHE_FILE
    df = pd.read_pickle(CACHE_FILE)
    cached_end = df.index.get_level_values('date').max().date()
    if cached_end < want_end:
        _supplement_cache(df, cached_end, want_end)
        df = pd.read_pickle(CACHE_FILE)
        cache_log.append(f"A股: {df.index.get_level_values('date').max().date()} ({len(df)}行)")
    else:
        cache_log.append(f"A股: 已最新 ({cached_end})")

    # ─── ETF ───
    print("\n▶ 同步 ETF 缓存...")
    import akshare as ak
    from selector_sector import ETF_POOL
    etf_cache = 'etf_cache.pkl'
    if os.path.exists(etf_cache):
        df_etf = pd.read_pickle(etf_cache)
        cached_end_etf = df_etf.index.get_level_values('date').max().date()
    else:
        df_etf = pd.DataFrame()
        cached_end_etf = None

    all_new = []
    def _sina_sym(code):
        return f"sh{code}" if code.startswith(('5', '6', '9')) else f"sz{code}"

    for code, name in ETF_POOL:
        try:
            df = ak.fund_etf_hist_sina(symbol=_sina_sym(code))
            if df.empty:
                continue
            df['date'] = pd.to_datetime(df['date'])
            if cached_end_etf:
                df = df[df['date'] > pd.Timestamp(cached_end_etf)]
            if df.empty:
                continue
            df = df[df['date'] <= pd.Timestamp(want_end)]
            if df.empty:
                continue
            df['etf'] = code
            all_new.append(df[['date', 'etf', 'open', 'high', 'low', 'close', 'volume']])
        except Exception:
            pass
        time.sleep(0.25)

    if all_new:
        df_new = pd.concat(all_new).set_index(['date', 'etf']).sort_index()
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df_new[col] = df_new[col].astype(float)
        if not df_etf.empty:
            df_full = pd.concat([df_etf, df_new])
            df_full = df_full[~df_full.index.duplicated(keep='last')].sort_index()
        else:
            df_full = df_new
        pd.to_pickle(df_full, etf_cache)
        n_etf = df_full.index.get_level_values('etf').nunique()
        n_day = df_full.index.get_level_values('date').nunique()
        cache_log.append(f"ETF: {df_full.index.get_level_values('date').max().date()} ({n_etf}只×{n_day}天)")
    else:
        cache_log.append(f"ETF: 已最新 ({cached_end_etf})")

    # ─── 基本面数据（BVPS + 实时PB + ROE）───
    print("\n▶ 同步基本面数据...")
    FO_CACHE = '.fundamentals_cache.pkl'
    df_cache = pd.read_pickle(CACHE_FILE)
    all_stocks = df_cache.index.get_level_values('stock').unique().tolist()
    prices = df_cache['close'].unstack('stock')

    if os.path.exists(FO_CACHE):
        # 已有缓存，用最新价重算 PB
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
        cache_log.append(f"基本面: BVPS缓存+最新价→实时PB ({len(df_fund)}只, {latest_date})")
    else:
        # 首次：从 Sina stock_financial_abstract 构建
        print(f"  首次构建 BVPS+ROE 缓存, {len(all_stocks)} 只, 约需 30~60 分钟...")
        import akshare as ak
        import time as _time
        records = []
        for i, stock in enumerate(all_stocks):
            sym = stock.split('.')[0]
            try:
                df = ak.stock_financial_abstract(symbol=sym)
                cols = [c for c in df.columns if c.isdigit() and len(c) == 8]
                if not cols:
                    continue
                latest = cols[0]
                # BVPS
                bvps = df[df['指标'] == '每股净资产'][latest].values[0]
                bvps = float(bvps) if pd.notna(bvps) else None
                if not bvps or bvps <= 0:
                    continue
                # ROE = 净利润 / 净资产 (取最近完整年报或最新期)
                ni = df[df['指标'] == '净利润'][latest].values[0]
                na = df[df['指标'] == '股东权益合计(净资产)'][latest].values[0]
                roe = (float(ni) / float(na)) * 100 if pd.notna(ni) and pd.notna(na) and float(na) > 0 else None
                # 当前价
                cp = prices[stock].iloc[-1] if stock in prices.columns else None
                pb = cp / bvps if pd.notna(cp) and cp > 0 else None
                records.append({'stock': stock, 'bvps': bvps, 'pb': pb, 'roe': roe})
            except Exception:
                pass
            if (i+1) % 200 == 0:
                print(f"  进度: {i+1}/{len(all_stocks)} (成功{len(records)}只)")
            _time.sleep(0.12)

        df_fund = pd.DataFrame(records).set_index('stock')
        df_fund['fund_date'] = df_cache.index.get_level_values('date').max().strftime('%Y-%m-%d')
        pd.to_pickle(df_fund, FO_CACHE)
        print(f"  BVPS缓存完成: {len(df_fund)} 只")
        cache_log.append(f"基本面: Sina BVPS+ROE 缓存 ({len(df_fund)}只)")

    # ─── 股息率（AKShare stock_dividend_cninfo 按最近完整财年）
    print("\n▶ 同步股息率...")
    # 已有数据的 + 之前确认无分红的，都跳过
    tried_col = 'div_tried'
    if tried_col not in df_fund.columns:
        df_fund[tried_col] = False
    have_div = df_fund['div_yield'].notna() if 'div_yield' in df_fund.columns else pd.Series(False, index=df_fund.index)
    need_fetch = df_fund[~have_div & ~df_fund[tried_col]].index.tolist()
    if not need_fetch:
        n_have = have_div.sum()
        n_skip = df_fund[tried_col].sum()
        cache_log.append(f"股息率: {n_have}只有数据, {n_skip}只无分红(跳过)")
    else:
        print(f"  需要补充 {len(need_fetch)} 只...")
        import akshare as ak
        ok = 0
        for i, stock in enumerate(need_fetch):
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
                                    df_fund.loc[stock, 'div_yield'] = total_div / 10 / cp * 100
                                    ok += 1
                                    df_fund.loc[stock, tried_col] = True
            except Exception:
                pass
            df_fund.loc[stock, tried_col] = True  # 不管成功失败，标记已尝试
            if (i+1) % 200 == 0:
                print(f"  进度: {i+1}/{len(need_fetch)} (成功{ok}只)")
        pd.to_pickle(df_fund, FO_CACHE)
        n_have = df_fund['div_yield'].notna().sum()
        n_tried = df_fund[tried_col].sum()
        cache_log.append(f"股息率: AKShare → {n_have}只有数据, {n_tried}只已尝试")

    print("\n" + "=" * 50)
    for msg in cache_log:
        print(f"  ✅ {msg}")
    print("=" * 50)


def run_clean():
    """删除所有缓存数据"""
    import glob
    cache_files = (
        ['data_cache.pkl', 'etf_cache.pkl', '.fundamentals_cache.pkl'] +
        glob.glob('.index_cache_*.pkl')
    )
    removed = 0
    for f in cache_files:
        if os.path.exists(f):
            os.remove(f)
            removed += 1
            print(f"  🗑  {f}")
    if removed:
        print(f"\n  已删除 {removed} 个缓存文件，下次运行将重新构建")
    else:
        print("  无缓存文件")


# ─── 命令分发 ────────────────────────────────────────

def dispatch(args):
    """解析命令并执行"""
    if not args:
        return False

    cmd = args[0]

    if cmd == 'select' and len(args) >= 2:
        choice = args[1]
        # 收集额外参数，区分 index_code 和 mode
        extra = args[2:] if len(args) > 2 else []
        kwargs = {}
        rest = []
        for x in extra:
            if choice == '11' and x in ('pb_roe', 'pb_div'):
                kwargs['mode'] = x
            else:
                rest.append(x)
        index_code = rest[0] if rest else None
        run_select(choice, index_code, **kwargs)

    elif cmd == 'backtest' and len(args) >= 2:
        run_backtest(args[1])

    elif cmd == 'timing' and len(args) >= 2:
        choice = args[1]
        code = args[2] if len(args) > 2 else '000300.SH'
        run_timing(choice, code)

    elif cmd == 'sector':
        sub = args[1] if len(args) > 1 else 'etf'
        run_sector(sub, *args[2:])

    elif cmd == 'pipeline':
        run_pipeline()

    elif cmd == 'sync':
        run_sync()

    elif cmd == 'clean':
        run_clean()

    else:
        return False
    return True


# ─── 交互式菜单 ──────────────────────────────────────

def menu():
    while True:
        print("\n" + "=" * 50)
        print("  个股策略工具箱")
        print("=" * 50)
        print()
        print("  【数据管理】")
        print("    sync                   — 同步 A 股 + ETF 数据到最新")
        print("    clean                  — 删除所有缓存数据")
        print()
        print("  【Pipeline 全流程】①→②→③")
        print("    pipeline")
        print()
        print("  【① 板块轮动】")
        print("    sector etf              — ETF 动量排名 Top 5")
        print("    sector history           — 月度轮动走势表")
        print("    sector history week      — 周度轮动走势表")
        print("    sector history day       — 每日轮动走势表")
        print()
        print("  【② α选股】")
        for num, _, name, desc in SELECTORS:
            print(f"    select {num} {name:12s} — {desc}")
        print()
        print("  【选股范围 (Universe)】支持额外参数指定范围")
        print("    例: select 5 hs300     — 沪深300")
        print("    例: select 5 sw_bank   — 申万银行")
        print("    例: select 5 csi_finance — 中证金融")
        print("    例: select 5 cyb       — 创业板指")
        print("    例: select 5 zz2000    — 中证2000")
        print()
        print("  【③ 择时回测】")
        for num, _, _, name, desc, _ in TIMING_STRATS:
            print(f"    timing {num} {name:12s} — {desc}")
        print()
        print("  【选股回测】")
        for num, _, name, desc in SELECTORS:
            print(f"    backtest {num} {name:12s} — {desc}")
        print()
        print("  0. 退出")
        print("=" * 50)

        try:
            raw = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not raw or raw == '0':
            print("退出")
            break

        if not dispatch(raw.split()):
            print("无效命令，请输入 sync / clean / pipeline / select N / timing N code / sector / backtest N")


# ─── CLI 命令行模式 ────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        menu()
        return

    if not dispatch(sys.argv[1:]):
        menu()


if __name__ == '__main__':
    main()
