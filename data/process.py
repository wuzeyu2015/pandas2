"""
数据二次处理入口：调用 factor.factory 计算因子列，生成 stocks_with_factors.pkl

用法:
    python main.py sync factors
"""
import os
import pandas as pd
from factor.factory import compute_factors, FACTOR_FILE


def sync_factors():
    """
    由 python main.py sync factors 调用
    读 stocks.pkl → 算因子列 → 存 stocks_with_factors.pkl
    """
    if not os.path.exists('data/stocks.pkl'):
        print("  stocks.pkl 不存在，请先运行 python main.py sync")
        return

    print("  读 stocks.pkl ...")
    df = pd.read_pickle('data/stocks.pkl')
    print(f"  原始数据: {len(df):,} 行, {df.index.get_level_values('stock').nunique()} 只股票, "
          f"{df.index.get_level_values('date').nunique()} 个交易日")

    df = compute_factors(df)

    pd.to_pickle(df, FACTOR_FILE)
    print(f"  ✅ 已保存 {FACTOR_FILE}")


if __name__ == '__main__':
    sync_factors()
