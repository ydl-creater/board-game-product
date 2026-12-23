# -*- coding: utf-8 -*-
"""全局配置：路径、配色、字体与图表风格。"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Streamlit / 服务器环境使用非交互后端
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
ASSET_DIR = ROOT / "assets"
FONT_DIR = ASSET_DIR / "fonts"

CLUB_NAME = "高校棋牌社"
APP_NAME = "游人聚"
APP_SUBTITLE = "桌游兴趣画像 · 同好匹配 · 新人引导"
REPO_URL = "https://github.com/ydl-creater/board-game-product"

# 离线评估固定使用首批演示桌游（BG001–BG068）。此后加入的桌游属于目录扩充，
# 没有演示兴趣记录，不参与 P@5 / R@5 / NDCG@5 的留出法评估，避免已发布指标
# 因目录扩充而变化。scripts/build_dataset.py 的 CATALOG_ONLY_FROM 与此保持一致。
DEMO_CATALOG_LIMIT = "BG069"

# 配色：低饱和的墨绿 + 陶土橙，适合长时间阅读
INK = "#22302f"
MUTED = "#6b7c7a"
GRID = "#e2e8e5"
PAPER = "#ffffff"
PRIMARY = "#2f6f6a"
PRIMARY_LIGHT = "#8fbcb6"
ACCENT = "#e07a5f"
GOLD = "#e0a458"
BLUE = "#3d5a80"
GREEN = "#6a994e"
PURPLE = "#7b6d8d"
PALETTE = [PRIMARY, ACCENT, BLUE, GOLD, GREEN, PURPLE, PRIMARY_LIGHT,
           "#c97b84", "#5f8fa8", "#b08968"]

ARCHETYPE_COLORS = {
    "重策党": PRIMARY,
    "美式党": ACCENT,
    "派对党": GOLD,
    "抽象党": BLUE,
    "卡牌党": PURPLE,
    "新人": GREEN,
}


def setup_matplotlib() -> str:
    """注册中文字体，返回当前字体族名称。

    优先使用仓库内置的思源黑体子集（保证 Streamlit Cloud 的 Linux 环境
    也能正常显示中文），找不到时退回 Windows / macOS 常见中文字体。
    """
    font_file = FONT_DIR / "NotoSansSC-subset.otf"
    if font_file.exists():
        try:
            fm.fontManager.addfont(str(font_file))
            name = fm.FontProperties(fname=str(font_file)).get_name()
            # 后备字体用于成员昵称里的 emoji/特殊符号，避免方框豆腐块
            plt.rcParams["font.family"] = [
                name, "Segoe UI Emoji", "Segoe UI Symbol",
                "Noto Color Emoji", "DejaVu Sans",
            ]
            plt.rcParams["axes.unicode_minus"] = False
            return name
        except Exception:
            pass

    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC",
        "Segoe UI Emoji", "Segoe UI Symbol", "WenQuanYi Zen Hei", "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False
    return "system"


FONT_NAME = setup_matplotlib()
