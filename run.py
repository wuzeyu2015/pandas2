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
    ('5', '动量选股', '过去涨幅最高的 10 只'),
    ('6', '低波动选股', '波动率最低的 10 只'),
    ('7', '多因子选股', '动量+低波动综合打分'),
    ('8', '短期反转', '过去5日跌幅最大的10只'),
    ('9', '超跌反弹', '乖离率+RSI+回撤 超卖标的'),
    ('10', '均值回归', '布林带Z-score < -1.5'),
    ('11', '价值选股', 'PB-ROE / 破净高股息'),
    ('12', '趋势回调', '趋势向上+短期回调'),
]

TIMING_STRATS = [
    ('1', 'timing.ma_cross', 'MaCrossStrategy', '双均线交叉', '金叉买入/死叉卖出', {'fast': 10, 'slow': 30}),
    ('2', 'timing.breakout', 'BreakoutStrategy', '通道突破', '突破N日高点买入/跌破低点卖出', {'period': 20, 'exit_period': 10}),
    ('3', 'timing.macd_strategy', 'MacdStrategy', 'MACD 策略', 'MACD金叉/死叉', {'fast': 12, 'slow': 26, 'signal': 9}),
    ('4', 'timing.bollinger', 'BollingerStrategy', '布林带', '下轨买入/上轨卖出', {'period': 20, 'devfactor': 2.0}),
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
               '8': 'reversal', '9': 'oversold', '10': 'meanrevert',
               '11': 'value', '12': 'trend_pullback'}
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
    print("\n无效选择")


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
        print("\n  sector etf              — ETF 动量轮动")
        print("\n  sector history [month|week|day] [期数] — 导出轮动走势 MD")




def run_sync():
    """同步所有数据到最新"""
    cache_log = []

    print("\n\u25b6 同步 A 股缓存...")
    from data.sync_stocks import sync_a_shares
    cache_log.extend(sync_a_shares())

    print("\n\u25b6 同步 ETF 缓存...")
    from data.sync_stocks import sync_etf
    cache_log.extend(sync_etf())

    print("\n\u25b6 同步基本面数据...")
    from data.sync_fundamentals import sync_fundamentals, sync_dividend
    log_fund, df_fund = sync_fundamentals()
    cache_log.extend(log_fund)

    print("\n\u25b6 同步股息率...")
    cache_log.append(sync_dividend(df_fund))

    print("\n" + "=" * 50)
    for msg in cache_log:
        print(f"  \u2705 {msg}")
    print("=" * 50)


def run_sync_factors():
    """\u4e8c\u6b21\u5904\u7406: \u9884\u8ba1\u7b97\u56e0\u5b50 \u2192 stocks_with_factors.pkl"""
    from data.process import sync_factors
    sync_factors()


def _dump_all_pkl():
    """\u5bfc\u51fa\u6240\u6709 pkl \u6570\u636e\u4e3a markdown\uff08\u6309\u80a1\u7968\u5206\u7ec4\uff0c\u6d41\u5f0f\u5199\u5165\uff09"""
    import pandas as pd

    path_f = 'data/stocks_with_factors.pkl'
    if not os.path.exists(path_f):
        return
    df = pd.read_pickle(path_f)
    stocks = df.index.get_level_values('stock').unique()
    all_cols = list(df.columns)
    raw = ['open','high','low','close','volume']
    factor_cols = [c for c in all_cols if c not in raw]

    out = 'output/dump_all.md'
    from common import get_stock_name

    with open(out, 'w') as f:
        f.write(f"# A\u80a1\u56e0\u5b50\u6570\u636e\u5168\u91cf\u5bfc\u51fa\n\n")
        f.write(f"- \u80a1\u7968\u6570: {len(stocks)}\n")
        f.write(f"- \u4ea4\u6613\u65e5: {df.index.get_level_values('date').nunique()}\n")
        f.write(f"- \u5217: {len(all_cols)} \u4e2a (\u542b {len(factor_cols)} \u4e2a\u56e0\u5b50\u5217)\n\n")
        header = "| \u65e5\u671f | " + " | ".join(all_cols) + " |\n"
        sep = "|------|" + "|".join(["------"] * len(all_cols)) + "|\n"

        for i, stock in enumerate(stocks):
            name = get_stock_name(stock)
            sub = df[df.index.get_level_values('stock') == stock].droplevel('stock')
            f.write(f"\n### {stock} ({name})\n")
            f.write(header)
            f.write(sep)
            for dt, row in sub.iterrows():
                vals = [f" {dt.strftime('%Y-%m-%d')}"]
                for c in all_cols:
                    v = row[c]
                    if pd.isna(v):
                        vals.append(" NaN")
                    elif isinstance(v, float):
                        vals.append(f" {v:.4f}")
                    else:
                        vals.append(f" {v}")
                f.write("| " + " | ".join(vals) + " |\n")
            if (i + 1) % 1000 == 0:
                print(f"  \u8fdb\u5ea6: {i+1}/{len(stocks)} \u53ea\u80a1\u7968")

    size_mb = os.path.getsize(out) / 1024 / 1024
    print(f"  \u2705 {out} ({size_mb:.0f} MB, {len(stocks)} \u53ea\u80a1\u7968)")

    # \u2500\u2500 \u57fa\u672c\u9762 \u2500\u2500
    path_fo = 'data/fundamentals.pkl'
    if os.path.exists(path_fo):
        df_fo = pd.read_pickle(path_fo)
        out_fo = 'output/dump_fundamentals.md'
        with open(out_fo, 'w') as f:
            f.write("# A\u80a1\u57fa\u672c\u9762\u6570\u636e\u5168\u91cf\u5bfc\u51fa\n\n")
            f.write(f"| \u80a1\u7968\u4ee3\u7801 | " + " | ".join(df_fo.columns) + " |\n")
            f.write(f"|------|" + "|".join(["------"] * len(df_fo.columns)) + "|\n")
            for stock, row in df_fo.iterrows():
                vals = [f" {stock}"]
                for c in df_fo.columns:
                    v = row[c]
                    vals.append(f" {v:.4f}" if isinstance(v, float) and pd.notna(v) else f" {v}" if pd.notna(v) else " -")
                f.write("| " + " | ".join(vals) + " |\n")
        print(f"  \u2705 {out_fo}")


def run_dump(args):
    """导出指定标的行情数据为 markdown"""
    if not args:
        print("\n用法: dump <代码>")
        print("\n  例: dump 600519    # 贵州茅台 (A股+基本面)")
        print("\n  例: dump 512800    # 银行ETF")
        return

    code = args[0]
    import pandas as pd
    os.makedirs('output', exist_ok=True)

    # ── 全量导出 ──
    if code == 'all':
        _dump_all_pkl()
        return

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
    path_factor = 'data/stocks_with_factors.pkl'
    if os.path.exists(path_data):
        df = pd.read_pickle(path_data)
        stocks = df.index.get_level_values('stock').unique()
        match = [s for s in stocks if s.startswith(code)]
        if not match:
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

            # ── 因子数据（从 stocks_with_factors.pkl）──
            if os.path.exists(path_factor):
                df_fac = pd.read_pickle(path_factor)
                if stock in df_fac.index.get_level_values('stock').unique():
                    sub_fac = df_fac[df_fac.index.get_level_values('stock') == stock].droplevel('stock')
                    factor_cols = [c for c in sub_fac.columns if c not in ('open','high','low','close','volume')]
                    if factor_cols:
                        lines.append(f"\n## 因子数据 ({len(factor_cols)} 个)\n")
                        header = "| 日期 |"
                        sep = "|------|"
                        for c in factor_cols:
                            header += f" {c} |"
                            sep += f"------|"
                        lines.append(header)
                        lines.append(sep)
                        for dt, row in sub_fac.iterrows():
                            vals = [f" {dt.date() if hasattr(dt, 'date') else dt} |"]
                            for c in factor_cols:
                                v = row[c]
                                if pd.isna(v):
                                    vals.append(" NaN |")
                                elif isinstance(v, float):
                                    vals.append(f" {v:.4f} |")
                                else:
                                    vals.append(f" {v} |")
                            lines.append("| " + "".join(vals))
                        lines.append(f"\n*因子列: {', '.join(factor_cols)}*")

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
            print(f"  ✅ {out} ({len(sub)}行, {len(lines)}行)")
            return

    print(f"  ❌ 未找到 {code}，检查代码是否正确或缓存是否完善")


def run_clean():
    """删除所有缓存数据"""
    import glob
    cache_files = (
        ['data/stocks.pkl', 'data/stocks_with_factors.pkl', 'data/etf.pkl', 'data/fundamentals.pkl'] +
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
        print("\n  无缓存文件")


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

    # ── export ──
    if cmd == 'export':
        if len(args) < 2 or args[1] == 'help':
            print_help('export')
            return True
        from factor.export import export
        export(args[1])
        return True

    # ── sync / clean ──
    if cmd == 'sync':
        if len(args) > 1 and args[1] == 'factors':
            run_sync_factors()
        else:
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
        print("\n\n  select — α 选股策略")
        print("\n  =========================")
        print("\n  语法: select <策略> [板块] [只数]")
        print("\n  例:   select 9 csi_chip 10")
        print()
        for num, name, desc in SELECTORS:
            print(f"    {num}. {name:12s} — {desc}")
        print("\n  [板块] 支持: hs300 / zz500 / sw_bank / csi_chip 等")
        print("\n  不指定板块默认全A, 不指定只数默认10")
        return

    if cmd == 'sector':
        print("\n\n  sector — 板块轮动")
        print("\n  =========================")
        print("\n  sector etf              — ETF 动量排名 Top 5")
        print("\n  sector history [月|周|日] [期数] — 轮动走势表")
        return

    if cmd == 'timing':
        print("\n\n  timing — 择时回测")
        print("\n  =========================")
        print("\n  timing <编号> <股票代码>")
        print("\n  例: timing 1 600519.XSHG")
        print()
        for num, _, _, name, desc, _ in TIMING_STRATS:
            print(f"    {num}. {name:12s} — {desc}")
        return

    if cmd == 'backtest':
        print("\n\n  backtest — 选股回测")
        print("\n  =========================")
        print("\n  backtest <编号>")
        print()
        for num, name, desc in SELECTORS:
            print(f"    {num}. {name:12s} — {desc}")
        return

    if cmd == 'dump':
        print("\n\n  dump — 导出行情数据")
        print("\n  =========================")
        print("\n  dump <股票/ETF代码>")
        print("\n  例: dump 600519        # 贵州茅台 (含因子+基本面)")
        print("\n  例: dump 512800        # 银行ETF")
        print("\n  dump all              # 导出全量 pkl 概览")
        print("\n  输出到 output/dump_<代码>.md")
        return

    if cmd == 'export':
        print("\n\n  export — 导出因子数据")
        print("\n  =========================")
        print("\n  export <股票代码>")
        print("\n  例: export 600519      # 导出茅台因子数据")
        return

    if cmd in ('sync', 'clean'):
        print(f"\n  {cmd} — 数据管理")
        print("\n  =========================")
        if cmd == 'sync':
            print(f"  sync             同步A股/ETF/基本面数据")
            print(f"  sync factors     预计算因子列 (stocks_with_factors.pkl)")
        else:
            print(f"  {cmd}")
        return

    # ── 一级命令概览 ──
    print()
    print("\n  sync        同步数据到最新")
    print("\n  sync factors 预计算因子列")
    print("\n  clean       删除所有缓存")
    print("\n  export      导出个股因子数据")
    print("\n  dump        导出个股/ETF行情")
    print("\n  sector      板块轮动")
    print("\n  select      α 选股")
    print("\n  timing      择时回测")
    print("\n  backtest    选股回测")
    print()
    print("\n  输入 help <命令> 查看详情")


# ─── CLI 命令行模式 ────────────────────────────────────

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print_help()
        return

    if not dispatch(sys.argv[1:]):
        print_help()


if __name__ == '__main__':
    main()
