import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap
import numpy as np

plt.rcParams['font.sans-serif'] = ['WenQuanYi Zen Hei']
plt.rcParams['axes.unicode_minus'] = False

# ========== 1. 读数据 ==========
df = pd.read_csv("lab/cq_bank_indicators.csv")
df['date'] = pd.to_datetime(df['date'])

# ========== 2. 深色主题样式 ==========
BG_COLOR = '#0d1117'       # 深黑蓝背景
PANEL_BG  = '#161b22'     # 面板背景
GRID_COLOR = '#21262d'    # 网格线
TEXT_COLOR = '#c9d1d9'    # 主文字
SUB_TEXT   = '#8b949e'    # 次要文字
GREEN = '#3fb950'         # 涨/正
RED   = '#f85149'         # 跌/负
ORANGE = '#d29922'        # 警示
BLUE   = '#58a6ff'        # 主色
PURPLE = '#bc8cff'        # 辅助色

fig, axes = plt.subplots(5, 1, figsize=(16, 13), sharex=True,
                         gridspec_kw={'height_ratios': [3, 1, 1, 1, 1]})
fig.patch.set_facecolor(BG_COLOR)

# --- 图1：K线 + 均线 + VWAP ---
ax1 = axes[0]
ax1.set_facecolor(PANEL_BG)

# 用收盘价+开盘价画"类K线"效果（红涨绿跌）
for i in range(len(df)):
    color = GREEN if df['close'].iloc[i] >= df['open'].iloc[i] else RED
    # 影线
    ax1.plot([df['date'].iloc[i], df['date'].iloc[i]],
             [df['low'].iloc[i], df['high'].iloc[i]],
             color=color, linewidth=0.8)
    # 实体
    body_low = min(df['open'].iloc[i], df['close'].iloc[i])
    body_high = max(df['open'].iloc[i], df['close'].iloc[i])
    body_height = max(body_high - body_low, 0.02)
    ax1.add_patch(mpatches.Rectangle(
        (mdates.date2num(df['date'].iloc[i]) - 0.3, body_low),
        0.6, body_height,
        facecolor=color, edgecolor=color, linewidth=0.5))

# 均线
ax1.plot(df['date'], df['MA20'], label='MA20', color=BLUE, linewidth=1.8, linestyle='--')
ax1.plot(df['date'], df['MA60'], label='MA60', color=PURPLE, linewidth=1.8, linestyle='--')
ax1.plot(df['date'], df['VWAP'], label='VWAP(20)', color=ORANGE, linewidth=1.5, linestyle=':')

ax1.set_ylabel('价格', color=TEXT_COLOR, fontsize=11)
ax1.set_title('重庆银行 · 超跌+资金流向分析', color=TEXT_COLOR, fontsize=14, fontweight='bold')
ax1.legend(loc='upper left', facecolor=PANEL_BG, edgecolor=GRID_COLOR, labelcolor=TEXT_COLOR)
ax1.tick_params(colors=TEXT_COLOR)
ax1.grid(True, color=GRID_COLOR, alpha=0.6)
for spine in ax1.spines.values():
    spine.set_color(GRID_COLOR)

# --- 图2：成交量 ---
ax2 = axes[1]
ax2.set_facecolor(PANEL_BG)
for i in range(len(df)):
    color = GREEN if df['close'].iloc[i] >= df['open'].iloc[i] else RED
    ax2.bar(df['date'].iloc[i], df['volume'].iloc[i] / 1e6,
            color=color, alpha=0.7, width=0.6)
# 均量线
vol_ma = df['volume'].rolling(20).mean()
ax2.plot(df['date'], vol_ma / 1e6, color=ORANGE, linewidth=1.2, label='MA20')
ax2.set_ylabel('成交量(百万)', color=TEXT_COLOR, fontsize=10)
ax2.legend(loc='upper left', facecolor=PANEL_BG, edgecolor=GRID_COLOR, labelcolor=TEXT_COLOR, fontsize=9)
ax2.tick_params(colors=TEXT_COLOR)
ax2.grid(True, color=GRID_COLOR, alpha=0.6)
for spine in ax2.spines.values():
    spine.set_color(GRID_COLOR)

# --- 图3：RSI ---
ax3 = axes[2]
ax3.set_facecolor(PANEL_BG)
ax3.plot(df['date'], df['RSI'], label='RSI(14)', color=ORANGE, linewidth=1.8)
ax3.axhline(30, color=GREEN, linestyle='--', alpha=0.6, label='超卖线 30')
ax3.axhline(70, color=RED, linestyle='--', alpha=0.6, label='超买线 70')
ax3.fill_between(df['date'], 30, 70, color='gray', alpha=0.08)
ax3.set_ylabel('RSI', color=TEXT_COLOR, fontsize=11)
ax3.legend(loc='upper left', facecolor=PANEL_BG, edgecolor=GRID_COLOR, labelcolor=TEXT_COLOR)
ax3.tick_params(colors=TEXT_COLOR)
ax3.grid(True, color=GRID_COLOR, alpha=0.6)
for spine in ax3.spines.values():
    spine.set_color(GRID_COLOR)

# --- 图4：CMF + OBV ---
ax4 = axes[3]
ax4.set_facecolor(PANEL_BG)
ax4.plot(df['date'], df['CMF'], label='CMF(20)', color=PURPLE, linewidth=1.8)
ax4.axhline(0, color=GRID_COLOR, linestyle='-', alpha=0.8)
ax4.axhline(-0.15, color=RED, linestyle='--', alpha=0.5, label='恐慌线 -0.15')
ax4.fill_between(df['date'], df['CMF'], 0,
                 where=df['CMF'] < 0, color=RED, alpha=0.15)
ax4.fill_between(df['date'], df['CMF'], 0,
                 where=df['CMF'] >= 0, color=GREEN, alpha=0.1)
ax4.set_ylabel('CMF', color=TEXT_COLOR, fontsize=11)
ax4.legend(loc='upper left', facecolor=PANEL_BG, edgecolor=GRID_COLOR, labelcolor=TEXT_COLOR)
ax4.tick_params(colors=TEXT_COLOR)
ax4.grid(True, color=GRID_COLOR, alpha=0.6)
for spine in ax4.spines.values():
    spine.set_color(GRID_COLOR)

# OBV 右轴
ax4b = ax4.twinx()
ax4b.plot(df['date'], df['OBV'] / 1e6, label='OBV', color=GREEN, linewidth=1.2, linestyle='-.')
ax4b.set_ylabel('OBV(百万)', color=GREEN, fontsize=10)
ax4b.tick_params(axis='y', colors=GREEN)
diverge_points = df[df['OBV_Divergence']]
ax4b.scatter(diverge_points['date'], diverge_points['OBV'] / 1e6,
             color=RED, s=60, zorder=5, label='OBV底背离', edgecolors='white', linewidths=0.5)

# 合并图例
lines1, labels1 = ax4.get_legend_handles_labels()
lines2, labels2 = ax4b.get_legend_handles_labels()
ax4.legend(lines1 + lines2, labels1 + labels2,
           loc='upper left', facecolor=PANEL_BG, edgecolor=GRID_COLOR, labelcolor=TEXT_COLOR)

# --- 图5：资金得分 ---
ax5 = axes[4]
ax5.set_facecolor(PANEL_BG)
colors = []
for s in df['Score']:
    if s >= 12:
        colors.append(RED)
    elif s >= 10:
        colors.append(ORANGE)
    elif s >= 5:
        colors.append('yellow')
    else:
        colors.append(GREEN)
ax5.bar(df['date'], df['Score'], color=colors, alpha=0.85, width=0.6)
ax5.axhline(10, color=ORANGE, linestyle='--', alpha=0.5, label='超跌线 10')
ax5.axhline(5, color=GREEN, linestyle='--', alpha=0.5, label='关注线 5')
ax5.set_ylabel('得分', color=TEXT_COLOR, fontsize=11)
ax5.set_ylim(0, 16)
ax5.legend(loc='upper left', facecolor=PANEL_BG, edgecolor=GRID_COLOR, labelcolor=TEXT_COLOR)
ax5.tick_params(colors=TEXT_COLOR)
ax5.grid(True, color=GRID_COLOR, alpha=0.6)
for spine in ax5.spines.values():
    spine.set_color(GRID_COLOR)

# ========== 3. 格式化X轴 ==========
ax5.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
ax5.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
plt.setp(ax5.xaxis.get_majorticklabels(), rotation=30, ha='right')

# ========== 4. 顶部文字信息 ==========
latest = df.iloc[-1]
info_text = (
    f"得分:{int(latest['Score'])}/15 | "
    f"RSI:{latest['RSI']:.1f} | "
    f"Bias:{latest['Bias']:.1f}% | "
    f"CMF:{latest['CMF']:.3f} | "
    f"VWAP折价:{latest['VWAP_Dev']:.1f}%"
)
fig.suptitle(info_text, fontsize=12, y=0.995, color=TEXT_COLOR,
             bbox=dict(boxstyle='round,pad=0.4', facecolor=PANEL_BG, edgecolor=GRID_COLOR))

plt.tight_layout(rect=[0, 0, 1, 0.97])
plt.savefig(
    "lab/cq_bank_chart.png",
    dpi=200,
    bbox_inches='tight',
    facecolor=BG_COLOR
)
plt.show()