"""
个股回测策略 — CLI 入口

用法:
    python run.py              # 交互式菜单
    python run.py 1 600519     # 直接运行策略1 + 股票代码
"""

import sys


def print_menu():
    print("\n" + "=" * 60)
    print("个股回测策略工具箱")
    print("=" * 60)
    print()
    print("【择时策略】（单只个股买卖信号）")
    print("  1. 双均线交叉    (MA Cross)      — 金叉买入/死叉卖出")
    print("  2. 通道突破      (Breakout)      — 突破N日高点买入/跌破低点卖出")
    print("  3. MACD 策略     (MACD)          — MACD金叉/死叉")
    print("  4. 布林带        (Bollinger)     — 下轨买入/上轨卖出")
    print()
    print("【选股策略】（从沪深300选组合，每月调仓）")
    print("  5. 动量选股      (Momentum)      — 选过去涨幅最高的10只")
    print("  6. 低波动选股    (Low Vol)       — 选波动率最低的10只")
    print("  7. 多因子选股    (Multi-Factor)  — 动量+低波动+EP(估值)综合打分")
    print()
    print("  0. 退出")
    print("=" * 60)
    print()


def run_timing(strategy_num, code):
    """运行择时策略"""
    strategies = {
        1: ('ma_cross', 'MaCrossStrategy', {'fast': 10, 'slow': 30}),
        2: ('breakout', 'BreakoutStrategy', {'period': 20, 'exit_period': 10}),
        3: ('macd_strategy', 'MacdStrategy', {'fast': 12, 'slow': 26, 'signal': 9}),
        4: ('bollinger', 'BollingerStrategy', {'period': 20, 'devfactor': 2.0}),
    }
    if strategy_num not in strategies:
        print("无效策略编号")
        return

    mod_name, cls_name, params = strategies[strategy_num]
    mod = __import__(mod_name)
    cls = getattr(mod, cls_name)

    from common import run_backtest
    run_backtest(cls, code=code, start='20250218', end='20260225', **params)


def run_selector(strategy_num):
    """运行选股策略"""
    selectors = {
        5: ('selector_momentum', '动量选股 (Momentum)'),
        6: ('selector_lowvol', '低波动选股 (Low Vol)'),
        7: ('selector_multi', '多因子选股 (Multi-Factor)'),
    }
    if strategy_num not in selectors:
        print("无效策略编号")
        return

    mod_name, display = selectors[strategy_num]
    mod = __import__(mod_name.replace('.py', ''))
    print(f"\n运行 {display}...")
    mod.run()


def main():
    if len(sys.argv) >= 2:
        choice = int(sys.argv[1])
        if choice in [1, 2, 3, 4]:
            code = sys.argv[2] if len(sys.argv) >= 3 else '000300.SH'
            run_timing(choice, code)
        elif choice in [5, 6, 7]:
            run_selector(choice)
        return

    while True:
        print_menu()
        try:
            choice = int(input("请选择策略 (0-7): "))
        except (ValueError, EOFError):
            break

        if choice == 0:
            print("退出")
            break

        if choice in [1, 2, 3, 4]:
            code = input("请输入股票代码 (如 600519): ").strip() or '000300.SH'
            run_timing(choice, code)
        elif choice in [5, 6, 7]:
            run_selector(choice)
        else:
            print("无效选择")

        input("\n按 Enter 继续...")


if __name__ == '__main__':
    main()
