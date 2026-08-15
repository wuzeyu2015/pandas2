"""价值选股策略（基本面数据）"""
import pandas as pd
from strategy.base import Strategy
from factor.value import load_fundamentals, calc_pb_roe, calc_pb_div


class ValueStrategy(Strategy):
    def __init__(self, mode='pb_roe'):
        self._mode = mode

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def name(self) -> str:
        return '价值选股' if self._mode == 'pb_roe' else '破净高股息'

    @property
    def strategy_number(self) -> int:
        return 11

    def compute_signal(self, df: pd.DataFrame) -> pd.Series:
        stocks = df.index.get_level_values('stock').unique().tolist()
        prices = df['close'].unstack('stock')
        pb_dict, roe_dict, div_dict = load_fundamentals(
            stocks, prices, need_div=(self._mode == 'pb_div'))
        if self._mode == 'pb_div':
            return calc_pb_div(stocks, pb_dict, div_dict)
        return calc_pb_roe(stocks, pb_dict, roe_dict)
