"""
pandas2 公共模块

数据源统一使用 AKShare（新浪）
"""

import os
import warnings
import backtrader as bt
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

# ─── 全量选股范围（宽基指数 + 申万行业 + 中证行业 + 中证主题）───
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
    # 中证主题指数
    'csi_bank':       ('399986', '中证银行', '中证主题'),
    'csi_securities': ('399975', '中证证券', '中证主题'),
    'csi_insurance':  ('399984', '中证保险', '中证主题'),
    'csi_realestate': ('399985', '中证地产', '中证主题'),
    'csi_wine':       ('399997', '中证白酒', '中证主题'),
    'csi_med':        ('399989', '中证医疗', '中证主题'),
    'csi_pharma':     ('399981', '中证创新药', '中证主题'),
    'csi_media':      ('399971', '中证传媒', '中证主题'),
    'csi_military':   ('399967', '中证军工', '中证主题'),
    'csi_newenergy':  ('399808', '中证新能源', '中证主题'),
    'csi_nev':        ('399976', '中证新能源汽车', '中证主题'),
    'csi_pv':         ('931151', '中证光伏产业', '中证主题'),
    'csi_semi':       ('931865', '中证半导体', '中证主题'),
    'csi_ai':         ('930713', '中证人工智能', '中证主题'),
    'csi_5g':         ('931079', '中证5G通信', '中证主题'),
    'csi_consumer':   ('931068', '中证消费龙头', '中证主题'),
    'csi_tech':       ('931087', '中证科技龙头', '中证主题'),
    'csi_appliance':  ('930697', '中证家电', '中证主题'),
    'csi_env':        ('000827', '中证环保', '中证主题'),
    'csi_dividend':   ('000922', '中证红利', '中证主题'),
    'csi_central':    ('000932', '中证央企', '中证主题'),
    'csi_soe':        ('000955', '中证国企', '中证主题'),
    'csi_robot':      ('931149', '中证机器人', '中证主题'),
    'csi_digital':    ('931246', '中证数字经济', '中证主题'),
    'csi_const':      ('930608', '中证基建工程', '中证主题'),
    'csi_agri':       ('000949', '中证农业', '中证主题'),
    'csi_tourism':    ('930630', '中证旅游', '中证主题'),
    'csi_consumerele':('931877', '中证消费电子', '中证主题'),
    'csi_communeq':   ('931160', '中证通信设备', '中证主题'),
    'csi_materials':  ('931141', '中证新材料', '中证主题'),
    'csi_ship':       ('931053', '中证船舶', '中证主题'),
    'csi_aviation':   ('931150', '中证航空装备', '中证主题'),
    'csi_chip':       ('H30007', '中证芯片产业', '中证主题'),
    'csi_cloud':      ('930851', '中证云计算', '中证主题'),
    'csi_infosec':    ('399998', '中证信息安全', '中证主题'),
    'csi_bio':        ('930726', '中证生物医药', '中证主题'),
    'csi_tcm':        ('930641', '中证中药', '中证主题'),
    'csi_food':       ('931772', '中证食品饮料', '中证主题'),
    'csi_coal':       ('H30533', '中证煤炭', '中证主题'),
    'csi_rare':       ('930598', '中证稀土', '中证主题'),
    'csi_power':      ('H30199', '中证电力', '中证主题'),
    'csi_energy_eq':  ('931587', '中证储能', '中证主题'),
    'csi_wind':       ('H30173', '中证风电', '中证主题'),
    'csi_auto':       ('930997', '中证汽车', '中证主题'),
    'csi_steel':      ('H30532', '中证钢铁', '中证主题'),
    'csi_nonferrous': ('930607', '中证有色', '中证主题'),
    'csi_hk_connect': ('931583', '中证港股通消费', '中证主题'),
    'csi_meat':       ('001202', '中证畜牧', '中证主题'),
    'csi_medical_eq': ('h30217', '中证医疗器械', '中证主题'),
    'csi_chemical':   ('930612', '中证化工', '中证主题'),
    'csi_water':      ('H30202', '中证水务', '中证主题'),
    'csi_ecommerce':  ('931495', '中证电商', '中证主题'),
    'csi_education':  ('931260', '中证教育', '中证主题'),
    'csi_logistics':  ('H30190', '中证物流', '中证主题'),
    'csi_light':      ('930770', '中证照明/LED', '中证主题'),
}


def resolve_universe(name):
    """将缩写或代码转为标准 numeric code（用于 ak.index_stock_cons）"""
    if not name:
        return None  # None → 全A模式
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
            stocks = get_universe_stocks(code, date=yesterday())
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
    for ctype in ['宽基', '申万行业', '中证行业', '中证主题']:
        lines.append(f"  【{ctype}】")
        items = by_type.get(ctype, [])
        # 每行放4个
        for i in range(0, len(items), 4):
            row = items[i:i+4]
            parts = [f"{abbr:>18s}" for abbr, _, _ in row]
            lines.append("    " + "  ".join(parts))
    return "\n".join(lines)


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


def _to_akcode(code):
    """统一转 AKShare 格式 (sh600519/sz000001)"""
    sym = code.split('.')[0]
    if code.startswith(('6', '9', '688')) or '.SH' in code or '.XSHG' in code:
        return f"sh{sym}"
    return f"sz{sym}"


# ─── 股票名称查询 ────────────────────────────────────
_NAME_CACHE = None

_NAME_CACHE = {}
_NAME_CACHE_TRIED = False

def get_stock_name(code):
    """获取股票中文名称（缓存）"""
    global _NAME_CACHE, _NAME_CACHE_TRIED
    if not _NAME_CACHE_TRIED:
        import akshare as ak
        try:
            df = ak.stock_info_a_code_name()
            for _, r in df.iterrows():
                _NAME_CACHE[str(r['code'])] = r['name']
        except Exception:
            try:
                df_sh = ak.stock_info_sh_name_code()
                for _, r in df_sh.iterrows():
                    _NAME_CACHE[str(r['证券代码'])] = r['证券简称']
                df_sz = ak.stock_info_sz_name_code()
                for _, r in df_sz.iterrows():
                    _NAME_CACHE[str(r['A股代码'])] = r['A股简称']
            except Exception:
                pass
        _NAME_CACHE_TRIED = True
    sym = code.split('.')[0]
    return _NAME_CACHE.get(sym, '')


_SILENT = False  # 全局静默开关

def silence(flag=True):
    """设置静默模式（选股批量拉数据时用）"""
    global _SILENT
    _SILENT = flag


def yesterday():
    """返回昨天的日期字符串 YYYYMMDD"""
    from datetime import datetime, timedelta
    return (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')


def GetStockDatApi(code, start='20250501', end=None):
    """
    获取单只股票日线数据（AKShare 新浪源，前复权）

    Args:
        code: 股票代码，如 600519.XSHG / 000001.XSHE
        start: 开始日期
        end: 结束日期（默认昨日）
    """
    if end is None:
        end = yesterday()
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


def get_universe_stocks(index_code='000300', date=None):
    """获取指数成分股列表（AKShare，带缓存）"""
    from datetime import datetime, timedelta
    if date is None:
        date = (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')
    import hashlib
    cache_key = hashlib.md5(f"{index_code}_{date}".encode()).hexdigest()[:12]
    cache_file = f'data/index_cache_{cache_key}.pkl'

    if os.path.exists(cache_file):
        stocks = pd.read_pickle(cache_file)
        print(f"获取 {len(stocks)} 只成分股 来自 {index_code} (缓存)")
        return stocks

    try:
        import akshare as ak
        sym = index_code.split('.')[0]
        df_cons = ak.index_stock_cons(symbol=sym)
        if df_cons is not None and not df_cons.empty:
            col = [c for c in df_cons.columns if '代码' in c or 'code' in c.lower()][0]
            stocks = df_cons[col].dropna().unique().tolist()
            stocks = [_to_jqcode(s) for s in stocks]
            pd.to_pickle(stocks, cache_file)
            print(f"获取 {len(stocks)} 只成分股 来自 {sym}")
            return stocks
    except Exception as e:
        print(f"获取成分股失败 {index_code}: {e}")
    return []


def fetch_multi_stock(codes, start='20250501', end=None):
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

    data = GetStockDatApi(code, start, end)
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
        savefig = savefig or f'output/png/{strategy_class.__name__}.png'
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
