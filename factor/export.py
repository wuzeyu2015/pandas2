"""
导出 stocks_with_factors.pkl 中指定股票的因子数据

用法:
    python -m factor.export 600519                    # 全部数据
    python -m factor.export 600519 --start 20250101   # 指定开始日期
    python -m factor.export 600519 --end 20250701     # 指定结束日期
    python -m factor.export 600519 --days 60          # 最近 60 天
    python -m factor.export 600519 --output data.csv  # 保存到文件
"""
import argparse
import sys
import pandas as pd
from pathlib import Path

# 确保能找到项目根目录的模块
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FACTOR_FILE = 'data/stocks_with_factors.pkl'


def load_data(code):
    """读取指定股票的因子数据"""
    df = pd.read_pickle(FACTOR_FILE)
    stocks = df.index.get_level_values('stock').unique()

    # 匹配股票代码（支持多种格式）
    match = [s for s in stocks if s.startswith(code) or s.split('.')[0] == code]
    if not match:
        print(f"❌ 未找到代码 {code}")
        return None

    stock = match[0]
    sub = df[df.index.get_level_values('stock') == stock].copy()
    sub = sub.droplevel('stock')
    sub.index.name = 'date'
    return sub, stock


def export(code, start=None, end=None, days=None, output=None):
    """导出因子数据"""
    result = load_data(code)
    if result is None:
        return
    sub, stock = result

    # 日期过滤
    if start:
        sub = sub[sub.index >= pd.Timestamp(start)]
    if end:
        sub = sub[sub.index <= pd.Timestamp(end)]
    if days:
        sub = sub[sub.index >= sub.index[-1] - pd.Timedelta(days=days)]

    if sub.empty:
        print("❌ 无数据")
        return

    from common import get_stock_name
    name = get_stock_name(stock)
    print(f"\n{'='*70}")
    print(f"{name} ({stock})  因子数据")
    print(f"{'='*70}")
    print(f"交易日: {sub.index.min().date()} ~ {sub.index.max().date()}  ({len(sub)} 天)")
    print(f"因子列: {len(sub.columns)} 个")
    print()

    # 打印表头
    cols = sub.columns.tolist()
    n_display = len(cols)  # 全部显示
    header = f"{'日期':>12}"
    for c in cols[:n_display]:
        header += f" {c:>12}"
    print(header)
    print("-" * len(header))

    # 打印数据（最多显示 100 行，否则提示）
    max_rows = 100
    for i, (dt, row) in enumerate(sub.iterrows()):
        if i >= max_rows:
            print(f"  ... 还有 {len(sub) - max_rows} 行，使用 --output 导出完整数据")
            break
        line = f"{dt.strftime('%Y-%m-%d'):>12}"
        for c in cols[:n_display]:
            v = row[c]
            if pd.isna(v):
                line += f" {'NaN':>12}"
            else:
                line += f" {v:>12.4f}"
        print(line)

    # 显示所有因子列名
    print(f"\n全部 {len(cols)} 个因子列:")
    for i in range(0, len(cols), 6):
        print("  " + "  ".join(f"{c:>16}" for c in cols[i:i+6]))

    # 保存到文件
    if output:
        sub.to_csv(output)
        print(f"\n✅ 已保存到 {output}")


def main():
    parser = argparse.ArgumentParser(description='导出因子数据')
    parser.add_argument('code', help='股票代码，如 600519')
    parser.add_argument('--start', help='开始日期，如 20250101')
    parser.add_argument('--end', help='结束日期，如 20250701')
    parser.add_argument('--days', type=int, help='最近 N 天')
    parser.add_argument('--output', '-o', help='输出文件路径 (.csv)')
    args = parser.parse_args()

    export(code=args.code, start=args.start, end=args.end,
           days=args.days, output=args.output)


if __name__ == '__main__':
    main()
