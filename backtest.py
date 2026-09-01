"""
选股策略回测入口 — 委托给 core.BacktestRunner

策略回测参数（股票池大小/止损）由各 Strategy.backtest_defaults() 提供，
此处只保留展示配置（名称/图表文件/颜色）。
"""
import sys
from strategy.registry import get_strategy
from core.backtest_runner import BacktestRunner

# 展示配置: 策略编号 → (显示名称, 图表文件, 曲线颜色)
PRESENTATION = {
    5:  ('动量选股 (Momentum)', 'backtest_momentum.png', 'blue'),
    6:  ('低波动选股 (Low Volatility)', 'backtest_lowvol.png', 'green'),
    7:  ('多因子选股 (Momentum + LowVol)', 'backtest_multi.png', 'purple'),
    8:  ('短期反转 (Reversal)', 'backtest_reversal.png', 'orange'),
    9:  ('超跌反弹 (Oversold)', 'backtest_oversold.png', 'red'),
    10: ('均值回归 (Mean Revert)', 'backtest_meanrevert.png', 'brown'),
    11: ('价值选股 (Value)', 'backtest_value.png', 'darkgreen'),
    12: ('趋势回调 (Trend Pullback)', 'backtest_trend_pullback.png', 'cyan'),
}


def run(strategy_num, index_code=None):
    """按策略编号执行回测, 可指定选股范围 (默认全A)"""
    num = int(strategy_num)
    if num not in PRESENTATION:
        print(f"无效策略编号: {strategy_num}")
        return

    strategy = get_strategy(num)
    name, img, color = PRESENTATION[num]
    defaults = strategy.backtest_defaults()
    defaults.pop('max_stocks', None)   # 已单独指定, 避免与 max_stocks=None 冲突

    print(f"{name}")
    print("=" * 60)
    runner = BacktestRunner(strategy_num=num, top_n=1, max_stocks=None, **defaults)
    runner.run(img_file=img, name=name, color=color, index_code=index_code)


if __name__ == '__main__':
    name = sys.argv[1] if len(sys.argv) > 1 else '5'
    run(name)
