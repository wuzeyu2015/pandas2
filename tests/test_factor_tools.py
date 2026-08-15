"""测试因子工具函数（zscore）"""
import numpy as np
import pandas as pd
import pytest
from factor.tools import zscore


class TestZscore:
    def test_normal_input(self):
        """正常输入：返回标准化后的 Series"""
        s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        result = zscore(s)
        assert isinstance(result, pd.Series)
        assert len(result) == 5
        # 中位数应为 3.0，标准化后中位数为 0
        assert abs(result.median()) < 1e-6

    def test_all_nan(self):
        """全 NaN 输入：应返回全 NaN"""
        s = pd.Series([np.nan, np.nan, np.nan])
        result = zscore(s)
        assert result.isna().all()

    def test_constant_column(self):
        """常数列（MAD=0）：分母为 1e-8，不抛异常"""
        s = pd.Series([5.0, 5.0, 5.0, 5.0])
        result = zscore(s)
        assert not result.isna().any()
        # 所有值应接近 0（clip 后除以 1e-8，但 clip 会把值 clip 到 median ± 0）
        assert all(abs(v) < 1e-5 for v in result)

    def test_extreme_outlier(self):
        """极端异常值应被截断到 median ± 3*MAD"""
        s = pd.Series([1.0, 1.0, 1.0, 1.0, 1000.0])
        result = zscore(s)
        # 异常值 1000 应被截断
        max_val = result.abs().max()
        assert max_val < 10, f"极端值未截断: {max_val}"

    def test_series_with_single_element(self):
        """单元素 Series"""
        s = pd.Series([42.0])
        result = zscore(s)
        assert result.iloc[0] == 0.0

    def test_output_type(self):
        """验证返回类型"""
        s = pd.Series([1.0, 2.0, 3.0])
        result = zscore(s)
        assert isinstance(result, pd.Series)
        assert result.dtype == float
