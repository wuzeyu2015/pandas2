"""回测编排：取数据 → 引擎跑 → 报告 → 绘图"""
import os
from typing import Optional
from strategy.base import Strategy
from strategy.registry import get_strategy
from core.engine import BacktestEngine, BacktestResult
from core.data import data_feed
from core.report import Reporter


class BacktestRunner:
    """一键回测：取数据 + 跑引擎 + 打印报告 + 绘图"""

    def __init__(self, strategy_num: int, top_n: int = 1,
                 max_stocks: Optional[int] = None,
                 stop_loss_pct: float = 0.0,
                 stop_loss_atr: Optional[float] = None):
        self._strategy = get_strategy(strategy_num)
        self._engine = BacktestEngine(
            strategy=self._strategy,
            top_n=top_n,
            stop_loss_pct=stop_loss_pct,
            stop_loss_atr=stop_loss_atr,
        )
        self._max_stocks = max_stocks

    @property
    def strategy(self) -> Strategy:
        return self._strategy

    def run(self, img_file: str, name: str, color: str = 'blue',
            verbose: bool = True, index_code: Optional[str] = None) -> BacktestResult:
        """执行完整回测流程"""
        df = data_feed.fetch_universe(index_code=index_code, max_stocks=self._max_stocks)
        result = self._engine.run(df, verbose=verbose)

        Reporter.print_selector_report(name, result.metrics)
        prices = df['close'].unstack('stock')
        if result.latest_picks:
            Reporter.print_latest_picks(result.latest_picks, prices, name)
        else:
            print(f"\n▶ {name} — 最新持仓: 空仓 (无合格信号, 持现金)")
        _plot_equity_curve(result.daily_values, name, img_file, color)
        return result


def _plot_equity_curve(portfolio, title, savepath, color='blue'):
    """绘制收益曲线"""
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    os.makedirs('output/png', exist_ok=True)
    fig, ax = plt.subplots(figsize=(14, 6))
    ax.plot(portfolio.index, portfolio['value'], label='组合净值', linewidth=1.5, color=color)
    ax.fill_between(portfolio.index, 1_000_000, portfolio['value'], alpha=0.15, color=color)
    ax.set_title(title)
    ax.set_xlabel('日期')
    ax.set_ylabel('组合价值 (元)')
    ax.legend()
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
    plt.tight_layout()
    plt.savefig(savepath, dpi=150)
    print(f"图表保存: {savepath}")
    plt.close()
