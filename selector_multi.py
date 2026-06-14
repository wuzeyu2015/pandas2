"""
多因子选股 — 动量 + 低波动 + EP(1/PE) 综合打分

因子:
  - momentum: 过去 20 日收益率 (趋势)
  - lowvol:   过去 20 日波动率取负 (低波动异象)
  - ep:       1/PE (估值，越便宜分越高)

用法:
    from selector_multi import select
    select()   # 输出当前 Top 10
"""

from selector_base import *

VALUATION = jqdatasdk.valuation


def fetch_pe_latest(stocks):
    """获取最新 PE 数据"""
    q = jqdatasdk.query(VALUATION.code, VALUATION.pe_ratio).filter(VALUATION.code.in_(stocks))
    df = jqdatasdk.get_fundamentals(q)
    if df.empty:
        return {}
    return dict(zip(df['code'], df['pe_ratio']))


def select(top_n=10, index_code='hs300'):
    """纯选股：获取最新数据，算多因子，输出当前 Top 10"""
    print("多因子选股 (Momentum + LowVol + EP)")
    print("=" * 60)

    df = fetch_universe(index_code=index_code, max_stocks=300)
    all_stocks = df.index.get_level_values('stock').unique().tolist()

    close = df['close'].unstack('stock')
    ret = close.pct_change()

    # 动量 + 低波动 (取最新一天的)
    mom = ret.rolling(20).mean().iloc[-1].rename('mom')
    vol = (-ret.rolling(20).std()).iloc[-1].rename('vol')

    # EP
    pe_dict = fetch_pe_latest(all_stocks)
    ep = pd.Series({s: 1.0 / pe_dict[s] for s in pe_dict if pd.notna(pe_dict[s]) and pe_dict[s] > 0}, name='ep')

    # 合成
    factors = pd.DataFrame({'mom': mom, 'vol': vol}).join(ep, how='inner').dropna()
    if factors.empty:
        print("无有效数据")
        return []

    for col in factors.columns:
        factors[col] = zscore(factors[col])
    factors['score'] = factors.mean(axis=1)
    factors = factors.sort_values('score', ascending=False)

    picks = [(s, factors.loc[s, 'score']) for s in factors.head(top_n).index]
    prices = df['close'].unstack('stock')
    print_latest_picks(picks, prices, "多因子选股")

    return picks


if __name__ == '__main__':
    select()
