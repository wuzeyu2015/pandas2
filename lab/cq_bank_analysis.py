import pandas as pd
import numpy as np

# ========== 1. 读数据 ==========
df = pd.read_csv("lab/cq_bank_data.csv")
df['date'] = pd.to_datetime(df['date'])
df = df.sort_values('date').reset_index(drop=True)

close = df['close'].astype(float)
high = df['high'].astype(float)
low = df['low'].astype(float)
volume = df['volume'].astype(float)

# ========== 2. 技术指标 ==========
# RSI
def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

df['RSI'] = calc_rsi(close)

# 均线
df['MA20'] = close.rolling(20).mean()
df['MA60'] = close.rolling(60).mean()

# 乖离率
df['Bias'] = (close - df['MA20']) / df['MA20'] * 100

# 回撤（60日）
df['Drawdown'] = (close - close.rolling(60).max()) / close.rolling(60).max() * 100

# ========== 3. 资金流向因子 ==========
# CMF
mf_multiplier = ((close - low) - (high - close)) / (high - low)
mf_volume = mf_multiplier * volume
df['CMF'] = mf_volume.rolling(20).sum() / volume.rolling(20).sum()

# OBV
obv = [0]
for i in range(1, len(close)):
    if close[i] > close[i-1]:
        obv.append(obv[-1] + volume[i])
    elif close[i] < close[i-1]:
        obv.append(obv[-1] - volume[i])
    else:
        obv.append(obv[-1])
df['OBV'] = obv

# OBV 底背离检测（价格新低，OBV未新低）
df['Price_Low_20'] = close.rolling(20).min()
df['OBV_Low_20'] = df['OBV'].rolling(20).min()
df['OBV_Divergence'] = (close == df['Price_Low_20']) & (df['OBV'] > df['OBV_Low_20'].shift(1))

# VWAP
df['VWAP'] = (close * volume).rolling(20).sum() / volume.rolling(20).sum()
df['VWAP_Dev'] = (close - df['VWAP']) / df['VWAP'] * 100

# ========== 4. 超跌得分（0–15）==========
def calc_score(row):
    s = 0
    if row['RSI'] < 30:
        s += 3
    if row['Bias'] < -8:
        s += 3
    if row['Drawdown'] < -15:
        s += 3
    if row['CMF'] < -0.05:
        s += 3
    if row['OBV_Divergence']:
        s += 3
    return s

df['Score'] = df.apply(calc_score, axis=1)

# ========== 5. 输出最新信号 ==========
latest = df.iloc[-1]

print("\n====== 重庆银行 最新信号 ======")
print(f"日期：{latest['date'].strftime('%Y-%m-%d')}")
print(f"收盘价：{latest['close']:.2f}")
print(f"RSI：{latest['RSI']:.2f}")
print(f"乖离率：{latest['Bias']:.2f}%")
print(f"回撤：{latest['Drawdown']:.2f}%")
print(f"CMF：{latest['CMF']:.4f}")
print(f"VWAP折价：{latest['VWAP_Dev']:.2f}%")
print(f"OBV底背离：{'是' if latest['OBV_Divergence'] else '否'}")
print(f"超跌得分：{int(latest['Score'])} / 15")

if latest['Score'] >= 12:
    print("\n🔴 信号：强烈超跌，重点关注")
elif latest['Score'] >= 10:
    print("\n🟡 信号：超跌确认，等待资金回流")
else:
    print("\n🟢 信号：未达超跌阈值")

# ========== 6. 给画图用的数据 ==========
df.to_csv("lab/cq_bank_indicators.csv", index=False)
print("\n✅ 指标已保存到 cq_bank_indicators.csv")