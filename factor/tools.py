"""因子工具函数"""
import pandas as pd
import numpy as np


def zscore(s):
    """横截面标准化 (中位数-MAD)"""
    med = s.median()
    mad = (s - med).abs().median() * 1.4826
    return (s.clip(med - 3 * mad, med + 3 * mad) - med) / (mad + 1e-8)
