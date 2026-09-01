"""报告输出 — 回测报告 / 最新选股结果"""
from common import get_stock_name


class Reporter:
    """回测与选股结果的格式化输出"""

    @staticmethod
    def print_selector_report(name: str, metrics: dict):
        """打印回测报告"""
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

    @staticmethod
    def print_latest_picks(picks: list, prices, name: str):
        """打印最新一期选股结果"""
        if not picks:
            return
        last_dt = prices.index[-1]
        last_str = last_dt.date() if hasattr(last_dt, 'date') else str(last_dt)[:10]
        print(f"\n▶ {name} — 最新持仓 ({last_str}):")
        print(f"{'排名':>4} {'代码':>12} {'名称':>10} {'收盘价':>8} {'信号值':>10}")
        print("-" * 50)
        for i, (stock, score) in enumerate(picks, 1):
            name_str = get_stock_name(stock)
            close = prices[stock].iloc[-1] if stock in prices.columns else 0
            print(f"{i:>4} {stock:>12} {name_str:>10} {close:>8.2f} {score:>10.4f}")
        print()
