# -*- coding: utf-8 -*-
"""所有图表都用 matplotlib 绘制（与 W6 / W11 / W13 课堂方法一致）。

约定：
- 每张图返回 Figure，由 Streamlit 的 st.pyplot 渲染；
- 统一留白、去顶右边框、浅色网格，标题左对齐；
- 中文依赖 config.setup_matplotlib() 注册的字体。
"""

from __future__ import annotations

from collections import Counter

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from .config import (
    ACCENT, ARCHETYPE_COLORS, BLUE, GOLD, GRID, GREEN, INK, MUTED, PALETTE,
    PAPER, PRIMARY, PRIMARY_LIGHT, PURPLE,
)

plt.rcParams["figure.facecolor"] = PAPER
plt.rcParams["axes.facecolor"] = PAPER
plt.rcParams["savefig.facecolor"] = PAPER


def _style(ax, grid_axis: str | None = "y", grid: bool = True) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
        ax.spines[side].set_linewidth(1.0)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    if grid and grid_axis:
        ax.grid(axis=grid_axis, color=GRID, linewidth=0.8, alpha=0.9)
        ax.set_axisbelow(True)


def _title(ax, text: str, sub: str | None = None) -> None:
    # 主标题抬高；副标题贴着坐标区上方，二者之间留出明确空隙，避免中文重叠
    ax.set_title(text, loc="left", fontsize=12.5, color=INK, fontweight="bold", pad=30)
    if sub:
        ax.text(0.0, 1.01, sub, transform=ax.transAxes, fontsize=9,
                color=MUTED, ha="left", va="bottom", linespacing=1.8)


def empty_figure(message: str = "暂无数据") -> plt.Figure:
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.axis("off")
    ax.text(0.5, 0.5, message, ha="center", va="center", color=MUTED, fontsize=12)
    return fig


# ---------------------------------------------------------------------------
# 概览
# ---------------------------------------------------------------------------
def activity_trend(trend: pd.DataFrame) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(8.4, 3.6))
    x = np.arange(len(trend))
    ax.plot(x, trend["attendance"], color=PRIMARY, linewidth=2.0,
            marker="o", markersize=5, markerfacecolor="white",
            markeredgewidth=1.6, label="每场签到人数", zorder=3)
    ax.fill_between(x, trend["attendance"], color=PRIMARY, alpha=0.10, zorder=1)

    ax.set_xticks(x)
    ax.set_xticklabels([f"W{w}" for w in trend["week_no"]], fontsize=9)
    ax.set_ylim(0, max(trend["attendance"].max() * 1.28, 5))
    ax.set_ylabel("签到人数", color=MUTED, fontsize=9)
    _style(ax)
    _title(ax, "活动参与趋势")
    ax.legend(frameon=False, fontsize=9, loc="upper left")

    peak = int(np.argmax(trend["attendance"].values))
    ax.annotate(f"峰值 {int(trend['attendance'].iloc[peak])} 人",
                xy=(peak, trend["attendance"].iloc[peak]),
                xytext=(0, 12), textcoords="offset points",
                ha="center", fontsize=8.5, color=ACCENT)
    fig.tight_layout()
    return fig


def popularity_bar(df: pd.DataFrame, top: int = 12) -> plt.Figure:
    data = df.nlargest(top, "heat").iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.4, 5.0))
    values = data["heat"].values
    colors = plt.cm.YlGn(np.linspace(0.35, 0.85, len(values)))
    bars = ax.barh(np.arange(len(values)), values, color=colors,
                   edgecolor="white", height=0.68)
    ax.set_yticks(np.arange(len(values)))
    ax.set_yticklabels(data["name_cn"], fontsize=9.5, color=INK)
    for bar, v in zip(bars, values):
        ax.text(v + max(values) * 0.015, bar.get_y() + bar.get_height() / 2,
                f"{v:.0f}", va="center", fontsize=8.5, color=MUTED)
    ax.set_xlim(0, max(values) * 1.14)
    ax.set_xlabel("热度 = 兴趣加权 + 2 × 活动出场", color=MUTED, fontsize=9)
    _style(ax, grid_axis="x")
    _title(ax, "桌游热度排行 Top 12")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 画像
# ---------------------------------------------------------------------------
def radar(labels: list[str], values: list[float], avg: list[float] | None = None,
          title: str = "兴趣画像", name: str = "我", avg_name: str = "社团平均") -> plt.Figure:
    n = len(labels)
    theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
    values = np.array(values, dtype=float)
    fig = plt.figure(figsize=(6.0, 5.4))
    ax = fig.add_subplot(111, polar=True)
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)

    theta_closed = np.concatenate([theta, theta[:1]])
    v_closed = np.concatenate([values, values[:1]])
    ax.plot(theta_closed, v_closed, color=PRIMARY, linewidth=2.0, label=name)
    ax.fill(theta_closed, v_closed, color=PRIMARY, alpha=0.22)

    if avg is not None:
        avg = np.array(avg, dtype=float)
        a_closed = np.concatenate([avg, avg[:1]])
        ax.plot(theta_closed, a_closed, color=ACCENT, linewidth=1.6,
                linestyle="--", label=avg_name)
        ax.fill(theta_closed, a_closed, color=ACCENT, alpha=0.06)

    ax.set_xticks(theta)
    ax.set_xticklabels(labels, fontsize=10, color=INK)
    ax.set_ylim(0, 1.0)
    ax.set_yticks([0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0.25", "0.50", "0.75", "1.00"], fontsize=7.5, color=MUTED)
    ax.tick_params(pad=10)
    ax.spines["polar"].set_color(GRID)
    ax.grid(color=GRID, linewidth=0.8)
    _title(ax, title, "标签权重按最高值归一化")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.16), ncol=2,
              frameon=False, fontsize=9)
    fig.tight_layout()
    return fig


def donut(labels: list[str], values: list[float], title: str,
          center_top: str = "", center_bottom: str = "") -> plt.Figure:
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    values = np.array(values, dtype=float)
    colors = PALETTE[:len(labels)]
    wedges, _ = ax.pie(
        values, colors=colors, startangle=90, counterclock=False,
        wedgeprops=dict(width=0.40, edgecolor=PAPER, linewidth=2.2),
    )
    total = values.sum() if values.sum() else 1
    ax.text(0, 0.10, center_top, ha="center", va="center",
            fontsize=17, color=INK, fontweight="bold")
    ax.text(0, -0.16, center_bottom, ha="center", va="center",
            fontsize=8.5, color=MUTED)
    legend_labels = [f"{l}  {v / total:.0%}" for l, v in zip(labels, values)]
    ax.legend(wedges, legend_labels, loc="center left", bbox_to_anchor=(1.0, 0.5),
              frameon=False, fontsize=9, handlelength=1.0, labelspacing=0.9)
    ax.set_aspect("equal")
    _title(ax, title)
    fig.tight_layout()
    return fig


def member_tag_heatmap(matrix: np.ndarray, names: list[str], tags: list[str],
                       title: str) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    cmap = LinearSegmentedColormap.from_list("paper_green", ["#f7faf8", "#a8cdc7", PRIMARY])
    im = ax.imshow(matrix, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(np.arange(len(tags)))
    ax.set_xticklabels(tags, rotation=35, ha="right", fontsize=9)
    ax.set_yticks(np.arange(len(names)))
    ax.set_yticklabels(names, fontsize=9)
    ax.tick_params(length=0)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            val = matrix[i, j]
            if val > 0.01:
                ax.text(j, i, f"{val:.2f}", ha="center", va="center", fontsize=7,
                        color="white" if val > 0.55 else MUTED)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(np.arange(-0.5, len(tags), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(names), 1), minor=True)
    ax.grid(which="minor", color=PAPER, linewidth=2)
    ax.tick_params(which="minor", length=0)
    cbar = fig.colorbar(im, ax=ax, shrink=0.82, pad=0.02)
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(colors=MUTED, labelsize=8)
    _title(ax, title)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 同好匹配
# ---------------------------------------------------------------------------
def similarity_bar(matches: pd.DataFrame, top: int = 8, me: str = "我") -> plt.Figure:
    data = matches.head(top).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    colors = [ACCENT if i == len(data) - 1 else PRIMARY_LIGHT for i in range(len(data))]
    values = data["sim"].values
    bars = ax.barh(np.arange(len(data)), values, color=colors, height=0.66,
                   edgecolor="white")
    ax.set_yticks(np.arange(len(data)))
    ax.set_yticklabels(data["name"], fontsize=9.5, color=INK)
    ax.set_xlim(0, 1.02)
    ax.set_xlabel("余弦相似度（越接近 1 越相似）", color=MUTED, fontsize=9)
    for bar, v in zip(bars, values):
        ax.text(v + 0.012, bar.get_y() + bar.get_height() / 2,
                f"{v:.2f}", va="center", fontsize=8.5, color=MUTED)
    _style(ax, grid_axis="x")
    _title(ax, f"与「{me}」兴趣最接近的成员", "Top 8 · 基于机制与类型向量")
    fig.tight_layout()
    return fig


def similarity_heatmap(mat: np.ndarray, names: list[str], title: str) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(7.0, 6.0))
    cmap = LinearSegmentedColormap.from_list("sim", ["#f7faf8", "#cfe3df", PRIMARY, "#1c4b47"])
    im = ax.imshow(mat, cmap=cmap, vmin=0, vmax=1)
    ax.set_xticks(np.arange(len(names)))
    ax.set_yticks(np.arange(len(names)))
    ax.set_xticklabels(names, rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(names, fontsize=8)
    for i in range(len(names)):
        for j in range(len(names)):
            if i == j:
                ax.text(j, i, "—", ha="center", va="center", fontsize=7, color=MUTED)
            elif i > j:
                ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center",
                        fontsize=6.4, color="white" if mat[i, j] > 0.6 else MUTED)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    cbar = fig.colorbar(im, ax=ax, shrink=0.8, pad=0.03)
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(colors=MUTED, labelsize=8)
    _title(ax, title)
    fig.tight_layout()
    return fig




def network(coords: np.ndarray, edges: list[tuple[int, int, float]],
            ids: list[str], ds, selected: str | None = None) -> plt.Figure:
    n = len(ids)
    fig, ax = plt.subplots(figsize=(9.5, 7.5))
    for i, j, w in edges:
        alpha = float(max(0.08, min(0.85, (w - 0.35) * 1.1)))
        ax.plot([coords[i, 0], coords[j, 0]], [coords[i, 1], coords[j, 1]],
                color=PRIMARY, alpha=alpha,
                linewidth=0.6 + max(0.0, w - 0.35) * 4.5, zorder=1)

    # 节点大小 = 兴趣记录数
    sizes = []
    colors = []
    names = []
    for mid in ids:
        p = ds.member_interests(mid)
        sizes.append(55 + len(p) * 5)
        colors.append(ARCHETYPE_COLORS.get(str(ds.members.loc[mid, "archetype"]), PRIMARY))
        names.append(str(ds.members.loc[mid, "name"]))

    ax.scatter(coords[:, 0], coords[:, 1], s=sizes, c=colors, alpha=0.92,
               edgecolors="white", linewidths=1.5, zorder=2)

    # 高亮当前选中成员
    if selected in ids:
        k = ids.index(selected)
        ax.scatter(coords[k, 0], coords[k, 1], s=sizes[k] * 2.0,
                   facecolors="none", edgecolors=ACCENT, linewidths=2.4, zorder=3)

    xpad = max((coords[:, 0].max() - coords[:, 0].min()) * 0.28, 0.35)
    ypad = max((coords[:, 1].max() - coords[:, 1].min()) * 0.28, 0.35)
    ax.set_xlim(coords[:, 0].min() - xpad, coords[:, 0].max() + xpad)
    ax.set_ylim(coords[:, 1].min() - ypad, coords[:, 1].max() + ypad)
    ax.axis("off")
    _title(ax, "同好关系网络", f"仅展示兴趣最相近的 {n} 人 · PCA 二维投影 · 连线 = Top 3 同好")
    handles = [Line2D([0], [0], marker="o", color="none", label=k,
                      markerfacecolor=v, markersize=7)
               for k, v in ARCHETYPE_COLORS.items()]
    ax.legend(handles=handles, loc="lower right", frameon=False, fontsize=8,
              ncol=2, title="兴趣原型", title_fontsize=8.5)
    fig.tight_layout()

    # 为所有节点标注姓名，使用贪心避让避免重叠（在 tight_layout 之后放置）
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    ax_box = ax.get_window_extent(renderer=renderer)
    offsets = [
        (7, 6), (7, -14), (-7, 6), (-7, -14),
        (0, 13), (0, -19), (15, 0), (-15, 0),
        (14, 12), (-14, 12), (14, -18), (-14, -18),
        (22, 8), (-22, 8), (22, -16), (-22, -16),
        (0, 26), (0, -30), (28, 20), (-28, 20),
        (28, -24), (-28, -24), (36, 0), (-36, 0),
    ]
    placed = []
    order = list(range(n))
    if selected in ids:
        si = ids.index(selected)
        order.remove(si)
        order = [si] + order

    def _add_label(idx: int, dx: int, dy: int, fontsize: float, color: str, fontweight: str):
        return ax.annotate(
            names[idx], (coords[idx, 0], coords[idx, 1]),
            xytext=(dx, dy), textcoords="offset points",
            ha="center", fontsize=fontsize, color=color,
            fontweight=fontweight, zorder=6,
            bbox=dict(boxstyle="round,pad=0.18", facecolor=PAPER,
                      edgecolor="none", alpha=0.88),
            annotation_clip=False,
        )

    for k in order:
        is_sel = (ids[k] == selected)
        fs = 10.5 if is_sel else 8.5
        color = ACCENT if is_sel else INK
        fw = "bold" if is_sel else "normal"
        chosen = None
        for dx, dy in offsets:
            ann = _add_label(k, dx, dy, fs, color, fw)
            bb = ann.get_window_extent(renderer=renderer)
            inside = (ax_box.x0 + 2 <= bb.x0 and bb.x1 <= ax_box.x1 - 2
                      and ax_box.y0 + 2 <= bb.y0 and bb.y1 <= ax_box.y1 - 2)
            clash = any(
                not (bb.x1 < o.x0 - 2 or o.x1 < bb.x0 - 2
                     or bb.y1 < o.y0 - 2 or o.y1 < bb.y0 - 2)
                for o in placed
            )
            if inside and not clash:
                placed.append(bb)
                chosen = ann
                break
            ann.remove()
        if chosen is None:
            # 兜底：扩大偏移再试，保证名字一定显示
            for dx, dy in [(34, 24), (-34, 24), (34, -28), (-34, -28), (0, 36), (0, -38), (42, 0), (-42, 0)]:
                ann = _add_label(k, dx, dy, fs, color, fw)
                bb = ann.get_window_extent(renderer=renderer)
                clash = any(
                    not (bb.x1 < o.x0 - 1 or o.x1 < bb.x0 - 1
                         or bb.y1 < o.y0 - 1 or o.y1 < bb.y0 - 1)
                    for o in placed
                )
                if not clash:
                    placed.append(bb)
                    chosen = ann
                    break
                ann.remove()
            if chosen is None:
                ann = _add_label(k, 8, 8, fs, color, fw)
                placed.append(ann.get_window_extent(renderer=renderer))

    return fig
def reco_bar(reco: pd.DataFrame, me: str = "我") -> plt.Figure:
    data = reco.iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    values = data["score"].values
    colors = plt.cm.YlOrBr(np.linspace(0.3, 0.78, len(values)))[::-1]
    bars = ax.barh(np.arange(len(data)), values, color=colors, height=0.62,
                   edgecolor="white")
    ax.set_yticks(np.arange(len(data)))
    ax.set_yticklabels(
        [f"{r.name_cn}  ·  {r.weight:.1f}" for r in data.itertuples()],
        fontsize=9, color=INK,
    )
    ax.set_xlim(0, max(values.max() * 1.22, 0.2))
    ax.set_xlabel("内容相似度得分", color=MUTED, fontsize=9)
    for bar, v in zip(bars, values):
        ax.text(v + values.max() * 0.015, bar.get_y() + bar.get_height() / 2,
                f"{v:.2f}", va="center", fontsize=8.5, color=MUTED)
    _style(ax, grid_axis="x")
    _title(ax, f"为「{me}」推荐的桌游", "已排除标记过的游戏 · 复杂度标注在名称后")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 桌游百科
# ---------------------------------------------------------------------------
def _label_every_game(ax: plt.Axes, games: pd.DataFrame,
                      fontsize: float = 8.5) -> None:
    """给图中每个气泡标注桌游名，贪心挑选不重叠的偏移位置。

    之前只标 5 款代表桌游；这里按题目要求把全部名称填进图里。画布放大后
    有足够空间，配合半透明底色与多方向偏移，尽量保证每个名字都可读。
    """
    fig = ax.figure
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    ax_box = ax.get_window_extent(renderer=renderer)

    # 候选偏移（points）：先近距离、再远距离，优先不遮挡相邻气泡
    offsets = [
        (7, 3), (7, -12), (-7, 3), (-7, -12),
        (0, 13), (0, -17), (14, 0), (-14, 0),
        (13, 10), (-13, 10), (13, -16), (-13, -16),
        (22, 19), (-22, 19), (22, -24), (-22, -24),
    ]
    box_style = dict(boxstyle="round,pad=0.12", facecolor=PAPER,
                     edgecolor="none", alpha=0.82)

    def add(row: pd.Series, dx: int, dy: int):
        return ax.annotate(
            row["name_cn"], (row["weight"], row["rating"]),
            xytext=(dx, dy), textcoords="offset points", fontsize=fontsize,
            color=INK, zorder=6, bbox=box_style, annotation_clip=False,
        )

    placed = []
    # 评分高的先占位，保证重点桌游的标签最完整
    for idx in games.sort_values("rating", ascending=False).index:
        row = games.loc[idx]
        chosen = None
        for dx, dy in offsets:
            ann = add(row, dx, dy)
            bb = ann.get_window_extent(renderer=renderer)
            inside = (ax_box.x0 + 1 <= bb.x0 and bb.x1 <= ax_box.x1 - 1
                      and ax_box.y0 + 1 <= bb.y0 and bb.y1 <= ax_box.y1 - 1)
            clash = any(
                not (bb.x1 < o.x0 - 2 or o.x1 < bb.x0 - 2
                     or bb.y1 < o.y0 - 1 or o.y1 < bb.y0 - 1)
                for o in placed
            )
            if inside and not clash:
                placed.append(bb)
                chosen = ann
                break
            ann.remove()
        if chosen is None:
            # 兜底：仍放在气泡右侧，允许极少量重叠，保证一个都不少
            fallback = add(row, 9, 2)
            placed.append(fallback.get_window_extent(renderer=renderer))


def bubble(games: pd.DataFrame) -> plt.Figure:
    # 画布明显放大（原 8.4×4.8），高度增加以容纳全部桌游名称
    fig, ax = plt.subplots(figsize=(13, 11), dpi=100)
    cats = games["category_list"].map(lambda x: x[0] if x else "其他")
    top_cats = [c for c, _ in Counter(cats).most_common(6)]
    color_map = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(top_cats)}
    colors = [color_map.get(c, "#b9c6c2") for c in cats]

    sizes = 24 + games["play_time"].clip(10, 180) * 1.3
    ax.scatter(games["weight"], games["rating"], s=sizes, c=colors,
               alpha=0.62, edgecolors="white", linewidths=0.7)
    ax.set_xlabel("复杂度权重（1 = 轻松，5 = 极重）", color=MUTED, fontsize=10.5)
    ax.set_ylabel("玩家评分（近似 BGG）", color=MUTED, fontsize=10.5)
    ax.set_xlim(0.5, 5.5)
    ax.set_ylim(games["rating"].min() - 0.5, games["rating"].max() + 0.6)
    _style(ax, grid_axis="both")
    ax.tick_params(labelsize=10)
    _title(ax, f"桌游百科 · 复杂度 × 口碑 × 时长（全部 {len(games)} 款）",
           "气泡大小 = 单局时长，颜色 = 首个类型标签；每个气泡标注桌游名称")

    _label_every_game(ax, games)
    handles = [Patch(facecolor=color_map[c], label=c) for c in top_cats]
    ax.legend(handles=handles, loc="lower right", frameon=False, fontsize=9,
              ncol=2, title="类型（首个标签）", title_fontsize=9)
    fig.tight_layout()
    return fig


def histogram(values: pd.Series, bins: int, title: str, xlabel: str,
              vline: float | None = None, color: str = PRIMARY) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.hist(values, bins=bins, color=color, alpha=0.75, edgecolor="white")
    if vline is not None:
        ax.axvline(vline, color=ACCENT, linestyle="--", linewidth=1.4)
        ax.text(vline, ax.get_ylim()[1] * 0.92, f" 均值 {vline:.2f}",
                color=ACCENT, fontsize=8.5, ha="left")
    ax.set_xlabel(xlabel, color=MUTED, fontsize=9)
    ax.set_ylabel("桌游数量", color=MUTED, fontsize=9)
    _style(ax)
    _title(ax, title)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 评估
# ---------------------------------------------------------------------------

def eval_bars(summary: pd.DataFrame, targets: dict[str, float]) -> plt.Figure:
    name_map = {"P@5": "前五命中率", "R@5": "前五覆盖率", "NDCG@5": "前五排序分"}
    raw_metrics = list(summary.index)
    metrics = [name_map.get(m, m) for m in raw_metrics]
    x = np.arange(len(metrics))
    width = 0.34
    fig, ax = plt.subplots(figsize=(7.8, 4.2))
    b1 = ax.bar(x - width / 2, summary["内容推荐"], width,
                label="内容推荐（本项目）", color=PRIMARY, alpha=0.9)
    b2 = ax.bar(x + width / 2, summary["热度榜基线"], width,
                label="热度榜基线（只推热门）", color="#c9d6d3", edgecolor="white")

    for bars in (b1, b2):
        for bar in bars:
            ax.text(bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 0.012,
                    f"{bar.get_height():.2f}", ha="center",
                    fontsize=8.5, color=MUTED)
    for i, m in enumerate(raw_metrics):
        t = targets.get(m)
        if t is None:
            continue
        ax.hlines(t, i - 0.42, i + 0.42, colors=ACCENT, linestyles=":",
                  linewidth=1.5)
        ax.text(i + 0.44, t, f"目标 {t:.2f}", color=ACCENT, fontsize=7.8,
                va="center")
    ax.set_xticks(x)
    ax.set_xticklabels(metrics, fontsize=10, color=INK)
    ax.set_ylim(0, max(0.75, summary.to_numpy().max() * 1.32))
    ax.set_ylabel("得分（0~1，越高越好）", color=MUTED, fontsize=9)
    _style(ax)
    _title(ax, "离线评估：内容推荐 vs 热度榜基线", "时间留出法 · 测试集为每位成员最近 5 条兴趣")
    ax.legend(frameon=False, fontsize=9, loc="upper right")
    fig.tight_layout()
    return fig
def similarity_hist(sims: np.ndarray, title: str = "成员两两相似度分布") -> plt.Figure:
    fig, ax = plt.subplots(figsize=(6.2, 3.3))
    ax.hist(sims, bins=32, color=PRIMARY_LIGHT, edgecolor="white", alpha=0.9)
    ax.axvline(float(np.mean(sims)), color=ACCENT, linestyle="--", linewidth=1.4)
    ax.text(float(np.mean(sims)), ax.get_ylim()[1] * 0.9,
            f" 均值 {np.mean(sims):.2f}", color=ACCENT, fontsize=8.5)
    ax.set_xlabel("余弦相似度", color=MUTED, fontsize=9)
    ax.set_ylabel("成员对数量", color=MUTED, fontsize=9)
    _style(ax)
    _title(ax, title, "对角线已排除")
    fig.tight_layout()
    return fig
