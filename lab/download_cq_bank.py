import akshare as ak
import pandas as pd

# 重庆银行 601963
symbol = "601963"

# 取全部历史日线（前复权）
df = ak.stock_zh_a_daily(
    symbol="sh601963",
    start_date="20260101",
    end_date="20261231",
    adjust="qfq"
)

# 保留需要的列
df = df[["date", "open", "high", "low", "close", "volume"]]

# 保存为 CSV
df.to_csv("lab/cq_bank_data.csv", index=False, encoding="utf-8-sig")

print("✅ cq_bank_data.csv 已生成")
print(f"共 {len(df)} 条记录")
print(df.head())