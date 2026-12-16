# -*- coding: utf-8 -*-
"""桌游社 Agent 小队的数据分析工具：只产出客观数据摘要，不做任何建议。

用法：
  .venv\\Scripts\\python.exe scripts/analyze_data.py --mode demo \
      --out reports/boardgame-advisor/sections/data.md

供 .opencode/agents/boardgame-advisor/data-analyst.md 调用。
读取 data/*.csv（演示）或 data/live/live.sqlite3（实操），
复用 boardgame/data.py 与 boardgame/analytics.py，保证与 Streamlit 同口径。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from boardgame.analytics import (  # noqa: E402
    evaluate_recommender,
    interest_tag_counts,
    popularity_table,
    weekly_trend,
)
from boardgame.data import build_live_dataset, load_dataset  # noqa: E402


def table(df: pd.DataFrame) -> list[str]:
    """把 DataFrame 渲染成 Markdown 表格（只做格式化，不改动数值）。"""
    cols = list(df.columns)
    lines = [
        "| " + " | ".join(str(c) for c in cols) + " |",
        "|" + "|".join(["---"] * len(cols)) + "|",
    ]
    for _, row in df.iterrows():
        cells = ["" if pd.isna(row[c]) else str(row[c]) for c in cols]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["demo", "live"], default="demo")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    ds = load_dataset() if args.mode == "demo" else build_live_dataset()

    trend = weekly_trend(ds).merge(
        ds.activities[["activity_id", "game_name"]],
        on="activity_id", how="left",
    )
    pop = popularity_table(ds).head(12)
    tags = interest_tag_counts(ds).head(10)
    ev = evaluate_recommender(ds, holdout=5)

    out: list[str] = []
    out.append(f"# 数据分析摘要（{args.mode}）")
    out.append("")
    out.append("> 由 `scripts/analyze_data.py` 自动生成；只描述客观数据，不含主观建议。")
    out.append("")
    out.append("## 1. 数据规模")
    out.append("")
    out.append(f"- 成员：{len(ds.members)} 人")
    out.append(f"- 桌游：{len(ds.games)} 款")
    out.append(f"- 兴趣记录：{len(ds.interests)} 条")
    out.append(f"- 活动：{len(ds.activities)} 场")
    out.append(f"- 签到：{int(ds.checkins.shape[0])} 人次")
    out.append("")

    if not trend.empty:
        out.append("## 2. 每周签到趋势")
        out.append("")
        view = pd.DataFrame({
            "周次": trend["week_no"].astype(int).values,
            "主题": trend["theme"].values,
            "签到人数": trend["attendance"].astype(int).values,
            "桌游": trend["game_name"].fillna("").values,
        })
        out.extend(table(view))
        out.append("")
        att = trend["attendance"]
        peak = int(att.idxmax())
        low = int(att.idxmin())
        out.append(
            f"- 均值 {att.mean():.1f} 人；最高 {int(att.max())} 人"
            f"（第 {int(trend.loc[peak, 'week_no'])} 周）；"
            f"最低 {int(att.min())} 人（第 {int(trend.loc[low, 'week_no'])} 周）。"
        )
        out.append("")
    else:
        out.append("## 2. 每周签到趋势")
        out.append("")
        out.append("- 无签到数据。")
        out.append("")

    if not pop.empty:
        out.append("## 3. 桌游热度 Top 12")
        out.append("")
        view = pd.DataFrame({
            "桌游": pop["name_cn"].values,
            "热度": [f"{v:.1f}" for v in pop["heat"].values],
            "兴趣权重": [f"{v:.1f}" for v in pop["weight"].values],
            "时长(分)": [int(v) for v in pop["play_time"].values],
            "最佳人数": [int(v) for v in pop["best_players"].values],
            "出场次数": [int(v) for v in pop["plays"].values],
        })
        out.extend(table(view))
        out.append("")
    else:
        out.append("## 3. 桌游热度 Top 12")
        out.append("")
        out.append("- 无桌游数据。")
        out.append("")

    if not tags.empty:
        out.append("## 4. 兴趣标签 Top 10")
        out.append("")
        view = pd.DataFrame({
            "标签": [str(v) for v in tags.index],
            "加权合计": [f"{v:.0f}" for v in tags.values],
        })
        out.extend(table(view))
        out.append("")

    if not ev.summary.empty:
        out.append("## 5. 推荐评测（留五法，holdout=5）")
        out.append("")
        # evaluate_recommender 的 summary 是「指标为行、方法为列」，
        # 转置后变成「方法为行、指标为列」，便于按行渲染。
        s = ev.summary.T
        rows = []
        for label, display in [("内容推荐", "内容推荐"), ("热度榜基线", "热度榜基线（对照）")]:
            if label not in s.index:
                continue
            r = s.loc[label]
            rows.append({
                "方法": display,
                "P@5": f"{float(r['P@5']):.3f}",
                "R@5": f"{float(r['R@5']):.3f}",
                "NDCG@5": f"{float(r['NDCG@5']):.3f}",
            })
        out.extend(table(pd.DataFrame(rows)))
        out.append("")

    out.append("---")
    out.append("")
    out.append("说明：`热度 = 兴趣加权 + 2×活动出场`；演示数据为课程案例，"
               "实操数据来自本机录入或云端快照（整份覆盖，非多人并发写入）。")
    out.append("")

    dest = Path(args.out)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(out), encoding="utf-8")

    peak_line = (
        f"att_peak={int(trend['attendance'].max())}"
        if not trend.empty else "att_peak=0"
    )
    print(f"OK mode={args.mode} members={len(ds.members)} "
          f"games={len(ds.games)} activities={len(ds.activities)} {peak_line} "
          f"wrote={dest.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
