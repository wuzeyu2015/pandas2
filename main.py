"""个股策略工具箱 — CLI 入口

用法:
    python main.py                        # 交互式菜单
    python main.py sync                   # 同步数据到最新
    python main.py clean                  # 删除所有缓存
    python main.py dump 600519            # 导出个股行情+因子+基本面 (output/dump_600519.md)
    python main.py dump 600519 --days 60  # 最近60天 (支持 --start/--end 日期窗口)
    python main.py dump 600519 --output f.csv   # 因子数据导出为 CSV
    python main.py dump 600519 --factor   # 终端打印因子表
    python main.py dump 512800            # 导出ETF行情
    python main.py dump all               # 导出全量 pkl 概览
    python main.py select 5               # 动量选股 (默认全A, 10只)
    python main.py select 5 20            # 动量选股 (全A, 取20只)
    python main.py select 5 hs300         # 沪深300 动量选股
    python main.py select 5 cyb           # 创业板指 动量选股
    python main.py select 5 zz500 20      # 中证500 动量选股 (取20只)
    python main.py select 11 pb_roe 5     # 价值选股 PB-ROE Top 5
    python main.py backtest 5             # 动量选股回测 (默认全A)
    python main.py backtest 5 hs300       # 沪深300 动量选股回测
    python main.py backtest 5 cyb         # 创业板指 动量选股回测
    python main.py sector etf             # ETF轮动
    python main.py sector history         # 板块历史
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


# ─── 命令注册表 ────────────────────────────────────────
# name → {'fn': handler(args)->bool, 'usage': str, 'description': str}
COMMANDS = {}


def register(name: str, usage: str, description: str):
    """命令注册装饰器"""
    def decorator(fn):
        COMMANDS[name] = {'fn': fn, 'usage': usage, 'description': description}
        return fn
    return decorator


def get_command(name: str):
    """按命令名取注册项"""
    return COMMANDS.get(name)


# ─── 命令实现 ──────────────────────────────────────────

@register('sync', 'sync [factors]', '同步数据到最新')
def _cmd_sync(args):
    if args and args[0] == 'factors':
        _run_sync_factors()
    else:
        _run_sync()
    return True


@register('clean', 'clean', '删除所有缓存')
def _cmd_clean(args):
    _run_clean()
    return True


@register('select', 'select <策略> [板块] [只数]', 'α 选股 (默认全A)')
def _cmd_select(args):
    if not args:
        _help_select()
        return True
    choice = args[0]
    extra = args[1:]
    kwargs = {}
    index_code = None   # 默认全A (zscore 横截面=该股票池)
    for x in extra:
        if choice == '11' and x in ('pb_roe', 'pb_div'):
            kwargs['mode'] = x
        elif x.isdigit():
            kwargs['top_n'] = int(x)
        else:
            index_code = x   # hs300/cyb/all → resolve_universe 统一解析
    _run_select(choice, index_code, **kwargs)
    return True


@register('backtest', 'backtest <编号> [板块]', '选股回测 (默认全A)')
def _cmd_backtest(args):
    if not args:
        _help_backtest()
        return True
    num = args[0]
    index_code = args[1] if len(args) > 1 else None   # 默认全A
    import backtest
    backtest.run(num, index_code)
    return True


@register('sector', 'sector <etf|history> [参数]', '板块轮动')
def _cmd_sector(args):
    if not args:
        _help_sector()
        return True
    sub = args[0]
    _run_sector(sub, *args[1:])
    return True


@register('dump',
          'dump <代码|all> [--days N] [--start D] [--end D] [--output f.csv] [--factor]',
          '导出行情/因子/基本面数据')
def _cmd_dump(args):
    if not args:
        _help_dump()
        return True
    _run_dump(args)
    return True


# ─── 业务逻辑 ──────────────────────────────────────────

def _run_select(choice, index_code=None, **kwargs):
    """运行选股"""
    idx = resolve_universe(index_code)
    import selector as sel
    sel.run(int(choice), index_code=idx, **kwargs)


def _run_sector(cmd, *args):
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


def _run_sync():
    """同步所有数据到最新"""
    cache_log = []

    print("\n▶ 同步 A 股缓存...")
    from data.sync_stocks import sync_a_shares
    cache_log.extend(sync_a_shares())

    print("\n▶ 同步 ETF 缓存...")
    from data.sync_stocks import sync_etf
    cache_log.extend(sync_etf())

    print("\n▶ 同步基本面数据...")
    from data.sync_fundamentals import sync_fundamentals, sync_dividend
    log_fund, df_fund = sync_fundamentals()
    cache_log.extend(log_fund)

    print("\n▶ 同步股息率...")
    cache_log.append(sync_dividend(df_fund))

    print("\n" + "=" * 50)
    for msg in cache_log:
        print(f"  ✅ {msg}")
    print("=" * 50)


def _run_sync_factors():
    """二次处理: 预计算因子 → stocks_with_factors.pkl"""
    from data.process import sync_factors
    sync_factors()


def _dump_all_pkl():
    """导出所有 pkl 数据为 markdown（按股票分组，流式写入）"""
    import pandas as pd

    path_f = 'data/stocks_with_factors.pkl'
    if not os.path.exists(path_f):
        return
    df = pd.read_pickle(path_f)
    stocks = df.index.get_level_values('stock').unique()
    all_cols = list(df.columns)
    raw = ['open', 'high', 'low', 'close', 'volume']
    factor_cols = [c for c in all_cols if c not in raw]

    out = 'output/dump_all.md'
    from common import get_stock_name

    with open(out, 'w') as f:
        f.write(f"# A股因子数据全量导出\n\n")
        f.write(f"- 股票数: {len(stocks)}\n")
        f.write(f"- 交易日: {df.index.get_level_values('date').nunique()}\n")
        f.write(f"- 列: {len(all_cols)} 个 (含 {len(factor_cols)} 个因子列)\n\n")
        header = "| 日期 | " + " | ".join(all_cols) + " |\n"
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
                print(f"  进度: {i+1}/{len(stocks)} 只股票")

    size_mb = os.path.getsize(out) / 1024 / 1024
    print(f"  ✅ {out} ({size_mb:.0f} MB, {len(stocks)} 只股票)")

    # ── 基本面 ──
    path_fo = 'data/fundamentals.pkl'
    if os.path.exists(path_fo):
        df_fo = pd.read_pickle(path_fo)
        out_fo = 'output/dump_fundamentals.md'
        with open(out_fo, 'w') as f:
            f.write("# A股基本面数据全量导出\n\n")
            f.write(f"| 股票代码 | " + " | ".join(df_fo.columns) + " |\n")
            f.write(f"|------|" + "|".join(["------"] * len(df_fo.columns)) + "|\n")
            for stock, row in df_fo.iterrows():
                vals = [f" {stock}"]
                for c in df_fo.columns:
                    v = row[c]
                    vals.append(f" {v:.4f}" if isinstance(v, float) and pd.notna(v)
                                else f" {v}" if pd.notna(v) else " -")
                f.write("| " + " | ".join(vals) + " |\n")
        print(f"  ✅ {out_fo}")


def _parse_dump_args(args):
    """拆分 dump 参数: 位置参数 + --flag [值]"""
    pos, flags = [], {}
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith('--'):
            key = a[2:]
            if i + 1 < len(args) and not args[i + 1].startswith('--'):
                flags[key] = args[i + 1]
                i += 2
            else:
                flags[key] = True
                i += 1
        else:
            pos.append(a)
            i += 1
    return (pos[0] if pos else None), flags


def _to_int(v):
    """转 int, 非法返回 None"""
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _filter_window(df, start=None, end=None, days=None):
    """按 --start/--end/--days 过滤日期窗口 (兼容单级/多级索引)"""
    import pandas as pd

    def dates(d):
        return d.index if d.index.nlevels == 1 else d.index.get_level_values('date')

    if start:
        df = df[dates(df) >= pd.Timestamp(start)]
    if end:
        df = df[dates(df) <= pd.Timestamp(end)]
    if days:
        df = df[dates(df) >= dates(df).max() - pd.Timedelta(days=days)]
    return df


def _load_factor_table(stock, start=None, end=None, days=None):
    """读 stocks_with_factors.pkl 中单只股票因子表 (按窗口过滤)"""
    import pandas as pd
    path_factor = 'data/stocks_with_factors.pkl'
    if not os.path.exists(path_factor):
        return None
    df_fac = pd.read_pickle(path_factor)
    if stock not in df_fac.index.get_level_values('stock').unique():
        return None
    sub = df_fac[df_fac.index.get_level_values('stock') == stock].droplevel('stock')
    sub.index.name = 'date'
    return _filter_window(sub, start, end, days)


def _print_factor_table(name, stock, sub_fac):
    """终端打印因子表 (原 export 命令的控制台能力)"""
    import pandas as pd
    cols = sub_fac.columns.tolist()
    print(f"\n{'=' * 70}")
    print(f"{name} ({stock})  因子数据")
    print(f"{'=' * 70}")
    print(f"交易日: {sub_fac.index.min().date()} ~ {sub_fac.index.max().date()}  ({len(sub_fac)} 天)")
    print(f"因子列: {len(cols)} 个")
    print()

    header = f"{'日期':>12}"
    for c in cols:
        header += f" {c:>12}"
    print(header)
    print("-" * len(header))

    max_rows = 100
    for i, (dt, row) in enumerate(sub_fac.iterrows()):
        if i >= max_rows:
            print(f"  ... 还有 {len(sub_fac) - max_rows} 行,用 --output 导出完整数据")
            break
        line = f"{dt.strftime('%Y-%m-%d'):>12}"
        for c in cols:
            v = row[c]
            if pd.isna(v):
                line += f" {'NaN':>12}"
            else:
                line += f" {v:>12.4f}"
        print(line)

    print(f"\n全部 {len(cols)} 个因子列:")
    for i in range(0, len(cols), 6):
        print("  " + "  ".join(f"{c:>16}" for c in cols[i:i + 6]))


def _export_factors(name, stock, sub_fac, show_factor=False, output=None):
    """导出因子数据: 控制台打印 + 可选 CSV 保存"""
    if sub_fac is None or sub_fac.empty:
        print(f"  ❌ {name} ({stock}) 无因子数据 (data/stocks_with_factors.pkl)")
        return
    if show_factor:
        _print_factor_table(name, stock, sub_fac)
    if output:
        if not output.endswith('.csv'):
            output += '.csv'
        sub_fac.to_csv(output)
        print(f"  ✅ 已保存 {output}")


def _run_dump(args):
    """导出指定标的行情/因子/基本面数据 (markdown / 控制台 / CSV)"""
    if not args:
        _help_dump()
        return

    code, flags = _parse_dump_args(args)
    if code is None:
        _help_dump()
        return

    start, end, days = flags.get('start'), flags.get('end'), _to_int(flags.get('days'))
    output = flags.get('output')
    show_factor = flags.get('factor') is not None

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
            sub = _filter_window(sub, start, end, days)
            out = output or f'output/dump_{code}.md'
            lines = [f"# {name} ({code}) 行情数据\n",
                     f"- 日期: {sub.index.get_level_values('date').min().date()} ~ "
                     f"{sub.index.get_level_values('date').max().date()}"
                     f" ({sub.index.get_level_values('date').nunique()}天)",
                     f"- 总行数: {len(sub)}\n",
                     f"| 日期 | 开盘 | 最高 | 最低 | 收盘 | 成交量 |",
                     f"|------|------|------|------|------|--------|"]
            for (dt, _), row in sub.iterrows():
                lines.append(f"| {dt.date()} | {row['open']:.4f} | {row['high']:.4f} | "
                             f"{row['low']:.4f} | {row['close']:.4f} | {row['volume']:.0f} |")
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
            for s in stocks:
                sym = s.split('.')[0]
                if sym == code:
                    match = [s]
                    break
        if match:
            stock = match[0]
            from common import get_stock_name
            name = get_stock_name(stock) or stock.split('.')[0]

            # 因子表 (原 export 能力: 控制台 / CSV / 日期过滤)
            sub_fac = _load_factor_table(stock, start, end, days)
            if show_factor or (output and output.endswith('.csv')):
                _export_factors(name, stock, sub_fac, show_factor=show_factor, output=output)
                return

            # ── markdown 报告 (行情 + 因子合并一张表, 因子紧跟成交量)──
            sub = df[df.index.get_level_values('stock') == stock]
            sub = _filter_window(sub, start, end, days)
            out = output or f'output/dump_{code}.md'

            # 因子列 (已按窗口过滤)
            factor_cols = []
            if sub_fac is not None and not sub_fac.empty:
                factor_cols = [c for c in sub_fac.columns
                               if c not in ('open', 'high', 'low', 'close', 'volume')]

            # 合并行情+因子: 以行情交易日为准, 因子缺失留空
            merged = sub.droplevel('stock')
            if factor_cols:
                merged = merged.join(sub_fac[factor_cols], how='left')

            raw = ['open', 'high', 'low', 'close', 'volume']
            all_cols = raw + factor_cols
            label = {'open': '开盘', 'high': '最高', 'low': '最低',
                     'close': '收盘', 'volume': '成交量'}

            lines = [f"# {name} ({code}) 行情数据\n",
                     f"- 日期: {sub.index.get_level_values('date').min().date()} ~ "
                     f"{sub.index.get_level_values('date').max().date()}"
                     f" ({sub.index.get_level_values('date').nunique()}天)",
                     f"- 总行数: {len(sub)}\n",
                     f"- 列: {len(all_cols) + 1} 个 (含 {len(factor_cols)} 个因子列)\n"]

            # 表头: 行情列中文名 + 因子列原名
            header = "| 日期 |"
            sep = "|------|"
            for c in all_cols:
                header += f" {label.get(c, c)} |"
                sep += f"------|"
            lines.append(header)
            lines.append(sep)

            # 数据行: 因子 4 位小数, 行情价 2 位, 成交量整数
            for dt, row in merged.iterrows():
                vals = [f" {dt.date() if hasattr(dt, 'date') else dt}"]
                for c in all_cols:
                    v = row[c]
                    if pd.isna(v):
                        vals.append(" NaN")
                    elif c == 'volume':
                        vals.append(f" {v:.0f}")
                    elif c in factor_cols:
                        vals.append(f" {v:.4f}" if isinstance(v, float) else f" {v}")
                    else:
                        vals.append(f" {v:.2f}")
                lines.append("| " + " | ".join(vals) + " |")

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


def _run_clean():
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
            print(f"  \U0001f5d1  {f}")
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

    # help 特殊处理
    if cmd == 'help':
        sub = args[1] if len(args) > 1 else None
        print_help(sub)
        return True

    entry = get_command(cmd)
    if entry:
        return entry['fn'](args[1:])
    return False


# ─── 帮助系统 ────────────────────────────────────────

def print_help(cmd=None):
    """分层帮助：cmd=None一级概览，cmd='select'等显示具体命令帮助"""
    if cmd == 'select':
        _help_select()
        return
    if cmd == 'sector':
        _help_sector()
        return
    if cmd == 'backtest':
        _help_backtest()
        return
    if cmd == 'dump':
        _help_dump()
        return
    if cmd in ('sync', 'clean'):
        _help_sync_clean(cmd)
        return

    # ── 一级命令概览（由注册表自动生成）──
    print()
    for name, entry in COMMANDS.items():
        print(f"\n  {entry['usage']:<30s} {entry['description']}")
    print()
    print("\n  输入 help <命令> 查看详情")


def _help_select():
    print("\n\n  select — α 选股策略")
    print("\n  =========================")
    print("\n  语法: select <策略> [板块] [只数]")
    print("\n  例:   select 9 csi_chip 10")
    print()
    for num, name, desc in SELECTORS:
        print(f"    {num}. {name:12s} — {desc}")
    print("\n  [板块] 支持: all(默认) / hs300 / cyb / zz500 / sz50 / sw_bank / csi_chip 等")
    print("\n  不指定板块默认全A (zscore 在全市场内打分), 不指定只数默认10")


def _help_sector():
    print("\n\n  sector — 板块轮动")
    print("\n  =========================")
    print("\n  sector etf              — ETF 动量排名 Top 5")
    print("\n  sector history [月|周|日] [期数] — 轮动走势表")


def _help_backtest():
    print("\n\n  backtest — 选股回测")
    print("\n  =========================")
    print("\n  backtest <编号> [板块]")
    print()
    for num, name, desc in SELECTORS:
        print(f"    {num}. {name:12s} — {desc}")
    print("\n  [板块] 支持: all(默认) / hs300 / cyb / zz500 / sz50 等")
    print("\n  不指定板块默认全A, 回测在指定股票池内打分")


def _help_dump():
    print("\n\n  dump — 导出行情/因子/基本面数据")
    print("\n  =========================")
    print("\n  dump <股票/ETF代码> [选项]")
    print("\n  例: dump 600519            # 茅台行情+因子+基本面 → output/dump_600519.md")
    print("\n  例: dump 512800            # 银行ETF行情")
    print("\n  例: dump 600519 --days 60  # 最近60天 (可用 --start 20250101 --end 20250701)")
    print("\n  例: dump 600519 --factor   # 终端打印因子表")
    print("\n  例: dump 600519 --output f.csv  # 因子数据导出为 CSV")
    print("\n  dump all                  # 导出全量 pkl 概览")
    print("\n  默认输出到 output/dump_<代码>.md; --output 可改路径/存CSV")


def _help_sync_clean(cmd):
    print(f"\n  {cmd} — 数据管理")
    print("\n  =========================")
    if cmd == 'sync':
        print(f"  sync             同步A股/ETF/基本面数据")
        print(f"  sync factors     预计算因子列 (stocks_with_factors.pkl)")
    else:
        print(f"  {cmd}")


# ─── CLI 命令行模式 ────────────────────────────────────

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print_help()
        return

    if not dispatch(sys.argv[1:]):
        print_help()


if __name__ == '__main__':
    main()
