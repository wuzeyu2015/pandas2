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

# ─── 配置（从 config 导入）─────────────────────────
from config import UNIVERSE_MAP, resolve_universe, print_universe_menu


def _to_jqcode(code):
    """统一转 JQData 格式 (XSHG/XSHE)"""
    if '.' in code:
        sym, suffix = code.split('.')
        suffix = suffix.upper()
        if suffix in ('SH', 'XSHG'):
            return f"{sym}.XSHG"
        elif suffix in ('SZ', 'XSHE'):
            return f"{sym}.XSHE"
        return code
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
    """获取指数成分股列表（从缓存读取，不自动调 API）"""
    import hashlib
    from datetime import datetime
    if date is None:
        today = datetime.now()
        date = today.replace(day=1).strftime("%Y%m%d")
    cache_key = hashlib.md5(f"{index_code}_{date}".encode()).hexdigest()[:12]
    cache_file = f"data/index_cache_{cache_key}.pkl"

    if os.path.exists(cache_file):
        stocks = pd.read_pickle(cache_file)
        if not _SILENT:
            print(f"获取 {len(stocks)} 只成分股 来自 {index_code} (缓存)")
        return stocks

    # 无缓存，从 AKShare 拉取并缓存
    try:
        import akshare as ak
        sym = index_code.split('.')[0]
        df_cons = ak.index_stock_cons(symbol=sym)
        if df_cons is not None and not df_cons.empty:
            col = [c for c in df_cons.columns if '代码' in c or 'code' in c.lower()][0]
            stocks = df_cons[col].dropna().unique().tolist()
            stocks = [_to_jqcode(s) for s in stocks]
            pd.to_pickle(stocks, cache_file)
            if not _SILENT:
                print(f"获取 {len(stocks)} 只成分股 来自 {sym} (已缓存)")
            return stocks
    except Exception as e:
        if not _SILENT:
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
