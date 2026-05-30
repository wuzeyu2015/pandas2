"""
选股策略基类 — 提供共用函数

使用纯 pandas 模拟月度调仓，避免多标的 backtrader 的复杂性
"""

import numpy as np
from common import *


def fetch_universe(index_code='000300.XSHG', start='20250218', end='20260225', max_stocks=None):
    """获取指数成分股的日线数据，返回 MultiIndex (date, stock)"""
    stocks = get_universe_stocks(index_code, date=end)
    if max_stocks:
        stocks = stocks[:max_stocks]
        print(f"取样 {len(stocks)} 只 (共 {get_universe_stocks(index_code, date=end).__len__()} 只成分股)")

    all_dfs = []
    for code in stocks:
        try:
            df = jqdatasdk.get_price(
                code, start_date=start, end_date=end,
                fq='post', frequency='1d',
                fields=['open', 'close', 'low', 'high', 'volume'],
                round=False
            )
            if not df.empty:
                df['stock'] = code
                all_dfs.append(df)
        except Exception:
            continue

    df = pd.concat(all_dfs)
    df = df.reset_index().set_index(['index', 'stock'])
    df.index.names = ['date', 'stock']
    print(f"获取 {df.index.get_level_values('stock').nunique()} 只股票, "
          f"{df.index.get_level_values('date').nunique()} 个交易日")
    return df


def zscore(s):
    """横截面标准化 (中位数- MAD)"""
    med = s.median()
    mad = (s - med).abs().median() * 1.4826
    return (s.clip(med - 3 * mad, med + 3 * mad) - med) / (mad + 1e-8)


def simulate_rebalance(df, signal_col, top_n=10, rebalance_months=1):
    """
    模拟定期调仓

    Args:
        df: MultiIndex (date, stock) 数据，需含 signal_col
        signal_col: 用于排序的列名
        top_n: 每期选股数
        rebalance_months: 调仓间隔月数

    Returns:
        (portfolio_df, metrics_dict, latest_picks_list, signals_df)
    """
    dates = sorted(df.index.get_level_values('date').unique())
    prices = df['close'].unstack('stock')

    # 每月最后一个交易日调仓
    monthly = pd.Series(dates).groupby(pd.Series(dates).dt.to_period('M')).last().tolist()
    rebalance_dates = monthly[::rebalance_months]

    # 信号矩阵
    signals = df[signal_col].unstack('stock')

    # 模拟持仓
    cash = 1_000_000.0
    holdings = {}
    daily_values = []
    latest_picks = []

    for date in dates:
        if date in rebalance_dates and date in signals.index:
            ranking = signals.loc[date].dropna().sort_values(ascending=False)
            picks = ranking.head(top_n).index.tolist()
            latest_picks = [(s, ranking[s]) for s in picks]
            target_weight = 1.0 / len(picks)

            # 卖出
            sell_value = 0
            for s in list(holdings.keys()):
                if s not in picks and s in prices.columns and pd.notna(prices.loc[date, s]):
                    sell_value += holdings[s] * prices.loc[date, s]
                    del holdings[s]
            cash += sell_value

            # 买入
            for s in picks:
                if s in prices.columns and pd.notna(prices.loc[date, s]):
                    target_value = cash * target_weight
                    shares = target_value / prices.loc[date, s]
                    holdings[s] = holdings.get(s, 0) + shares
                    cash -= target_value
            cash = max(cash, 0)

        # 每日估值
        total = cash
        for s, shares in list(holdings.items()):
            if s in prices.columns and pd.notna(prices.loc[date, s]):
                total += shares * prices.loc[date, s]
            else:
                del holdings[s]
        daily_values.append(total)

    portfolio = pd.DataFrame({'value': daily_values}, index=dates)
    ret = portfolio['value'].pct_change().dropna()
    total_ret = (portfolio['value'].iloc[-1] / portfolio['value'].iloc[0] - 1)

    metrics = {
        'start_date': dates[0].date(),
        'end_date': dates[-1].date(),
        'initial_cash': 1_000_000,
        'final_value': portfolio['value'].iloc[-1],
        'total_return': total_ret * 100,
        'annual_return': ((1 + total_ret) ** (252 / len(ret)) - 1) * 100 if len(ret) > 0 else 0,
        'max_drawdown': ((portfolio['value'] / portfolio['value'].cummax() - 1).min() * 100),
        'sharpe': (ret.mean() / ret.std() * np.sqrt(252)) if ret.std() > 0 else 0,
        'trade_count': len(rebalance_dates),
    }

    return portfolio, metrics, latest_picks, signals


def print_selector_report(name, metrics):
    """打印选股回测报告"""
    print(f"\n{'='*60}")
    print(f"{name}")
    print(f"{'='*60}")
    print(f"期间: {metrics['start_date']} ~ {metrics['end_date']}")
    print(f"初始资金: {metrics['initial_cash']:,.0f}")
    print(f"最终资产: {metrics['final_value']:,.2f}")
    print(f"总收益率: {metrics['total_return']:+.2f}%")
    print(f"年化收益: {metrics['annual_return']:+.2f}%")
    print(f"最大回撤: {metrics['max_drawdown']:.2f}%")
    print(f"夏普比率: {metrics['sharpe']:.4f}")
    print(f"调仓次数: {metrics['trade_count']}")
    print('='*60)


def print_latest_picks(picks, prices, name):
    """打印最新一期选股结果"""
    if not picks:
        return
    print(f"\n▶ {name} — 最新持仓 ({prices.index[-1].date()}):")
    print(f"{'排名':>4} {'代码':>12} {'名称':>10} {'收盘价':>8} {'信号值':>10}")
    print("-" * 50)
    for i, (stock, score) in enumerate(picks, 1):
        name_str = ""
        try:
            info = jqdatasdk.get_security_info(stock)
            name_str = info.display_name if info else ""
        except Exception:
            pass
        close = prices[stock].iloc[-1] if stock in prices.columns else 0
        print(f"{i:>4} {stock:>12} {name_str:>10} {close:>8.2f} {score:>10.4f}")
    print()
