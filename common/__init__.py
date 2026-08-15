"""Common 包 — 统一 re-export（原 common.py）

from common import * 保持可用。
"""
import warnings
warnings.filterwarnings("ignore")

# 字体（副作用：设置 matplotlib rcParams）
from common.fonts import *

# 代码转换
from common.codes import _to_jqcode, _to_akcode

# 名称查询
from common.names import get_stock_name, _NAME_CACHE, _NAME_CACHE_TRIED

# 工具
from common.utils import _SILENT, silence, yesterday

# 数据 API
from common.data_api import GetStockDatApi, get_universe_stocks, fetch_multi_stock

# 外部配置（通过 common 暴露给旧代码）
from config import UNIVERSE_MAP, resolve_universe, print_universe_menu

# 常用库（旧代码 from common import * 期望有这些）
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
