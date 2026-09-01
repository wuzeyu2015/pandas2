"""
因子生产工厂：批量计算所有时间序列因子列

用法:
    from factor.factory import compute_factors
    df = compute_factors(df)  # 追加 19 个原始指标因子列(合成打分在各 strategy 里自算)

输出文件：
    data/stocks_with_factors.pkl (由 data/process.sync_factors 调用)
"""
import time
import numpy as np
import pandas as pd

FACTOR_FILE = 'data/stocks_with_factors.pkl'


# ─── 辅助函数 ─────────────────────────────────────

def _calc_rsi(close, period=14):
    """计算 RSI (date × stock 2D DataFrame)"""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    
    # Wilder 平滑：第一个值是简单平均，之后是递归
    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()
    
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def _calc_atr(high, low, close, period=14):
    """计算 ATR (date × stock 2D DataFrame)"""
    prev_close = close.shift(1)
    hl = high - low
    hc = (high - prev_close).abs()
    lc = (low - prev_close).abs()
    tr_arr = np.maximum(hl.to_numpy(), np.maximum(hc.to_numpy(), lc.to_numpy()))
    tr = pd.DataFrame(tr_arr, index=hl.index, columns=hl.columns)
    return tr.rolling(period).mean()


def _assign(df, df_2d, name):
    """将 2D (date × stock) 结果堆叠为 MultiIndex 列"""
    df[name] = df_2d.stack()


# ─── 主函数 ───────────────────────────────────────

def compute_factors(df):
    """
    计算时间序列因子列，追加到 DataFrame 并返回

    Parameters
    ----------
    df : pd.DataFrame
        MultiIndex(date, stock)，含 open/high/low/close/volume

    Returns
    -------
    pd.DataFrame
        追加了因子列的 DataFrame（直接修改原 df 并返回）
    """
    if df.empty:
        return df

    t0 = time.time()

    # 展开为 2D (date × stock) 用于向量化计算
    close = df['close'].unstack('stock')
    high = df['high'].unstack('stock')
    low = df['low'].unstack('stock')
    volume = df['volume'].unstack('stock')

    # 日收益率（被 momentum 和 lowvol 共用）
    ret_1d = close.pct_change()

    # ========== 动量 ==========
    for w in [5, 20, 60]:
        _assign(df, close.pct_change(w), f'momentum_{w}')

    # ========== 低波动 ==========
    for w in [20, 60]:
        _assign(df, -ret_1d.rolling(w).std(), f'lowvol_{w}')

    # ========== 均线 ==========
    for w in [5, 10, 20, 60]:
        _assign(df, close.rolling(w).mean(), f'ma_{w}')

    # ========== 乖离率 ==========
    ma_20 = close.rolling(20).mean()
    ma_60 = close.rolling(60).mean()
    _assign(df, (close - ma_20) / ma_20, 'bias_20')
    _assign(df, (close - ma_60) / ma_60, 'bias_60')

    # ========== RSI ==========
    _assign(df, _calc_rsi(close, 6), 'rsi_6')
    _assign(df, _calc_rsi(close, 14), 'rsi_14')

    # ========== 回撤 ==========
    _assign(df, (close.rolling(20).max() - close) / close.rolling(20).max(), 'dd_20')
    _assign(df, (close.rolling(60).max() - close) / close.rolling(60).max(), 'dd_60')

    # ========== 布林带 Z 值 ==========
    std_20 = close.rolling(20).std()
    _assign(df, (close - ma_20) / std_20, 'bb_z_20')

    # ========== ATR ==========
    _assign(df, _calc_atr(high, low, close, 14), 'atr_14')

    # ========== 均量 ==========
    for w in [5, 20]:
        _assign(df, volume.rolling(w).mean(), f'volume_ma_{w}')

    elapsed = time.time() - t0
    print(f"  因子列计算完成: {elapsed:.1f}s ({len(df):,} 行, {len(df.columns)} 列)")
    return df
