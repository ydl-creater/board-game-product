# -*- coding: utf-8 -*-
"""报告拼装脚本：按固定顺序把各片段内联成单文件 Markdown 报告。

只拼装，不重算、不改数字、不新增结论。
供 .opencode/agents/boardgame-advisor/report-writer.md 调用。

用法：
  .venv\\Scripts\\python.exe scripts/build_advice_report.py \
      --dir reports/boardgame-advisor --out reports/boardgame-advisor/report.md
"""
from __future__ import annotations

import argparse
from pathlib import Path

SECTIONS = [
    ("summary.md", "一、综合结论"),
    ("data.md", "二、数据特征与整体趋势"),
    ("event.md", "三、活动举办建议"),
    ("purchase.md", "四、桌游购入建议"),
    ("review.md", "五、风控审查意见"),
]

HEADER = """# 桌游社活动与选品建议报告

> 由 boardgame-advisor Agent 小队生成。数据口径与 Streamlit 应用一致：
> `热度 = 兴趣加权 + 2×活动出场`。仅供社团活动与选品讨论参考。

"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="片段所在目录")
    ap.add_argument("--out", required=True, help="输出报告路径")
    args = ap.parse_args()

    base = Path(args.dir)
    parts: list[str] = [HEADER]
    missing: list[str] = []

    for filename, heading in SECTIONS:
        path = base / "sections" / filename
        parts.append(f"## {heading}\n")
        if path.exists():
            body = path.read_text(encoding="utf-8").strip()
            parts.append((body or "_（该片段为空）_") + "\n")
        else:
            missing.append(filename)
            parts.append("_（该维度尚未产出）_\n")
        parts.append("")

    parts.append("---\n")
    parts.append("本报告由 AI 基于项目内数据生成，仅供社团活动与选品讨论参考；\n")
    parts.append("演示数据为课程案例，实操数据为整份快照（最后写入覆盖），"
                 "不适合多人并发写入。\n")

    dest = Path(args.out)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(parts), encoding="utf-8")

    print(f"OK wrote={dest.as_posix()} missing={','.join(missing) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
