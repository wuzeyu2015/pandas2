"""
pandas2 公共模块

提供 JQData 数据获取、字体配置、 Backtrader 回测引擎
"""

import os
import warnings
import backtrader as bt
import jqdatasdk
import pandas as pd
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


def GetStockDatApi(code, start='20250218', end='20260225', frequency='1d'):
    """获取单只股票日线数据"""
    jq_code = _to_jqcode(code)

    try:
        df = jqdatasdk.get_price(
            jq_code, start_date=start, end_date=end,
            fq='post', frequency=frequency,
            fields=['open', 'close', 'low', 'high', 'volume'],
            round=False
        )
    except Exception as e:
        print(f"获取数据失败 [{jq_code}]: {e}")
        return pd.DataFrame()

    if df.empty:
        print(f"未获取到数据 [{jq_code}]")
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

    print(f"获取 {len(df)} 条数据 [{jq_code}] {df.index[0].date()} ~ {df.index[-1].date()}")
    return df


def get_universe_stocks(index_code='000300.XSHG', date='20251231'):
    """获取指数成分股列表"""
    stocks = jqdatasdk.get_index_stocks(index_code, date=date)
    print(f"获取 {len(stocks)} 只成分股 来自 {index_code}")
    return stocks


def fetch_multi_stock(codes, start='20250218', end='20260225'):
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
    print(f"\n{'='*70}")
    print(f"策略: {strategy_class.__name__}")
    print(f"标的: {code}  {start} ~ {end}  频率: {frequency}")
    print(f"资金: {initial_cash:,.0f}  佣金: {commission*100:.3f}%")
    if strategy_kwargs:
        print(f"参数: {strategy_kwargs}")
    print(f"{'='*70}\n")

    data = GetStockDatApi(code, start, end, frequency)
    if data.empty:
        print("数据为空，退出")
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

    print(f"初始: {cerebro.broker.getvalue():.2f}")
    results = cerebro.run()
    strat = results[0]
    final = cerebro.broker.getvalue()
    print(f"最终: {final:.2f}  ({(final-initial_cash)/initial_cash*100:+.2f}%)")

    print_analysis(strat)

    if plot:
        savefig = savefig or f'output/{strategy_class.__name__}.png'
        os.makedirs('output', exist_ok=True)
        cerebro.plot(dpi=150, numfigs=2, iplot=False, figsize=(20, 9), style='line',
                     barup='red', bardown='green', volup='red', voldown='green')
        plt.savefig(savefig, dpi=150, bbox_inches='tight')
        print(f"图表保存: {savefig}")
        plt.close()

    return results, cerebro


def print_analysis(strat):
    """打印分析报告"""
    print(f"\n{'='*60}")
    print("性能分析")
    print('='*60)
    try:
        s = strat.analyzers.sharpe.get_analysis().get('sharperatio')
        print(f"夏普比率: {s:.4f}" if s else "夏普比率: N/A")
    except Exception:
        pass
    try:
        dd = strat.analyzers.drawdown.get_analysis()
        print(f"最大回撤: {dd['max']['drawdown']:.2f}% ({dd['max']['len']}天)")
    except Exception:
        pass
    try:
        r = strat.analyzers.returns.get_analysis()
        print(f"年化收益: {r['ravg']*252*100:.2f}%")
    except Exception:
        pass
    try:
        t = strat.analyzers.trades.get_analysis()
        closed = t.total.closed if hasattr(t, 'total') else 0
        if closed > 0:
            won = t.won.total
            lost = t.lost.total
            print(f"交易: {closed}次  胜率: {won/closed*100:.1f}%")
    except Exception:
        pass
    print('='*60 + '\n')
