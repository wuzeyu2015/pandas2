"""
个股策略工具箱 — CLI 入口

用法:
    python run.py                        # 交互式菜单
    python run.py sync                   # 同步数据到最新
    python run.py clean                  # 删除所有缓存
    python run.py dump 600519            # 导出个股行情 (output/dump_600519.md)
    python run.py dump 512800            # 导出ETF行情
    python run.py select 5               # 动量选股 (全A, 默认10只)
    python run.py select 5 20            # 动量选股 (全A, 取20只)
    python run.py select 5 hs300         # 沪深300 动量选股
    python run.py select 5 zz500 20      # 中证500 动量选股 (取20只)
    python run.py select 11 pb_roe 5     # 价值选股 PB-ROE Top 5
    python run.py backtest 5             # 动量选股回测
    python run.py timing 1 600519        # 双均线择时
    python run.py sector etf             # ETF轮动
    python run.py sector history         # 板块历史
"""

import sys, os
from common import resolve_universe, yesterday


# ─── 策略配置 ──────────────────────────────────────────
SELECTORS = [
    ('5', 'factor.momentum', '动量选股', '选过去涨幅最高的 10 只'),
    ('6', 'factor.lowvol', '低波动选股', '选波动率最低的 10 只'),
    ('7', 'factor.multi', '多因子选股', '动量+低波动综合打分'),
    ('8', 'factor.reversal', '短期反转', '过去5日跌幅最大的10只'),
    ('9', 'factor.oversold', '超跌反弹', '乖离率+RSI+回撤 超卖标的'),
    ('10', 'factor.meanrevert', '均值回归', '布林带Z-score < -1.5'),
    ('11', 'factor.value', '价值选股', 'PB-ROE / 破净高股息'),
]

TIMING_STRATS = [
    ('1', 'strategy.ma_cross', 'MaCrossStrategy', '双均线交叉', '金叉买入/死叉卖出', {'fast': 10, 'slow': 30}),
    ('2', 'strategy.breakout', 'BreakoutStrategy', '通道突破', '突破N日高点买入/跌破低点卖出', {'period': 20, 'exit_period': 10}),
    ('3', 'strategy.macd_strategy', 'MacdStrategy', 'MACD 策略', 'MACD金叉/死叉', {'fast': 12, 'slow': 26, 'signal': 9}),
    ('4', 'strategy.bollinger', 'BollingerStrategy', '布林带', '下轨买入/上轨卖出', {'period': 20, 'devfactor': 2.0}),
]


# ─── 调度函数 ─────────────────────────────────────────

def run_select(choice, index_code=None, **kwargs):
    """运行选股"""
    idx = resolve_universe(index_code)
    import selector as sel
    sel.run(int(choice), index_code=idx, **kwargs)


def run_backtest(choice):
    """运行选股回测"""
    mapping = {'5': 'momentum', '6': 'lowvol', '7': 'multi',
               '8': 'reversal', '9': 'oversold', '10': 'meanrevert', '11': 'value'}
    import backtest
    fn_name = f'run_{mapping.get(choice, "multi")}'
    getattr(backtest, fn_name)()


def run_timing(choice, code):
    """运行择时回测"""
    import importlib
    for num, mod_name, cls_name, *_ in TIMING_STRATS:
        if num == choice:
            mod = importlib.import_module(mod_name)
            cls = getattr(mod, cls_name)
            from common import run_backtest
            run_backtest(cls, code=code, start='20250501', end=None)
            return
    print("无效选择")


def run_sector(cmd, *args):
    """运行板块轮动"""
    from sector import sector as ss
    if cmd in ('etf', 'select'):
        ss.select_etf()
    elif cmd == 'history':
        period = args[0] if args else 'month'
        count = int(args[1]) if len(args) > 1 else 12
        ss.export_history(period=period, count=count)
    else:
        print("  sector etf              — ETF 动量轮动")
        print("  sector history [month|week|day] [期数] — 导出轮动走势 MD")




def run_sync():
    """同步所有数据到最新"""
    import time
    import threading
    import pandas as pd
    from common import yesterday

    want_end = pd.Timestamp(yesterday()).date()
    cache_log = []

    # ─── A 股 ───
    print("\n▶ 同步 A 股缓存...")
    from selector_base import _supplement_cache, _build_cache, CACHE_FILE
    if not os.path.exists(CACHE_FILE):
        print("  缓存不存在，首次构建...")
        _build_cache('20250501', yesterday())
        df = pd.read_pickle(CACHE_FILE)
        cache_log.append(f"A股: 新建 ({df.index.get_level_values('date').nunique()}天, {df.index.get_level_values('stock').nunique()}只)")
    else:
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
    from sector.sector import ETF_POOL
    etf_cache = 'data/etf.pkl'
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
    FO_CACHE = 'data/fundamentals.pkl'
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
        cache_log.append(f"基本面: Sina BVPS+ROE 缓存 ({len(df_fund)}只)")

    # ─── 股息率（AKShare stock_dividend_cninfo 按最近完整财年）
    print("\n▶ 同步股息率...")
    # 全量拉取：之前有无分红的都重新查（股票可能新增分红）
    all_stocks = df_fund.index.tolist()
    print(f"  全量更新 {len(all_stocks)} 只, 启动 16 线程...")
    import akshare as ak
    import concurrent.futures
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
        futures = [executor.submit(_fetch_one, s) for s in all_stocks]
        for i, f in enumerate(concurrent.futures.as_completed(futures), 1):
            with lock:
                results.append(f.result())
            if i % 500 == 0:
                _ok = sum(1 for r in results if r['div_yield'] is not None)
                print(f"  进度: {i}/{len(all_stocks)} (成功{_ok}只, {time.time()-t0:.0f}s)")

    for r in results:
        if r['div_yield'] is not None:
            df_fund.loc[r['stock'], 'div_yield'] = r['div_yield']
        else:
            df_fund.loc[r['stock'], 'div_yield'] = None

    pd.to_pickle(df_fund, FO_CACHE)
    n_have = df_fund['div_yield'].notna().sum()
    cache_log.append(f"股息率: {n_have}只有数据, {time.time()-t0:.0f}s")

    print("\n" + "=" * 50)
    for msg in cache_log:
        print(f"  ✅ {msg}")
    print("=" * 50)


def run_dump(args):
    """导出指定标的行情数据为 markdown"""
    if not args:
        print("用法: dump <代码>")
        print("  例: dump 600519    # 贵州茅台 (A股+基本面)")
        print("  例: dump 512800    # 银行ETF")
        return

    code = args[0]
    import pandas as pd
    os.makedirs('output', exist_ok=True)

    # ── ETF ──
    path_etf = 'data/etf.pkl'
    if os.path.exists(path_etf):
        df = pd.read_pickle(path_etf)
        etf_codes = df.index.get_level_values('etf').unique()
        if code in etf_codes:
            from sector.sector import ETF_POOL
            etf_names = dict(ETF_POOL)
            name = etf_names.get(code, code)
            sub = df[df.index.get_level_values('etf') == code]
            out = f'output/dump_{code}.md'
            lines = [f"# {name} ({code}) 行情数据\n",
                     f"- 日期: {sub.index.get_level_values('date').min().date()} ~ {sub.index.get_level_values('date').max().date()}"
                     f" ({sub.index.get_level_values('date').nunique()}天)",
                     f"- 总行数: {len(sub)}\n",
                     f"| 日期 | 开盘 | 最高 | 最低 | 收盘 | 成交量 |",
                     f"|------|------|------|------|------|--------|"]
            for (dt, _), row in sub.iterrows():
                lines.append(f"| {dt.date()} | {row['open']:.4f} | {row['high']:.4f} | {row['low']:.4f} | {row['close']:.4f} | {row['volume']:.0f} |")
            with open(out, 'w') as f:
                f.write('\n'.join(lines))
            print(f"  ✅ {out} ({len(sub)}行)")
            return

    # ── A 股 ──
    path_data = 'data/stocks.pkl'
    if os.path.exists(path_data):
        df = pd.read_pickle(path_data)
        stocks = df.index.get_level_values('stock').unique()
        match = [s for s in stocks if s.startswith(code)]
        if not match:
            # 尝试不同后缀
            for s in stocks:
                sym = s.split('.')[0]
                if sym == code:
                    match = [s]
                    break
        if match:
            stock = match[0]
            from common import get_stock_name
            name = get_stock_name(stock) or stock.split('.')[0]
            sub = df[df.index.get_level_values('stock') == stock]
            out = f'output/dump_{code}.md'

            lines = [f"# {name} ({code}) 行情数据\n",
                     f"- 日期: {sub.index.get_level_values('date').min().date()} ~ {sub.index.get_level_values('date').max().date()}"
                     f" ({sub.index.get_level_values('date').nunique()}天)",
                     f"- 总行数: {len(sub)}\n",
                     f"| 日期 | 开盘 | 最高 | 最低 | 收盘 | 成交量 |",
                     f"|------|------|------|------|------|--------|"]
            for (dt, _), row in sub.iterrows():
                lines.append(f"| {dt.date()} | {row['open']:.2f} | {row['high']:.2f} | {row['low']:.2f} | {row['close']:.2f} | {row['volume']:.0f} |")

            # 基本面
            fo_path = 'data/fundamentals.pkl'
            if os.path.exists(fo_path):
                fo = pd.read_pickle(fo_path)
                if stock in fo.index:
                    r = fo.loc[stock]
                    lines.append(f"\n## 基本面数据\n")
                    lines.append(f"| 指标 | 值 |")
                    lines.append(f"|------|-----|")
                    if pd.notna(r.get('bvps', None)):
                        lines.append(f"| BVPS | {r['bvps']:.2f} |")
                    if pd.notna(r.get('pb', None)):
                        lines.append(f"| PB | {r['pb']:.2f} |")
                    if pd.notna(r.get('roe', None)):
                        lines.append(f"| ROE | {r['roe']:.1f}% |")
                    if pd.notna(r.get('div_yield', None)):
                        lines.append(f"| 股息率 | {r['div_yield']:.2f}% |")
                    if pd.notna(r.get('fund_date', None)):
                        lines.append(f"| 更新日期 | {r['fund_date']} |")

            with open(out, 'w') as f:
                f.write('\n'.join(lines))
            print(f"  ✅ {out} ({len(sub)}行)")
            return

    print(f"  ❌ 未找到 {code}，检查代码是否正确或缓存是否完善")


def run_clean():
    """删除所有缓存数据"""
    import glob
    cache_files = (
        ['data/stocks.pkl', 'data/etf.pkl', 'data/fundamentals.pkl'] +
        glob.glob('data/index_cache_*.pkl')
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

    # ── help ──
    if cmd == 'help':
        sub = args[1] if len(args) > 1 else None
        print_help(sub)
        return True

    # ── select ──
    if cmd == 'select':
        if len(args) < 2 or args[1] == 'help':
            print_help('select')
            return True
        choice = args[1]
        extra = args[2:] if len(args) > 2 else []
        kwargs = {}
        index_code = None
        for x in extra:
            if choice == '11' and x in ('pb_roe', 'pb_div'):
                kwargs['mode'] = x
            elif x.isdigit():
                kwargs['top_n'] = int(x)
            else:
                index_code = x
        run_select(choice, index_code, **kwargs)
        return True

    # ── backtest ──
    if cmd == 'backtest':
        if len(args) < 2 or args[1] == 'help':
            print_help('backtest')
            return True
        run_backtest(args[1])
        return True

    # ── timing ──
    if cmd == 'timing':
        if len(args) < 2 or args[1] == 'help':
            print_help('timing')
            return True
        choice = args[1]
        code = args[2] if len(args) > 2 else '000300.SH'
        run_timing(choice, code)
        return True

    # ── sector ──
    if cmd == 'sector':
        if len(args) < 2 or args[1] == 'help':
            print_help('sector')
            return True
        sub = args[1]
        run_sector(sub, *args[2:])
        return True

    # ── dump ──
    if cmd == 'dump':
        if len(args) < 2 or args[1] == 'help':
            print_help('dump')
            return True
        run_dump(args[1:])
        return True

    # ── sync / clean ──
    if cmd == 'sync':
        run_sync()
        return True
    if cmd == 'clean':
        run_clean()
        return True

    return False


# ─── 交互式菜单 ──────────────────────────────────────

def print_help(cmd=None):
    """分层帮助：cmd=None一级概览，cmd='select'等显示具体命令帮助"""
    if cmd == 'select':
        print("\n  select — α 选股策略")
        print("  =========================")
        print("  语法: select <策略> [板块] [只数]")
        print("  例:   select 9 csi_chip 10")
        print()
        for num, _, name, desc in SELECTORS:
            print(f"    {num}. {name:12s} — {desc}")
        print()
        print("  [板块] 支持: hs300 / zz500 / sw_bank / csi_chip 等")
        print("  不指定板块默认全A, 不指定只数默认10")
        return

    if cmd == 'sector':
        print("\n  sector — 板块轮动")
        print("  =========================")
        print("  sector etf              — ETF 动量排名 Top 5")
        print("  sector history [月|周|日] [期数] — 轮动走势表")
        return

    if cmd == 'timing':
        print("\n  timing — 择时回测")
        print("  =========================")
        print("  timing <编号> <股票代码>")
        print("  例: timing 1 600519.XSHG")
        print()
        for num, _, _, name, desc, _ in TIMING_STRATS:
            print(f"    {num}. {name:12s} — {desc}")
        return

    if cmd == 'backtest':
        print("\n  backtest — 选股回测")
        print("  =========================")
        print("  backtest <编号>")
        print()
        for num, _, name, desc in SELECTORS:
            print(f"    {num}. {name:12s} — {desc}")
        return

    if cmd == 'dump':
        print("\n  dump — 导出行情数据")
        print("  =========================")
        print("  dump <股票/ETF代码>")
        print("  例: dump 600519        # 贵州茅台 (含基本面)")
        print("  例: dump 512800        # 银行ETF")
        print("  输出到 output/dump_<代码>.md")
        return

    if cmd in ('sync', 'clean'):
        print(f"\n  {cmd} — 数据管理")
        print("  =========================")
        print(f"  {cmd}")
        return

    # ── 一级命令概览 ──
    print()
    print("  sync       同步数据到最新")
    print("  clean      删除所有缓存")
    print("  dump       导出个股/ETF行情")
    print("  sector     板块轮动")
    print("  select     α 选股")
    print("  timing     择时回测")
    print("  backtest   选股回测")
    print()
    print("  输入 help <命令> 查看详情")


# ─── CLI 命令行模式 ────────────────────────────────────

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print_help()
        return

    if not dispatch(sys.argv[1:]):
        print_help()


if __name__ == '__main__':
    main()
