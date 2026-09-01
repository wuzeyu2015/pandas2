"""回测引擎 — 定期调仓模拟"""
from dataclasses import dataclass, field
from typing import Optional
import pandas as pd
import numpy as np

from strategy.base import Strategy
from strategy.registry import get_strategy
from core.portfolio import Portfolio


@dataclass
class BacktestResult:
    """回测结果"""
    daily_values: pd.DataFrame          # index=date, columns=['value']
    metrics: dict                        # 绩效指标
    latest_picks: list                   # [(stock, score), ...]
    signals: pd.DataFrame                # date × stock 信号矩阵
    trades: list                         # 全量交易记录
    portfolio: Portfolio                 # 最终账户状态


class BacktestEngine:
    """
    定期调仓回测引擎。

    用法:
        engine = BacktestEngine(strategy, top_n=10)
        result = engine.run(df, verbose=True)
    """

    def __init__(self,
                 strategy: Optional[Strategy] = None,
                 strategy_num: Optional[int] = None,
                 initial_cash: float = 1_000_000.0,
                 top_n: int = 10,
                 rebalance_freq: str = 'M',
                 stop_loss_pct: float = 0.10,
                 stop_loss_atr: Optional[float] = None):
        if strategy is None and strategy_num is not None:
            strategy = get_strategy(strategy_num)
        if strategy is None:
            raise ValueError('必须提供 strategy 或 strategy_num')
        self._strategy = strategy
        self._initial_cash = initial_cash
        self._top_n = top_n
        self._rebalance_freq = rebalance_freq
        self._stop_loss_pct = stop_loss_pct
        self._stop_loss_atr = stop_loss_atr

    def run(self, df: pd.DataFrame, verbose: bool = False) -> BacktestResult:
        """执行回测"""
        dates = sorted(df.index.get_level_values('date').unique())
        prices = df['close'].unstack('stock')
        prices_val = prices.ffill()  # 估值用: 停牌/缺口日沿用最后价格

        # 调仓日
        idx_idx = pd.DatetimeIndex(dates)
        rebalance_dates = pd.Series(dates).groupby(
            idx_idx.to_period(self._rebalance_freq)).last().tolist()

        # 信号列（由策略计算，考虑每期过滤等特殊逻辑）
        signal_raw = self._strategy.compute_signal_for_backtest(df, rebalance_dates)
        signals = signal_raw.unstack('stock')

        # ATR
        atr = df['atr_14'].unstack('stock') if self._stop_loss_atr else None

        # 初始化账户
        portfolio = Portfolio(self._initial_cash)
        daily_values = []
        latest_picks = []

        for date in dates:
            curr = prices.loc[date] if date in prices.index else None

            # ── 止损检查（每日） ──
            if curr is not None and (self._stop_loss_pct > 0 or self._stop_loss_atr):
                for s in list(portfolio.positions.keys()):
                    cp = curr[s] if s in curr.index and pd.notna(curr[s]) else None
                    if cp is None:
                        continue
                    entry = portfolio.positions[s].avg_price

                    # ATR 动态止损优先
                    if self._stop_loss_atr and atr is not None:
                        a = (atr.loc[date, s] if s in atr.columns
                             and pd.notna(atr.loc[date, s]) else None)
                        if a is not None and cp < entry - self._stop_loss_atr * a:
                            sv = portfolio.sell_all(s, cp, date, reason='stop_loss_atr')
                            if verbose:
                                name = _get_name(s)
                                pnl = portfolio.trades[-1].pnl_pct if portfolio.trades else 0
                                print(f"  ⛔ATR止损 {name:>8} {s:>12}  卖出价 {cp:.2f}  ATR={a:.2f}  亏损 {pnl:.2f}%")
                            continue

                    # 固定百分比止损
                    if self._stop_loss_pct > 0 and cp / entry - 1 < -self._stop_loss_pct:
                        sv = portfolio.sell_all(s, cp, date, reason='stop_loss')
                        if verbose:
                            name = _get_name(s)
                            pnl = portfolio.trades[-1].pnl_pct if portfolio.trades else 0
                            print(f"  ⛔止损 {name:>8} {s:>12}  卖出价 {cp:.2f}  亏损 {pnl:.2f}%")

            # ── 调仓 ──
            if date in rebalance_dates and date in signals.index:
                ranking = signals.loc[date].dropna().sort_values(ascending=False)
                picks = ranking.head(self._top_n).index.tolist()
                latest_picks = [(s, ranking[s]) for s in picks]

                if not picks:
                    # 无合格信号 → 空仓持现金
                    if verbose and portfolio.positions:
                        print(f"\n  {date.date()}  {'='*40}")
                        print(f"    无合格信号, 清仓持现金")
                    for s in list(portfolio.positions.keys()):
                        if s in prices.columns and pd.notna(prices.loc[date, s]):
                            cp = prices.loc[date, s]
                            sv = portfolio.sell_all(s, cp, date, reason='rebalance')
                            pnl = portfolio.trades[-1].pnl_pct if portfolio.trades else 0
                            if verbose:
                                name = _get_name(s)
                                print(f"    卖出 {name:>8} {s:>12}  价格 {cp:>8.2f}  收入 {sv:>8,.0f}  收益 {pnl:+.2f}%")

                elif set(portfolio.positions.keys()) == set(picks):
                    # 持仓与目标一致 → 无需交易(避免同股空转)
                    if verbose:
                        total_val = portfolio.total_value(prices_val.loc[date])
                        ret_since_start = (total_val / self._initial_cash - 1) * 100
                        print(f"\n  {date.date()}  {'='*40}")
                        print(f"    持仓不变, 跳过调仓  组合价值: {total_val:>10,.0f}  累计收益: {ret_since_start:>+6.2f}%")

                else:
                    target_weight = 1.0 / len(picks)

                    # 卖出所有持仓
                    sold = []
                    for s in list(portfolio.positions.keys()):
                        if s in prices.columns and pd.notna(prices.loc[date, s]):
                            cp = prices.loc[date, s]
                            sv = portfolio.sell_all(s, cp, date, reason='rebalance')
                            pnl = portfolio.trades[-1].pnl_pct if portfolio.trades else 0
                            sold.append((s, cp, sv, pnl))

                    # 买入新选股
                    bought = []
                    for s in picks:
                        if s in prices.columns and pd.notna(prices.loc[date, s]):
                            cp = prices.loc[date, s]
                            target_value = portfolio.cash * target_weight
                            shares = portfolio.buy(s, cp, target_value, date, reason='rebalance')
                            bought.append((s, cp, shares, target_value))

                    if verbose:
                        total_val = portfolio.total_value(prices_val.loc[date])
                        ret_since_start = (total_val / self._initial_cash - 1) * 100
                        print(f"\n  {date.date()}  {'='*40}")
                        for s, cp, sv, pp in sold:
                            sign = "+" if pp is not None and pp >= 0 else ""
                            pp_str = f"{sign}{pp:.2f}%" if pp is not None else "N/A"
                            name = _get_name(s)
                            print(f"    卖出 {name:>8} {s:>12}  价格 {cp:>8.2f}  收入 {sv:>8,.0f}  收益 {pp_str}")
                        print(f"    现金: {portfolio.cash:>10,.0f}")
                        for s, cp, shares, cost in bought:
                            name = _get_name(s)
                            print(f"    买入 {name:>8} {s:>12}  价格 {cp:>8.2f}  {shares:>6.0f}股  花费 {cost:>8,.0f}")
                        print(f"    组合价值: {total_val:>10,.0f}  累计收益: {ret_since_start:>+6.2f}%")

            # ── 每日价值 ──
            total = portfolio.total_value(prices_val.loc[date]) if date in prices_val.index else portfolio.cash
            daily_values.append(total)

        # ── 计算指标 ──
        portfolio_df = pd.DataFrame({'value': daily_values}, index=dates)
        ret_series = portfolio_df['value'].pct_change().dropna()
        total_ret = portfolio_df['value'].iloc[-1] / portfolio_df['value'].iloc[0] - 1

        metrics = {
            'start_date': dates[0].date(),
            'end_date': dates[-1].date(),
            'initial_cash': self._initial_cash,
            'final_value': portfolio_df['value'].iloc[-1],
            'total_return': total_ret * 100,
            'annual_return': ((1 + total_ret) ** (252 / max(len(ret_series), 1)) - 1) * 100,
            'max_drawdown': (portfolio_df['value'] / portfolio_df['value'].cummax() - 1).min() * 100,
            'sharpe': (ret_series.mean() / ret_series.std() * np.sqrt(252)) if ret_series.std() > 0 else 0,
            'trade_count': len(rebalance_dates),
        }

        return BacktestResult(
            daily_values=portfolio_df,
            metrics=metrics,
            latest_picks=latest_picks,
            signals=signals,
            trades=portfolio.trades,
            portfolio=portfolio,
        )


# 公用辅助
_name_cache = {}

def _get_name(stock: str) -> str:
    """快速获取股票简称（内部缓存）"""
    if stock not in _name_cache:
        try:
            from common import get_stock_name
            _name_cache[stock] = get_stock_name(stock) or stock.split('.')[0]
        except Exception:
            _name_cache[stock] = stock.split('.')[0]
    return _name_cache[stock]
