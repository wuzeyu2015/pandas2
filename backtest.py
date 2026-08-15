"""
选股策略回测引擎 — 委托给 core.BacktestRunner

每个策略变成一行配置，策略逻辑在 strategy/ 中维护。
"""
import sys
from core.backtest_runner import BacktestRunner

# 策略回测配置: (strategy_num, max_stocks, 颜色, stop_loss_pct, stop_loss_atr)
BACKTEST_CONF = {
    'momentum':        (5,  300, 'blue',      0,     None),
    'lowvol':          (6,  300, 'green',     0,     None),
    'multi':           (7,  300, 'purple',    0,     None),
    'reversal':        (8,  300, 'orange',    0,     None),
    'oversold':        (9,  500, 'red',       0.10,  0),
    'meanrevert':      (10, 500, 'brown',     0,     None),
    'value':           (11, 500, 'darkgreen', 0,     None),
    'trend_pullback':  (12, 500, 'cyan',      0,     None),
}

STRATEGY_NAMES = {
    'momentum':       '动量选股 (Momentum)',
    'lowvol':         '低波动选股 (Low Volatility)',
    'multi':          '多因子选股 (Momentum + LowVol)',
    'reversal':       '短期反转 (Reversal)',
    'oversold':       '超跌反弹 (Oversold)',
    'meanrevert':     '均值回归 (Mean Revert)',
    'value':          '价值选股 (Value)',
    'trend_pullback': '趋势回调 (Trend Pullback)',
}

IMG_NAMES = {
    'momentum':       'backtest_momentum.png',
    'lowvol':         'backtest_lowvol.png',
    'multi':          'backtest_multi.png',
    'reversal':       'backtest_reversal.png',
    'oversold':       'backtest_oversold.png',
    'meanrevert':     'backtest_meanrevert.png',
    'value':          'backtest_value.png',
    'trend_pullback': 'backtest_trend_pullback.png',
}


def _run_backtest(name):
    """按名称执行回测"""
    if name not in BACKTEST_CONF:
        print(f"未知策略: {name}")
        return
    num, max_stocks, color, sl_pct, sl_atr = BACKTEST_CONF[name]
    print(f"{STRATEGY_NAMES[name]}")
    print("=" * 60)
    runner = BacktestRunner(
        strategy_num=num, top_n=1, max_stocks=max_stocks,
        stop_loss_pct=sl_pct, stop_loss_atr=sl_atr,
    )
    runner.run(img_file=IMG_NAMES[name], name=STRATEGY_NAMES[name], color=color)


def run_momentum():       _run_backtest('momentum')
def run_lowvol():         _run_backtest('lowvol')
def run_multi():          _run_backtest('multi')
def run_reversal():       _run_backtest('reversal')
def run_oversold():       _run_backtest('oversold')
def run_meanrevert():     _run_backtest('meanrevert')
def run_value():          _run_backtest('value')
def run_trend_pullback(): _run_backtest('trend_pullback')


if __name__ == '__main__':
    name = sys.argv[1] if len(sys.argv) > 1 else 'multi'
    runners = {
        'momentum': run_momentum, 'lowvol': run_lowvol, 'multi': run_multi,
        'reversal': run_reversal, 'oversold': run_oversold,
        'meanrevert': run_meanrevert, 'value': run_value, 'trend_pullback': run_trend_pullback,
        '5': run_momentum, '6': run_lowvol, '7': run_multi,
        '8': run_reversal, '9': run_oversold, '10': run_meanrevert, '11': run_value,
        '12': run_trend_pullback,
    }
    fn = runners.get(name)
    if fn:
        fn()
    else:
        print(f"用法: python backtest.py [momentum|lowvol|multi|...|5|6|7|8|9|10|11|12]")
