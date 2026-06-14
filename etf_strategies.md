# 左侧策略汇总

## 数据源能力

**valuation 表（全部可用）：**
- `pe_ratio` → EP = 1/PE
- `pb_ratio` → BP = 1/PB
- `pcf_ratio` → CP = 1/PCF
- `dividend_ratio` → 股息率
- `ps_ratio` → PS

**indicator 表（部分可用）：**
- `roe` → 净资产收益率
- `roa` → 总资产收益率
- `eps` → 每股收益
- `net_profit_margin` → 净利润率

## 左侧策略矩阵

| # | 策略 | 因子组合 | 风格 | 持仓周期 | 数据依赖 | 状态 |
|---|------|---------|------|---------|---------|------|
| A | 情绪超跌 | 乖离率/RSI/回撤 | 极端左侧 | 3~10天 | OHLCV ✅ | 未实现 |
| B | 均值回归 | 布林带/Z-score | 统计左侧 | 1~4周 | OHLCV ✅ | 未实现 |
| C | 短期反转 | -动量(5~20日) | 技术左侧 | 1周~1月 | OHLCV ✅ | 取反动量即可 |
| D | 破净+高股息 | BP + 股息率 | 防御价值 | 3~12月 | valuation ✅ | 未实现 |
| E | PB-ROE | BP + ROE | 价值质量 | 3~12月 | valuation + indicator ✅ | 未实现 |
| F | 估值三因子 | EP + BP + CP | 纯价值 | 月频 | valuation ✅(缺CP) | 未实现 |

## 各策略因子说明

### A. 超跌反弹
**技术面因子（纯 OHLCV，数据已有）：**
```
1. 乖离率 = (close - MA20) / MA20          # 偏离均线程度
2. 区间最大回撤 = (high_N - close) / high_N  # 从高点回落幅度
3. RSI = 平均涨幅 / (平均涨幅+平均跌幅)      # 超卖判断
4. 成交量萎缩 = volume / MA5_volume          # 卖压衰竭
```
**选股：** 乖离率 < -8% 且 RSI < 30 且 回撤 > 20%，按回撤幅度排序

### B. 均值回归
**统计因子（纯 OHLCV，数据已有）：**
```
1. Z-score = (close - MA20) / std20           # 统计偏离度
2. 布林格带宽 = (upper - lower) / MA20        # 波动幅度
```
**选股：** Z-score < -2，按 Z-score 排序（越负越好）

### C. 短期反转
**就是动量取负（OHLCV，数据已有）：**
```
factor = -ret.rolling(5).mean()  # 过去5日涨幅取负
```
**选股：** 跌得最多的排最前，直接取反动量因子即可

### D. 破净+高股息
**基本面因子（valuation 表可用）：**
```python
q = query(
    valuation.code,
    valuation.pb_ratio,        # → BP = 1/PB
    valuation.dividend_ratio   # → 股息率
)
```
**选股条件：** PB < 1 且 股息率 > 3%，按 BP_zscore + 股息率_zscore 排序

### E. PB-ROE
**估值+质量（valuation + indicator 表）：**
```python
q1 = query(valuation.code, valuation.pb_ratio)           # → BP
q2 = query(indicator.code, indicator.roe)                 # → ROE
```
**合成：** `分数 = BP_zscore × 0.4 + ROE_zscore × 0.6`（ROE权重更高，质量优先）

### F. 估值三因子
**纯估值（valuation 表，CP需要pcf_ratio）：**
```python
q = query(
    valuation.code,
    valuation.pe_ratio,         # → EP
    valuation.pb_ratio,         # → BP
    valuation.pcf_ratio,        # → CP（可选，数据质量一般）
)
```
**过滤：** PE > 0（剔除亏损股），PCF 在合理范围
**合成：** `分数 = EP_zscore + BP_zscore + CP_zscore`

## 与现有右侧策略对应关系

| # | 简称 | 方向 | 文件 | 状态 |
|---|------|------|------|------|
| 5 | momentum | 右侧 | selector_momentum.py | ✅ 已有 |
| 6 | lowvol | 中性防御 | selector_lowvol.py | ✅ 已有 |
| 7 | multi(mom+vol+EP) | 混合 | selector_multi.py | ✅ 已有 |
| A | 超跌反弹 | 左侧 | - | ❌ |
| B | 均值回归 | 左侧 | - | ❌（部分同A） |
| C | 反转因子 | 左侧 | - | 🔧 取反动量即可 |
| D | 破净高股息 | 左侧防御 | - | ❌ |
| E | PB-ROE | 左侧价值 | - | ❌ |
| F | EP+BP+CP | 纯估值 | selector_multi.py | 🔧 加PB/PCF列即可 |

## 推荐实现优先级

如果做 selector，建议按这个顺序：

1. **EP + BP 加入多因子** — 改动最小（现有 selector_multi.py 加一列 PB 查询），变成四因子
2. **PB-ROE** — 独立 selector，逻辑清晰，防守性强，适合作为 main 策略
3. **破净高股息** — 最简单的基础策略，纯基本面过滤
4. **超跌反弹 + 均值回归** — 需要写新的技术指标逻辑，但数据全有

## 数据获取示例

```python
# 一次性拿全估指数据
q = jqdatasdk.query(
    valuation.code,
    valuation.pe_ratio,
    valuation.pb_ratio,
    valuation.pcf_ratio,
    valuation.dividend_ratio
).filter(valuation.code.in_(stocks))
df_val = jqdatasdk.get_fundamentals(q)

# ROE 单独拿
q2 = jqdatasdk.query(
    indicator.code,
    indicator.roe
).filter(indicator.code.in_(stocks))
df_ind = jqdatasdk.get_fundamentals(q2)
```
