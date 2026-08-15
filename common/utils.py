"""Common 包 — 工具函数"""
from datetime import datetime, timedelta

_SILENT = False


def silence(flag=True):
    """设置静默模式（选股批量拉数据时用）"""
    global _SILENT
    _SILENT = flag


def yesterday():
    """返回昨天的日期字符串 YYYYMMDD"""
    return (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')
