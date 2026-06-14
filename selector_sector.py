"""
板块轮动策略

功能:
  1. ETF 轮动选股 — 从 ETF 池按动量选 Top 5
  2. 板块轮动历史 — 输出带颜色标记的 MD 文件
"""

import os
import time
import numpy as np
import pandas as pd
from common import *
from common import yesterday

# ─── ETF 池 ──────────────────────────────────────────

ETF_POOL = [
    # 金融
    ('512800', '银行ETF'), ('512880', '证券ETF'), ('512070', '保险ETF'), ('512200', '地产ETF'),
    # 科技
    ('159995', '芯片ETF'), ('515000', '科技ETF'), ('515230', '软件ETF'), ('515880', '通信ETF'),
    # 消费
    ('159928', '消费ETF'), ('512010', '医药ETF'), ('515170', '食品饮料'), ('516110', '汽车ETF'),
    # 周期
    ('512400', '有色ETF'), ('515220', '煤炭ETF'), ('516020', '化工ETF'), ('515210', '钢铁ETF'),
    # 制造
    ('516160', '新能源ETF'), ('512660', '军工ETF'), ('159611', '电力ETF'), ('515790', '光伏ETF'),
    # 防御
    ('510880', '红利ETF'), ('561580', '央企红利'), ('515450', '红利50'),
]

ETF_CACHE = 'etf_cache.pkl'


# ─── 数据获取 ───────────────────────────────────────

def _sina_sym(code):
    return f"sh{code}" if code.startswith(('5', '6', '9')) else f"sz{code}"


def fetch_etf_data(start='20250501', end=None):
    """获取 ETF 日线数据（带缓存）"""
    if end is None:
        end = yesterday()

    want_end = pd.Timestamp(end).date()

    if os.path.exists(ETF_CACHE):
        df_cache = pd.read_pickle(ETF_CACHE)
        cached_end = df_cache.index.get_level_values('date').max().date()
        if cached_end >= want_end:
            return df_cache
        return _supplement_etf(df_cache, cached_end, want_end)

    return _build_etf_cache(start, end)


def _build_etf_cache(start, end):
    """全量构建 ETF 缓存"""
    print(f"  获取 {len(ETF_POOL)} 只 ETF 数据...")
    import akshare as ak
    all_dfs = []
    for code, name in ETF_POOL:
        try:
            df = ak.fund_etf_hist_sina(symbol=_sina_sym(code))
            if df.empty:
                continue
            df['date'] = pd.to_datetime(df['date'])
            df = df[(df['date'] >= pd.Timestamp(start)) & (df['date'] <= pd.Timestamp(end))]
            if df.empty:
                continue
            df['etf'] = code
            all_dfs.append(df[['date', 'etf', 'open', 'high', 'low', 'close', 'volume']])
        except Exception:
            pass
        time.sleep(0.3)

    if not all_dfs:
        print("  无可用的 ETF 数据")
        return pd.DataFrame()

    df = pd.concat(all_dfs).set_index(['date', 'etf']).sort_index()
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = df[col].astype(float)
    pd.to_pickle(df, ETF_CACHE)
    n_etf = df.index.get_level_values('etf').nunique()
    n_day = df.index.get_level_values('date').nunique()
    print(f"  已缓存 {n_etf} 只 ETF, {n_day} 天 ({os.path.getsize(ETF_CACHE)/1024/1024:.1f}MB)")
    return df


def _supplement_etf(df_cache, cached_end, want_end):
    """增量补充 ETF 数据"""
    import akshare as ak
    all_new = []
    for code, name in ETF_POOL:
        try:
            df = ak.fund_etf_hist_sina(symbol=_sina_sym(code))
            if df.empty:
                continue
            df['date'] = pd.to_datetime(df['date'])
            df = df[(df['date'] > cached_end) & (df['date'] <= want_end)]
            if df.empty:
                continue
            df['etf'] = code
            all_new.append(df[['date', 'etf', 'open', 'high', 'low', 'close', 'volume']])
        except Exception:
            pass
        time.sleep(0.3)

    if all_new:
        df_new = pd.concat(all_new).set_index(['date', 'etf']).sort_index()
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df_new[col] = df_new[col].astype(float)
        df_full = pd.concat([df_cache, df_new])
        df_full = df_full[~df_full.index.duplicated(keep='last')].sort_index()
        pd.to_pickle(df_full, ETF_CACHE)
        print(f"  缓存已更新到 {want_end}")
        return df_full
    return df_cache


# ─── ETF→个股选股 ──────────────────────────────────

def select_stocks_from_sectors(etf_picks=None, top_n_etf=5, top_n_stock=3):
    """
    ETF 选板块 → 板块内 α 选个股

    用 AKShare 获取 ETF 持仓（前 15 大），再用 α 因子排序。

    Args:
        etf_picks: [(code, score), ...]，None 则自动运行板块轮动
        top_n_etf: 前 N 个板块
        top_n_stock: 每板块选 N 只个股

    Returns:
        [(stock_code, alpha_score, etf_code, sector_name), ...]
    """
    if etf_picks is None:
        df = fetch_etf_data()
        if df.empty:
            return []
        close = df['close'].unstack('etf')
        daily_ret = close.pct_change().clip(-0.20, 0.20)
        mom = (1 + daily_ret).rolling(20).apply(lambda x: x.prod(), raw=True) - 1
        ranking = mom.iloc[-1].dropna().sort_values(ascending=False)
        etf_picks = list(ranking.head(top_n_etf).items())

    import akshare as ak

    print(f"\n▶ 从强势板块中选个股（ETF 持仓 α 排序）:")
    all_picks = []
    for etf_code, etf_score in etf_picks:
        sector_name = dict(ETF_POOL).get(etf_code, etf_code)

        # 获取 ETF 持仓
        try:
            hold = ak.fund_portfolio_hold_em(symbol=etf_code, date='2026')
        except Exception:
            hold = pd.DataFrame()

        if hold.empty or '股票代码' not in hold.columns:
            print(f"  {sector_name}: 无持仓数据")
            continue

        stocks = [f"{r['股票代码']}.XSHG" if str(r['股票代码']).startswith(('6', '9'))
                  else f"{r['股票代码']}.XSHE" for _, r in hold.iterrows()]
        stocks = list(dict.fromkeys(stocks))  # 去重

        # 从缓存取持仓股行情
        try:
            df_cache = pd.read_pickle('data_cache.pkl')
            mask = df_cache.index.get_level_values('stock').isin(stocks)
            df_s = df_cache[mask]
        except Exception:
            df_s = pd.DataFrame()

        if df_s.empty or 'close' not in df_s.columns:
            print(f"  {sector_name}: 持仓股无行情数据")
            continue

        close_s = df_s['close'].unstack('stock').dropna(axis=1, how='all')
        mom_vals = close_s.pct_change(20).iloc[-1].dropna().sort_values(ascending=False)
        top = list(mom_vals.head(top_n_stock).items())

        print(f"  {sector_name} ({etf_code}): α 动量 Top {top_n_stock}")
        for s_code, s_score in top:
            try:
                info = jqdatasdk.get_security_info(s_code)
                s_name = info.display_name if info else ''
            except Exception:
                s_name = ''
            price = close_s[s_code].iloc[-1]
            print(f"    {s_code} {s_name:>8} {price:>8.2f}  动量 {s_score:+.4f}")
            all_picks.append((s_code, s_score, etf_code, sector_name))

    return all_picks


# ─── ETF 轮动选股 ───────────────────────────────────

def select_etf(top_n=5):
    """ETF 动量轮动：选 Top N"""
    print("板块轮动 — ETF 动量排名")
    print("=" * 55)

    df = fetch_etf_data()
    if df.empty:
        return

    close = df['close'].unstack('etf')
    # 过滤异常日收益率后算动量
    daily_ret = close.pct_change().clip(-0.20, 0.20)
    mom = (1 + daily_ret).rolling(20).apply(lambda x: x.prod(), raw=True) - 1
    last_date = mom.index[-1]
    ranking = mom.loc[last_date].dropna().sort_values(ascending=False)

    print(f"\n{'排名':>4} {'ETF':>8} {'名称':>8} {'收盘':>8} {'20日动量':>10}")
    print("-" * 42)
    for i, (code, score) in enumerate(ranking.items(), 1):
        name = dict(ETF_POOL).get(code, '')
        price = close[code].iloc[-1]
        print(f"{i:>4} {code:>8} {name:>8} {price:>8.4f} {score:>10.4f}")

    picks = list(ranking.head(top_n).items())
    print(f"\n▶ 推荐买入 Top {top_n}:")
    for code, score in picks:
        name = dict(ETF_POOL).get(code, '')
        price = close[code].iloc[-1]
        print(f"  {code} {name}  现价 {price:.4f}  动量 {score:.4f}")


# ─── 板块轮动历史 → MD 文件 ───────────────────────

def _color_gradient(val, period='month'):
    """
    红色系（正收益）和绿色系（负收益），按时间粒度使用不同档位

    Args:
        val: 收益率
        period: 'day' / 'week' / 'month'
    """
    if period == 'day':
        # 日：±5%, ±3%, ±1%, ±0.2% 以内不标色
        if abs(val) < 0.002:
            return ""
        if val >= 0.05:    return "#800303"
        if val >= 0.04:    return "#CC0000"
        if val >= 0.03:    return "#EE3333"
        if val >= 0.01:    return "#FF8888"
        if val >= 0:       return "#F0C4C4"
        if val <= -0.05:   return "#013801"
        if val <= -0.04:   return "#006600"
        if val <= -0.03:   return "#44AA44"
        if val <= -0.01:   return "#88DD88"
        return "#B8D4B8"

    if period == 'week':
        # 周：±10%, ±5%, ±3%, ±0.3% 以内不标色
        if abs(val) < 0.003:
            return ""
        if val >= 0.10:    return "#800303"
        if val >= 0.07:    return "#CC0000"
        if val >= 0.05:    return "#EE3333"
        if val >= 0.03:    return "#FF8888"
        if val >= 0:       return "#F0C4C4"
        if val <= -0.10:   return "#013801"
        if val <= -0.07:   return "#006600"
        if val <= -0.05:   return "#44AA44"
        if val <= -0.03:   return "#88DD88"
        return "#B8D4B8"

    # month (默认): ±25%, ±15%, ±10%, ±5%, ±3%
    if abs(val) < 0.03:
        return ""
    if val >= 0.25:    return "#800303"
    if val >= 0.15:    return "#CC0000"
    if val >= 0.10:    return "#EE3333"
    if val >= 0.05:    return "#FF8888"
    if val >= 0:       return "#F0C4C4"
    if val <= -0.25:   return "#013801"
    if val <= -0.15:   return "#006600"
    if val <= -0.10:   return "#44AA44"
    if val <= -0.05:   return "#88DD88"
    return "#B8D4B8"


def export_history(period='month', count=12, output='output/sector_history.md'):
    """
    导出板块轮动历史到 MD 文件（带颜色标记）

    Args:
        period: 'month' 或 'week'
        count: 展示期数
        output: 输出文件路径
    """
    df = fetch_etf_data()
    if df.empty:
        print("  无数据")
        return

    os.makedirs('output', exist_ok=True)

    close = df['close'].unstack('etf')

    # 单日 > 20% 视为数据跳空（除权/拆分），跳过不参与复利计算
    raw_ret = close.pct_change()
    ret = raw_ret.where(raw_ret.abs() <= 0.20, 0.0)

    # 按周期分组
    if period == 'day':
        groups = ret.groupby(ret.index)
        period_label = '日'
    elif period == 'week':
        iso = ret.index.isocalendar()
        groups = ret.groupby(iso.year.astype(str) + '-W' + iso.week.astype(str).str.zfill(2))
        period_label = '周'
    else:
        groups = ret.groupby(ret.index.to_period('M'))
        period_label = '月'

    # 计算各周期各 ETF 累计收益
    rows = []
    for name, group in groups:
        period_ret = (1 + group).prod() - 1
        label = str(name.date()) if period == 'day' else str(name)
        rows.append((label, period_ret))

    rows = rows[-count:]

    # 最新排最上面
    rows.reverse()

    # 写 MD 文件
    with open(output, 'w', encoding='utf-8') as f:
        f.write(f"# 板块轮动走势（每{period_label}）\n\n")
        f.write(f"> 生成时间: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}  \n")
        if period == 'day':
            color_desc = ("<span style='color:#CC0000'>■</span> ≥+5%  "
                          "<span style='color:#EE3333'>■</span> +3~+5%  "
                          "<span style='color:#FF8888'>■</span> +1~+3%  "
                          "<span style='color:#88DD88'>■</span> -1~-3%  "
                          "<span style='color:#44AA44'>■</span> -3~-5%  "
                          "<span style='color:#006600'>■</span> ≤-5%  "
                          "|±0.2%| 以内不标色")
        elif period == 'week':
            color_desc = ("<span style='color:#CC0000'>■</span> ≥+10%  "
                          "<span style='color:#EE3333'>■</span> +5~+10%  "
                          "<span style='color:#FF8888'>■</span> +3~+5%  "
                          "<span style='color:#88DD88'>■</span> -3~-5%  "
                          "<span style='color:#44AA44'>■</span> -5~-10%  "
                          "<span style='color:#006600'>■</span> ≤-10%  "
                          "|±0.3%| 以内不标色")
        else:
            color_desc = ("<span style='color:#CC0000'>■</span> ≥+15%  "
                          "<span style='color:#EE3333'>■</span> +10~+15%  "
                          "<span style='color:#FF8888'>■</span> +5~+10%  "
                          "<span style='color:#88DD88'>■</span> -5~-10%  "
                          "<span style='color:#44AA44'>■</span> -10~-15%  "
                          "<span style='color:#006600'>■</span> ≤-15%  "
                          "|±3%| 以内不标色")
        f.write(f"> 颜色说明: {color_desc}\n\n")
        f.write("<style>td, th { white-space: nowrap; }</style>\n\n")

        # 表头（最新时间在左边）
        time_labels = [r[0] for r in rows]
        header = "| ETF | " + " | ".join(time_labels) + " |"
        sep = "| --- | " + " | ".join(["---"] * len(time_labels)) + " |"
        f.write(header + "\n")
        f.write(sep + "\n")

        # 每只 ETF 一行
        for code, name in ETF_POOL:
            cells = [name]
            for label, period_ret in rows:
                if code in period_ret.index and pd.notna(period_ret[code]):
                    v = period_ret[code]
                    color = _color_gradient(v, period)
                    disp = f"{v*100:+.1f}%"
                    if color:
                        cells.append(f"<span style='color:{color}'>{disp}</span>")
                    else:
                        cells.append(disp)
                else:
                    cells.append("-")
            f.write("| " + " | ".join(cells) + " |\n")

    print(f"板块轮动历史已导出: {output}")


# ─── 兼容旧接口 ─────────────────────────────────────

def show_history(period='month', top_n=3, count=12):
    """直接调用 export_history（旧接口兼容）"""
    export_history(period, count)


# ─── CLI 入口 ───────────────────────────────────────

def run(mode='etf', **kwargs):
    if mode == 'etf':
        select_etf(**kwargs)
    elif mode == 'history':
        export_history(**kwargs)


if __name__ == '__main__':
    import sys
    mode = sys.argv[1] if len(sys.argv) > 1 else 'etf'
    run(mode)
