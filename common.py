"""
pandas2 公共模块

提供数据获取（JQData + Tushare）、字体配置、Backtrader 回测引擎
"""

import os
import warnings
import backtrader as bt
import jqdatasdk
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

warnings.filterwarnings("ignore")

# ─── 字体 ─────────────────────────────────────────────
font_path = "/usr/share/fonts/google-noto-sans-cjk-fonts/NotoSansCJK-Regular.ttc"
if os.path.exists(font_path):
    fp = font_manager.FontProperties(fname=font_path)
    plt.rcParams.update({"font.family": fp.get_name(), "axes.unicode_minus": False})
else:
    plt.rcParams['font.sans-serif'] = ['Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'SimHei']
    plt.rcParams['axes.unicode_minus'] = False

# ─── JQData ───────────────────────────────────────────
JQ_USER = os.getenv('JQ_USER', '18380280516')
JQ_PASS = os.getenv('JQ_PASS', '306116315yY')
jqdatasdk.auth(JQ_USER, JQ_PASS)

# ─── Tushare ──────────────────────────────────────────
TS_TOKEN = os.getenv('TS_TOKEN', '68bfb2cf8339b7530d8285e5929f6bfd240ce0adae5b2bc1e69632b0')
_ts_pro = None

# ─── 全量选股范围（宽基指数 + 申万行业 + 中证行业）───
# 缩写 → (AKShare代码, 中文名, 分类)
UNIVERSE_MAP = {
    # 宽基指数
    'sz50':   ('000016', '上证50', '宽基'),
    'hs300':  ('000300', '沪深300', '宽基'),
    'zz500':  ('000905', '中证500', '宽基'),
    'zz800':  ('000906', '中证800', '宽基'),
    'zz1000': ('000852', '中证1000', '宽基'),
    'zz2000': ('932263', '中证2000', '宽基'),
    'cyb':    ('399006', '创业板指', '宽基'),
    'kc50':   ('000688', '科创50', '宽基'),
    'szzc':   ('399001', '深证成指', '宽基'),
    'cyb50':  ('399673', '创业板50', '宽基'),
    # 申万一级行业
    'sw_agriculture':  ('801010', '农林牧渔', '申万行业'),
    'sw_mining':       ('801020', '采掘', '申万行业'),
    'sw_chemical':     ('801030', '化工', '申万行业'),
    'sw_steel':        ('801040', '钢铁', '申万行业'),
    'sw_metal':        ('801050', '有色金属', '申万行业'),
    'sw_building':     ('801060', '建筑材料', '申万行业'),
    'sw_decoration':   ('801070', '建筑装饰', '申万行业'),
    'sw_electronics':  ('801080', '电子', '申万行业'),
    'sw_computer':     ('801090', '计算机', '申万行业'),
    'sw_media':        ('801100', '传媒', '申万行业'),
    'sw_telecom':      ('801110', '通信', '申万行业'),
    'sw_food':         ('801120', '食品饮料', '申万行业'),
    'sw_textile':      ('801130', '纺织服装', '申万行业'),
    'sw_light_manuf':  ('801140', '轻工制造', '申万行业'),
    'sw_medicine':     ('801150', '医药生物', '申万行业'),
    'sw_realestate':   ('801160', '房地产', '申万行业'),
    'sw_transport':    ('801170', '交通运输', '申万行业'),
    'sw_trade':        ('801180', '商业贸易', '申万行业'),
    'sw_bank':         ('801190', '银行', '申万行业'),
    'sw_nonbankfin':   ('801200', '非银金融', '申万行业'),
    'sw_leisure':      ('801210', '休闲服务', '申万行业'),
    'sw_machinery':    ('801220', '机械设备', '申万行业'),
    'sw_compreh':      ('801230', '综合', '申万行业'),
    'sw_it':           ('801250', '信息技术', '申万行业'),
    # 中证行业
    'csi_energy':    ('000908', '中证能源', '中证行业'),
    'csi_material':  ('000909', '中证材料', '中证行业'),
    'csi_industry':  ('000910', '中证工业', '中证行业'),
    'csi_discretion':('000911', '中证可选', '中证行业'),
    'csi_staple':    ('000912', '中证消费', '中证行业'),
    'csi_health':    ('000913', '中证医药', '中证行业'),
    'csi_finance':   ('000914', '中证金融', '中证行业'),
    'csi_info':      ('000915', '中证信息', '中证行业'),
    'csi_telecom':   ('000916', '中证电信', '中证行业'),
    'csi_utility':   ('000917', '中证公用', '中证行业'),
}


def resolve_universe(name):
    """将缩写或代码转为标准 numeric code（用于 ak.index_stock_cons）"""
    if not name:
        return '000300'  # 默认沪深300
    key = name.lower().replace('-', '')
    if key in UNIVERSE_MAP:
        return UNIVERSE_MAP[key][0]
    # 直接传入代码的情况
    return name.split('.')[0]  # 去后缀


def cache_all_universes():
    """预缓存所有指数/行业的成分股列表"""
    import time
    print(f"预缓存 {len(UNIVERSE_MAP)} 个指数/行业成分股...")
    ok = 0
    for abbr, (code, cname, ctype) in UNIVERSE_MAP.items():
        try:
            stocks = get_universe_stocks(code, date='20260225')
            if stocks:
                ok += 1
                print(f"  [{ok:2d}] {cname:8s} {code:>6s}  {len(stocks):>4d} 只 {abbr}")
            time.sleep(0.3)
        except Exception:
            pass
    print(f"\n完成: {ok}/{len(UNIVERSE_MAP)}")


def print_universe_menu():
    """打印可用的选股范围"""
    by_type = {}
    for abbr, (code, cname, ctype) in UNIVERSE_MAP.items():
        by_type.setdefault(ctype, []).append((abbr, code, cname))

    lines = []
    for ctype in ['宽基', '申万行业', '中证行业']:
        lines.append(f"  【{ctype}】")
        items = by_type.get(ctype, [])
        # 每行放4个
        for i in range(0, len(items), 4):
            row = items[i:i+4]
            parts = [f"{abbr:>18s}" for abbr, _, _ in row]
            lines.append("    " + "  ".join(parts))
    return "\n".join(lines)


def ts_pro():
    global _ts_pro
    if _ts_pro is None:
        import tushare as ts
        ts.set_token(TS_TOKEN)
        _ts_pro = ts.pro_api()
    return _ts_pro


def _to_jqcode(code):
    """统一转 JQData 格式 (XSHG/XSHE)"""
    if '.' in code:
        sym, suffix = code.split('.')
        suffix = suffix.upper()
        if suffix in ('SH', 'XSHG'):
            return f"{sym}.XSHG"
        elif suffix in ('SZ', 'XSHE'):
            return f"{sym}.XSHE"
        return code  # 已有正确格式
    if code.startswith('6'):
        return f"{code}.XSHG"
    elif code.startswith(('sz', 'sh')):
        clean = code[2:]
        return f"{clean}.XSHG" if clean.startswith('6') else f"{clean}.XSHE"
    else:
        return f"{code}.XSHE"


def _to_tscode(code):
    """统一转 Tushare 格式 (SH/SZ)"""
    if '.' in code:
        sym, suffix = code.split('.')
        suffix = suffix.upper().replace('XSHG', 'SH').replace('XSHE', 'SZ')
        return f"{sym}.{suffix}"
    if code.startswith('6'):
        return f"{code}.SH"
    elif code.startswith(('0', '2', '3')):
        return f"{code}.SZ"
    return f"{code}.SH"


def _to_akcode(code):
    """统一转 AKShare 格式 (sh600519/sz000001)"""
    sym = code.split('.')[0]
    if code.startswith(('6', '9', '688')) or '.SH' in code or '.XSHG' in code:
        return f"sh{sym}"
    return f"sz{sym}"


_SILENT = False  # 全局静默开关

def silence(flag=True):
    """设置静默模式（选股批量拉数据时用）"""
    global _SILENT
    _SILENT = flag


def yesterday():
    """返回昨天的日期字符串 YYYYMMDD"""
    from datetime import datetime, timedelta
    return (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')


def GetStockDatApi(code, start='20250501', end=None, frequency='1d', source='auto'):
    if end is None:
        end = yesterday()
    """
    获取单只股票日线数据

    Args:
        code: 股票代码，如 600519 或 600519.SH
        source: 'jqdata' / 'tushare' / 'auto' (JQData 优先，超出权限自动切 Tushare)
    """
    if source == 'auto':
        # JQData 权限 ~2026-02-27，超出时直接走 AKShare
        end_num = end.replace('-', '')
        if end_num > '20260301':
            return GetStockDatApi(code, start, end, frequency, source='akshare')
        df = GetStockDatApi(code, start, end, frequency, source='jqdata')
        if not df.empty:
            return df
        return GetStockDatApi(code, start, end, frequency, source='akshare')

    if source == 'jqdata':
        jq_code = _to_jqcode(code)
        try:
            df = jqdatasdk.get_price(
                jq_code, start_date=start, end_date=end,
                fq='post', frequency=frequency,
                fields=['open', 'close', 'low', 'high', 'volume'],
                round=False
            )
        except Exception as e:
            print(f"  JQData 失败 [{jq_code}]: {e}")
            return pd.DataFrame()

        if df.empty:
            return pd.DataFrame()

        if not isinstance(df.index, pd.DatetimeIndex):
            for col in ['time', 'day']:
                if col in df.columns:
                    df[col] = pd.to_datetime(df[col])
                    df.set_index(col, inplace=True)
                    break

        for col in ['open', 'close', 'high', 'low', 'volume']:
            if col in df.columns:
                df[col] = df[col].astype(float)

        print(f"  获取 {len(df)} 条 [JQData] {df.index[0].date()} ~ {df.index[-1].date()}")
        return df

    if source == 'tushare':
        ts_code = _to_tscode(code)
        try:
            # Tushare 日线数据
            df = ts_pro().daily(ts_code=ts_code, start_date=start, end_date=end)
            if df.empty:
                return pd.DataFrame()

            df = df.rename(columns={
                'trade_date': 'date', 'vol': 'volume',
                'ts_code': 'stock',
            })
            df['date'] = pd.to_datetime(df['date'])
            df = df.sort_values('date')
            df = df.set_index('date')
            df = df[['open', 'high', 'low', 'close', 'volume']]

            # 尝试补齐前复权 (Tushare 默认不复权，但 adj_factor 接口限频)
            try:
                adj = ts_pro().adj_factor(ts_code=ts_code, start_date=start, end_date=end)
                if not adj.empty:
                    adj = adj.sort_values('trade_date')
                    adj['adj_factor'] = adj['adj_factor'].astype(float)
                    adj_ratio = adj['adj_factor'].iloc[-1] / adj['adj_factor']
                    df = df.join(adj_ratio.rename('adj_ratio'), how='left')
                    df['adj_ratio'] = df['adj_ratio'].fillna(1)
                    for col in ['open', 'high', 'low', 'close']:
                        df[col] = (df[col] * df['adj_ratio']).astype(float)
                    df = df.drop(columns=['adj_ratio'])
            except Exception:
                pass  # 不复权也能用

            if not _SILENT:
                print(f"  获取 {len(df)} 条 [Tushare] {df.index[0].date()} ~ {df.index[-1].date()}")
            return df
        except Exception as e:
            print(f"  Tushare 失败 [{ts_code}]: {e}")
            return pd.DataFrame()

    if source == 'akshare':
        ak_code = _to_akcode(code)
        try:
            import akshare as ak
            df = ak.stock_zh_a_daily(symbol=ak_code, adjust='qfq',
                                      start_date=start, end_date=end)
            if df.empty:
                return pd.DataFrame()
            df = df.set_index('date')
            df.index = pd.to_datetime(df.index)
            df = df[['open', 'high', 'low', 'close', 'volume']]
            for col in df.columns:
                df[col] = df[col].astype(float)
            if not _SILENT:
                print(f"  获取 {len(df)} 条 [AKShare] {df.index[0].date()} ~ {df.index[-1].date()}")
            return df
        except Exception as e:
            if not _SILENT:
                print(f"  AKShare 失败 [{ak_code}]: {e}")
            return pd.DataFrame()


def get_universe_stocks(index_code='000300.XSHG', date='20251231'):
    """获取指数成分股列表（带缓存）"""
    import hashlib
    cache_key = hashlib.md5(f"{index_code}_{date}".encode()).hexdigest()[:12]
    cache_file = f'.index_cache_{cache_key}.pkl'

    if os.path.exists(cache_file):
        stocks = pd.read_pickle(cache_file)
        print(f"获取 {len(stocks)} 只成分股 来自 {index_code} (缓存)")
        return stocks

    try:
        stocks = jqdatasdk.get_index_stocks(index_code, date=date)
        pd.to_pickle(stocks, cache_file)
        print(f"获取 {len(stocks)} 只成分股 来自 {index_code}")
        return stocks
    except Exception as e:
        print(f"JQData 获取成分股失败: {e}")
        # AKShare 备用
        try:
            import akshare as ak
            sym = index_code.split('.')[0]  # 000300 → '000300'
            df_cons = ak.index_stock_cons(symbol=sym)
            if df_cons is not None and not df_cons.empty:
                col = [c for c in df_cons.columns if '代码' in c or 'code' in c.lower()][0]
                stocks = df_cons[col].dropna().unique().tolist()
                # 转 JQData 格式
                stocks = [_to_jqcode(s) for s in stocks]
                pd.to_pickle(stocks, cache_file)
                print(f"获取 {len(stocks)} 只成分股 来自 {sym} (AKShare)")
                return stocks
        except Exception as e2:
            print(f"AKShare 备用也失败: {e2}")
        return []


def fetch_multi_stock(codes, start='20250501', end='20260529'):
    """批量获取多只股票的日线数据，返回 MultiIndex (date, stock)"""
    all_dfs = []
    for code in codes:
        df = GetStockDatApi(code, start, end)
        if not df.empty:
            df['stock'] = code
            all_dfs.append(df)
    if not all_dfs:
        return pd.DataFrame()
    df = pd.concat(all_dfs)
    df = df.reset_index().set_index(['index', 'stock'])
    df.index.names = ['date', 'stock']
    return df


# ─── Backtrader 回测引擎 ─────────────────────────────

def run_backtest(strategy_class, code, start, end, frequency='1d',
                 initial_cash=100000.0, commission=0.001, plot=True,
                 savefig=None, **strategy_kwargs):
    """统一回测引擎"""
    params_str = f" 参数: {strategy_kwargs}" if strategy_kwargs else ""
    print(f"\n▶ {strategy_class.__name__}  {code}  {start}~{end}{params_str}")

    data = GetStockDatApi(code, start, end, frequency)
    if data.empty:
        print("  数据为空，退出")
        return None, None

    cerebro = bt.Cerebro()
    cerebro.adddata(bt.feeds.PandasData(dataname=data, nocase=True))
    cerebro.addstrategy(strategy_class, **strategy_kwargs)
    cerebro.broker.setcash(initial_cash)
    cerebro.broker.setcommission(commission=commission)

    for ana, name in [
        (bt.analyzers.SharpeRatio, 'sharpe'),
        (bt.analyzers.DrawDown, 'drawdown'),
        (bt.analyzers.Returns, 'returns'),
        (bt.analyzers.TradeAnalyzer, 'trades'),
    ]:
        cerebro.addanalyzer(ana, _name=name)

    results = cerebro.run()
    strat = results[0]
    final = cerebro.broker.getvalue()
    profit = (final - initial_cash) / initial_cash * 100

    print_analysis(strat)

    if plot:
        savefig = savefig or f'output/{strategy_class.__name__}.png'
        os.makedirs('output', exist_ok=True)
        import matplotlib.dates as mdates
        import matplotlib.pyplot as plt
        figs = cerebro.plot(dpi=150, numfigs=2, iplot=False, figsize=(20, 9), style='line',
                            barup='red', bardown='green', volup='red', voldown='green')
        for fig_list in figs:
            for fig_obj in fig_list:
                for ax in fig_obj.axes:
                    try:
                        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
                        ax.xaxis.set_major_locator(mdates.AutoDateLocator())
                        plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right', fontsize=9)
                    except Exception:
                        pass
        plt.savefig(savefig, dpi=150, bbox_inches='tight')
        print(f"  图表: {savefig}")
        plt.close()

    return results, cerebro


def print_analysis(strat):
    """打印分析报告（一行）"""
    parts = []
    try:
        s = strat.analyzers.sharpe.get_analysis().get('sharperatio')
        if s:
            parts.append(f"夏普 {s:.2f}")
    except Exception:
        pass
    try:
        dd = strat.analyzers.drawdown.get_analysis()
        parts.append(f"回撤 {dd['max']['drawdown']:.1f}%")
    except Exception:
        pass
    try:
        r = strat.analyzers.returns.get_analysis()
        parts.append(f"年化 {r['ravg']*252*100:.2f}%")
    except Exception:
        pass
    try:
        t = strat.analyzers.trades.get_analysis()
        closed = t.total.closed
        if closed > 0:
            won = t.won.total
            parts.append(f"交易{closed}次(胜率{won/closed*100:.0f}%)")
    except Exception:
        pass
    if parts:
        print(f"  {' | '.join(parts)}")
