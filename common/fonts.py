"""Common 包 — 字体相关"""
import os, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

font_path = "/usr/share/fonts/google-noto-sans-cjk-fonts/NotoSansCJK-Regular.ttc"
if os.path.exists(font_path):
    fp = font_manager.FontProperties(fname=font_path)
    plt.rcParams.update({"font.family": fp.get_name(), "axes.unicode_minus": False})
else:
    plt.rcParams['font.sans-serif'] = ['Noto Sans CJK SC', 'WenQuanYi Micro Hei', 'SimHei']
    plt.rcParams['axes.unicode_minus'] = False
