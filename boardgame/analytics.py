# -*- coding: utf-8 -*-
"""画像构建、余弦相似度、同好匹配、内容推荐与离线评估。

对应开题报告 3.3 / 3.4 / 4.2：
- 成员兴趣向量 = Σ（兴趣程度 × 游戏标签向量）
- 相似度 = 余弦相似度 cos(θ) = A·B / (‖A‖‖B‖)
- 推荐 = 成员向量与候选游戏向量的余弦相似度排序，过滤已标记游戏
- 评估 = 留出法 + P@5 / R@5 / NDCG@5
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import DEMO_CATALOG_LIMIT
from .data import Dataset, build_dataset


@dataclass
class Profile:
    member_id: str
    name: str
    interests: pd.DataFrame
    vec: np.ndarray
    tags: pd.DataFrame          # tag / kind / weight / share
    count: int
    avg_weight: float
    avg_time: float
    avg_players: float
    archetype: str

    @property
    def cold_start(self) -> bool:
        return self.count < 3

    def top_tags(self, n: int = 5, kind: str | None = None) -> list[str]:
        tags = self.tags
        if kind is not None:
            tags = tags[tags["kind"] == kind]
        return tags.head(n)["tag"].tolist()


def _interest_frame(ds: Dataset, member_id: str, extras: dict[str, int] | None) -> pd.DataFrame:
    if member_id == "GUEST":
        base = ds.interests.iloc[0:0].copy()
    else:
        base = ds.member_interests(member_id)
    base = base[["member_id", "game_id", "interest", "recorded_at"]].copy()
    if not extras:
        return base

    base = base.set_index("game_id")
    for gid, level in extras.items():
        if gid not in ds.games.index:
            continue
        level = int(level)
        if gid in base.index:
            base.loc[gid, "interest"] = level
        else:
            base.loc[gid] = {
                "member_id": member_id,
                "interest": level,
                "recorded_at": pd.Timestamp.today().strftime("%Y-%m-%d"),
            }
    return base.reset_index()


def tag_profile(ds: Dataset, vec: np.ndarray) -> pd.DataFrame:
    """把成员向量拆成可读的标签权重表。"""
    if not np.any(vec):
        return pd.DataFrame(columns=["tag", "kind", "weight", "share"])
    df = pd.DataFrame({
        "tag": ds.tag_vocab,
        "kind": [ds.tag_kind[t] for t in ds.tag_vocab],
        "weight": vec,
    })
    df = df[df["weight"] > 0].sort_values("weight", ascending=False).reset_index(drop=True)
    total = df["weight"].sum()
    df["share"] = df["weight"] / total if total else 0.0
    return df


def build_profile(
    ds: Dataset,
    member_id: str,
    extras: dict[str, int] | None = None,
) -> Profile:
    records = _interest_frame(ds, member_id, extras)
    vec = np.zeros(len(ds.tag_vocab), dtype=float)
    for _, rec in records.iterrows():
        gid = rec["game_id"]
        if gid in ds.game_pos:
            vec += float(rec["interest"]) * ds.G[ds.game_pos[gid]]
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm

    tags = tag_profile(ds, vec)
    joined = records.merge(
        ds.games[["game_id", "weight", "play_time", "best_players"]].reset_index(drop=True),
        on="game_id", how="left",
    )
    archetype = "自定义" if member_id == "GUEST" else str(ds.members.loc[member_id, "archetype"])
    if member_id == "GUEST":
        name = "访客"
    else:
        name = str(ds.members.loc[member_id, "name"])

    return Profile(
        member_id=member_id,
        name=name,
        interests=records,
        vec=vec,
        tags=tags,
        count=len(records),
        avg_weight=float(joined["weight"].mean()) if len(joined) else 0.0,
        avg_time=float(joined["play_time"].mean()) if len(joined) else 0.0,
        avg_players=float(joined["best_players"].mean()) if len(joined) else 0.0,
        archetype=archetype,
    )


def club_average_vector(ds: Dataset) -> np.ndarray:
    mean = ds.V.mean(axis=0)
    norm = np.linalg.norm(mean)
    return mean / norm if norm > 0 else mean


def similarity_to_members(ds: Dataset, vec: np.ndarray, exclude: str | None = None) -> pd.DataFrame:
    sims = ds.V @ vec
    df = pd.DataFrame({
        "member_id": ds.member_ids,
        "name": ds.members["name"].values,
        "archetype": ds.members["archetype"].values,
        "sim": sims,
    })
    if exclude and exclude != "GUEST":
        df = df[df["member_id"] != exclude]
    return df.sort_values("sim", ascending=False).reset_index(drop=True)


def shared_games(ds: Dataset, a: pd.DataFrame, b: pd.DataFrame) -> list[str]:
    ga = set(a["game_id"])
    gb = set(b["game_id"])
    common = ga & gb
    return [ds.games.loc[g, "name_cn"] for g in common if g in ds.games.index]


def shared_tags(ds: Dataset, vec_a: np.ndarray, vec_b: np.ndarray, n: int = 3) -> list[str]:
    both = np.minimum(vec_a, vec_b)
    if not np.any(both):
        return []
    idx = np.argsort(both)[::-1][:n]
    return [ds.tag_vocab[i] for i in idx if both[i] > 0]


def match_reasons(ds: Dataset, profile: Profile, other_id: str, n: int = 3) -> str:
    other_vec = ds.V[ds.member_pos[other_id]]
    tags = shared_tags(ds, profile.vec, other_vec, n=n)
    games = shared_games(ds, profile.interests, ds.member_interests(other_id))
    parts = []
    if tags:
        parts.append("共同偏好：" + "、".join(tags))
    if games:
        parts.append("都标记过《" + "》《".join(games[:2]) + "》")
    if not parts:
        parts.append("兴趣向量接近，但共同标签较少，可尝试互相介绍一款入坑作")
    return "；".join(parts)


def similarity_matrix(ds: Dataset, member_ids: list[str]) -> np.ndarray:
    idx = [ds.member_pos[m] for m in member_ids]
    sub = ds.V[idx]
    return sub @ sub.T


def recommend(
    ds: Dataset,
    profile: Profile,
    top_n: int = 8,
    max_weight: float = 5.0,
    max_time: int = 240,
    min_players: int = 1,
    max_players: int = 20,
) -> pd.DataFrame:
    """基于内容的推荐：成员向量 × 游戏向量。"""
    if not np.any(profile.vec):
        return pd.DataFrame()

    scores = ds.G @ profile.vec
    played = set(profile.interests["game_id"])

    games = ds.games.copy()
    games["score"] = scores
    mask = (
        (~games.index.isin(played))
        & (games["weight"] <= max_weight)
        & (games["play_time"] <= max_time)
        & (games["min_players"] <= max_players)
        & (games["max_players"] >= min_players)
    )
    cand = games[mask].copy()
    if cand.empty:
        return pd.DataFrame()

    cold = profile.cold_start
    if cold:
        # 冷启动：内容相似度 + 社团热度 + 口碑，避免只推小众重策
        pop = ds.popularity.reindex(cand.index).fillna(0).astype(float)
        pop = pop / pop.max() if pop.max() > 0 else pop
        cand["score"] = (
            0.55 * cand["score"]
            + 0.30 * pop
            + 0.15 * ((cand["rating"] - 5.0) / 3.6).clip(0, 1)
        )

    cand = cand.sort_values(["score", "rating"], ascending=False).head(top_n)
    cand["rank"] = range(1, len(cand) + 1)
    cand["reason"] = [explain_recommendation(ds, profile, gid) for gid in cand.index]
    return cand.reset_index(drop=True)


def explain_recommendation(ds: Dataset, profile: Profile, game_id: str) -> str:
    gtags = ds.game_tags.get(game_id, [])
    weight_map = dict(zip(profile.tags["tag"], profile.tags["weight"]))
    ranked = sorted(
        [t for t in gtags if t in weight_map],
        key=lambda t: weight_map[t], reverse=True,
    )[:3]
    if ranked:
        return "契合你的「" + "、".join(ranked) + "」偏好"
    return "补充探索：与你现有偏好互补的新类型"


def newcomer_picks(ds: Dataset, profile: Profile, n: int = 3) -> pd.DataFrame:
    """新人引导：轻量、短时长、口碑好的入门桌游。"""
    cand = ds.games[
        (ds.games["weight"] <= 2.2)
        & (ds.games["play_time"] <= 60)
        & (ds.games["rating"] >= 7.0)
    ].copy()
    if cand.empty:
        return cand
    played = set(profile.interests["game_id"])
    cand = cand[~cand.index.isin(played)]
    scores = ds.G @ profile.vec if np.any(profile.vec) else np.zeros(len(ds.game_ids))
    cand["score"] = scores[[ds.game_pos[g] for g in cand.index]]
    # 有画像时按契合度，完全空白时按口碑
    if not np.any(profile.vec):
        cand = cand.sort_values(["rating", "weight"], ascending=[False, True])
    else:
        cand = cand.sort_values(["score", "rating"], ascending=False)
    cand["reason"] = [
        f"复杂度 {r.weight:.1f}，约 {int(r.play_time)} 分钟，{int(r.best_players)} 人最佳"
        for r in cand.itertuples()
    ]
    return cand.head(n).reset_index(drop=True)


def weekly_trend(ds: Dataset) -> pd.DataFrame:
    counts = (
        ds.checkins.groupby("activity_id").size()
        .rename("attendance").reset_index()
        .merge(ds.activities[["activity_id", "date", "week_no", "theme"]], on="activity_id")
    )
    counts["date"] = pd.to_datetime(counts["date"])
    counts = counts.sort_values("date").reset_index(drop=True)
    counts["rolling"] = counts["attendance"].rolling(3, min_periods=1).mean()
    return counts


def popularity_table(ds: Dataset) -> pd.DataFrame:
    df = ds.games.copy()
    df["popularity"] = ds.popularity.reindex(df.index).values
    df["plays"] = ds.plays.reindex(df.index).values
    df["heat"] = ds.heat.reindex(df.index).values
    return df.sort_values("heat", ascending=False)


def club_summary(ds: Dataset, profiles: dict[str, Profile]) -> dict[str, float]:
    sims = []
    for mid, p in profiles.items():
        if p.count < 2:
            continue
        cand = similarity_to_members(ds, p.vec, exclude=mid)
        if not cand.empty:
            sims.append(float(cand.iloc[0]["sim"]))
    return {
        "avg_top_sim": float(np.mean(sims)) if sims else 0.0,
        "avg_interests": float(len(ds.interests) / max(len(ds.members), 1)),
        "coverage": float(ds.popularity.gt(0).mean()),
        "avg_weight": float(ds.games["weight"].mean()),
    }


# ---------------------------------------------------------------------------
# 离线评估：时间留出法
# ---------------------------------------------------------------------------
@dataclass
class EvalResult:
    per_user: pd.DataFrame
    summary: pd.DataFrame
    holdout_size: int


def _dcg(hit_positions: list[int]) -> float:
    return sum(1.0 / math.log2(pos + 2) for pos in hit_positions)


def evaluate_recommender(ds: Dataset, holdout: int = 5) -> EvalResult:
    """按时间切分：每位成员最近 holdout 条兴趣做测试，其余做训练。

    - P@5：推荐 5 款中命中测试集的比例 = 命中数 / 5
    - R@5：命中的测试兴趣 / 测试兴趣总数
    - NDCG@5：DCG / IDCG，命中越靠前越高
    同时计算“热度榜”基线的同样指标，用于说明内容推荐是否真的更好。
    """
    # 离线评估固定使用首批 68 款演示桌游。这里重建一个只含演示目录的视图，
    # 让标签词表、相似度矩阵与候选顺序都与目录扩充前完全一致，保证已发布的
    # P@5 / R@5 / NDCG@5 不因清单变动而漂移。
    demo_games = ds.games[ds.games.index < DEMO_CATALOG_LIMIT]
    if len(demo_games) < len(ds.games):
        ds = build_dataset(
            demo_games, ds.members, ds.interests, ds.activities, ds.checkins,
        )
    pop_rank = ds.popularity.sort_values(ascending=False).index.tolist()
    rows = []

    for mid, recs in ds.interests.groupby("member_id"):
        recs = recs.sort_values("recorded_at")
        if len(recs) < holdout + 3:
            continue
        train = recs.iloc[:-holdout]
        test = recs.iloc[-holdout:]
        test_ids = set(test["game_id"])

        vec = np.zeros(len(ds.tag_vocab), dtype=float)
        for _, rec in train.iterrows():
            vec += float(rec["interest"]) * ds.G[ds.game_pos[rec["game_id"]]]
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm

        scores = ds.G @ vec
        played = set(train["game_id"])
        order = [
            gid for gid in np.argsort(scores)[::-1]
            if ds.game_ids[gid] not in played
        ][:5]
        top5 = [ds.game_ids[i] for i in order]

        base5 = [g for g in pop_rank if g not in played][:5]

        def metrics(top: list[str]) -> tuple[float, float, float, int]:
            hits = [i for i, gid in enumerate(top) if gid in test_ids]
            p = len(hits) / 5.0
            r = len(hits) / len(test_ids)
            idcg = _dcg(list(range(min(len(test_ids), 5))))
            ndcg = _dcg(hits) / idcg if idcg > 0 else 0.0
            return p, r, ndcg, len(hits)

        p, r, ndcg, hits = metrics(top5)
        bp, br, bndcg, bhits = metrics(base5)
        rows.append({
            "member_id": mid,
            "name": ds.members.loc[mid, "name"],
            "archetype": ds.members.loc[mid, "archetype"],
            "train_n": len(train),
            "test_n": len(test_ids),
            "hits": hits,
            "P@5": p, "R@5": r, "NDCG@5": ndcg,
            "base_hits": bhits,
            "base_P@5": bp, "base_R@5": br, "base_NDCG@5": bndcg,
        })

    per_user = pd.DataFrame(rows)
    if per_user.empty:
        summary = pd.DataFrame()
    else:
        summary = pd.DataFrame({
            "内容推荐": {
                "P@5": per_user["P@5"].mean(),
                "R@5": per_user["R@5"].mean(),
                "NDCG@5": per_user["NDCG@5"].mean(),
            },
            "热度榜基线": {
                "P@5": per_user["base_P@5"].mean(),
                "R@5": per_user["base_R@5"].mean(),
                "NDCG@5": per_user["base_NDCG@5"].mean(),
            },
        })
    return EvalResult(per_user=per_user, summary=summary, holdout_size=holdout)


def network_layout(ds: Dataset, ids: list[str] | None = None) -> tuple[np.ndarray, list[str]]:
    """用 PCA 把成员兴趣向量投影到二维，作为同好网络布局。

    没有引入 networkx：对兴趣矩阵做一次 SVD 就能得到稳定、可复现的坐标。
    """
    ids = ids or ds.member_ids
    idx = [ds.member_pos[m] for m in ids]
    X = ds.V[idx]
    Xc = X - X.mean(axis=0, keepdims=True)
    if Xc.size == 0:
        return np.zeros((len(ids), 2)), ids
    U, S, Vt = np.linalg.svd(Xc, full_matrices=False)
    coords = Xc @ Vt[:2].T
    scale = np.abs(coords).max()
    if scale > 0:
        coords = coords / scale
    return coords, ids


def network_edges(ds: Dataset, ids: list[str], top_k: int = 3, threshold: float = 0.45) -> list[tuple[int, int, float]]:
    mat = similarity_matrix(ds, ids)
    edges = []
    for i in range(len(ids)):
        for j in np.argsort(mat[i])[::-1]:
            if i == j:
                continue
            if mat[i, j] < threshold:
                break
            if (min(i, j), max(i, j)) not in {(a, b) for a, b, _ in edges}:
                edges.append((i, int(j), float(mat[i, j])))
            if sum(1 for a, b, _ in edges if a == i or b == i) >= top_k:
                break
    return edges


def interest_tag_counts(ds: Dataset, ids: list[str] | None = None) -> pd.Series:
    """按兴趣程度加权的机制频次，用于环形图。"""
    ids = ids or ds.member_ids
    counter: dict[str, float] = {}
    for mid in ids:
        recs = ds.member_interests(mid)
        for _, rec in recs.iterrows():
            for t in ds.games.loc[rec["game_id"], "mechanism_list"]:
                counter[t] = counter.get(t, 0) + float(rec["interest"])
    return pd.Series(counter).sort_values(ascending=False)
