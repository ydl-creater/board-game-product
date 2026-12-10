# -*- coding: utf-8 -*-
"""导出 README 用图表（可重复运行）。

运行：
    python scripts/export_figures.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from boardgame.analytics import (
    build_profile, club_average_vector, evaluate_recommender, network_edges,
    network_layout, popularity_table, recommend, similarity_matrix,
    similarity_to_members, tag_profile, weekly_trend,
)
from boardgame.charts import (
    activity_trend, bubble, eval_bars, member_tag_heatmap, network,
    popularity_bar, radar, reco_bar, similarity_bar, similarity_heatmap,
    similarity_hist,
)
from boardgame.config import setup_matplotlib
from boardgame.data import load_dataset

OUT = ROOT / "docs" / "figures"


def save(fig, name: str) -> None:
    path = OUT / name
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    print(f"saved {path.name}")


def main() -> None:
    setup_matplotlib()
    OUT.mkdir(parents=True, exist_ok=True)
    ds = load_dataset()

    trend = weekly_trend(ds)
    save(activity_trend(trend), "01_activity_trend.png")

    pop = popularity_table(ds)
    save(popularity_bar(pop, top=12), "02_popularity.png")

    save(bubble(pop), "03_complexity_rating.png")

    p = build_profile(ds, "M01")
    club = tag_profile(ds, club_average_vector(ds))
    top_mech = p.tags[p.tags["kind"] == "机制"].head(8)
    labels = top_mech["tag"].tolist()
    club_map = dict(zip(club["tag"], club["weight"]))
    raw = top_mech["weight"].tolist()
    avg = [club_map.get(t, 0) for t in labels]
    scale = max(max(raw, default=1.0), max(avg, default=1.0), 1e-9)
    save(radar(labels, [v / scale for v in raw], [v / scale for v in avg],
               title="机制偏好：我 vs 社团平均", name=p.name),
         "04_profile_radar.png")

    sim = similarity_to_members(ds, p.vec, exclude="M01")
    save(similarity_bar(sim, top=8, me=p.name), "05_similarity_bar.png")

    ids = ["M01"] + sim.head(11)["member_id"].tolist()
    save(similarity_heatmap(similarity_matrix(ds, ids),
                            [ds.member_name(m) for m in ids],
                            "成员两两余弦相似度"),
         "06_similarity_matrix.png")

    coords, ids_all = network_layout(ds)
    edges = network_edges(ds, ids_all, top_k=3, threshold=0.45)
    save(network(coords, edges, ids_all, ds, selected="M01"), "07_network.png")

    tags = [t for t in ds.mech_vocab if t in set(p.tags["tag"]) | set(club["tag"])][:8]
    mat_ids = ["M01"] + sim.head(9)["member_id"].tolist()
    mat = ds.V[[ds.member_pos[m] for m in mat_ids]][:, [ds.tag_vocab.index(t) for t in tags]]
    save(member_tag_heatmap(mat, [ds.member_name(m) for m in mat_ids], tags,
                            "Top 10 相似成员的机制偏好强度"),
         "08_member_tag_heatmap.png")

    save(reco_bar(recommend(ds, p, top_n=8), me=p.name), "09_recommendation.png")

    ev = evaluate_recommender(ds, holdout=5)
    save(eval_bars(ev.summary, {"P@5": 0.4, "R@5": 0.3, "NDCG@5": 0.35}),
         "10_eval.png")

    mat_all = similarity_matrix(ds, ds.member_ids)
    iu = np.triu_indices(len(ds.member_ids), k=1)
    save(similarity_hist(mat_all[iu]), "11_similarity_hist.png")

    print("done ->", OUT)


if __name__ == "__main__":
    main()
