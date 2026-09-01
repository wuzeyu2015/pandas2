"""因子工具函数"""
import pandas as pd
import numpy as np


def zscore(s):
    """横截面标准化 (中位数-MAD)"""
    med = s.median()
    mad = (s - med).abs().median() * 1.4826
    return (s.clip(med - 3 * mad, med + 3 * mad) - med) / (mad + 1e-8)


def cross_zscore(df, col):
    """对 MultiIndex(date, stock) 的 df 按日期分组做横截面 zscore, 返回同索引 Series"""
    return df[col].groupby(level='date').transform(zscore)
