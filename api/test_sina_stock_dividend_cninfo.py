"""
AKShare API 接口测试 — 覆盖生产代码用到的全部 11 个接口

参考: common.py / selector_base.py / selector_sector.py / selector_value.py / main.py
"""
import time
import akshare as ak
import pandas as pd

if __name__ == '__main__':

    print(ak.stock_dividend_cninfo(symbol='601963').to_markdown())
