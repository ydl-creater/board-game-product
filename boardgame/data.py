# -*- coding: utf-8 -*-
"""数据加载与特征矩阵构建。

数据契约（与开题报告 5.2 表 5-1 对应）：
- boardgames.csv：名称 / 机制 / 类型 / 复杂度 / 人数 / 时长 / 评分
- members.csv：成员基础信息
- interests.csv：成员ID / 游戏ID / 兴趣程度 / 录入时间
- activities.csv + checkins.csv：活动ID / 日期 / 参与成员 / 游戏ID

所有游戏特征都来自这两列标签（机制 Mechanism、类型 Category），
把它们展开成 0/1 矩阵，就得到后续画像与相似度计算的输入。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .config import DATA_DIR

MECH_WEIGHT = 1.0
CAT_WEIGHT = 0.55


@dataclass
class Dataset:
    games: pd.DataFrame
    members: pd.DataFrame
    interests: pd.DataFrame
    activities: pd.DataFrame
    checkins: pd.DataFrame
    game_ids: list[str]
    game_pos: dict[str, int]
    member_ids: list[str]
    member_pos: dict[str, int]
    tag_vocab: list[str]
    mech_vocab: list[str]
    cat_vocab: list[str]
    tag_kind: dict[str, str]
    G: np.ndarray                       # 游戏 × 标签，已按行做 L2 归一化
    V: np.ndarray                       # 成员 × 标签，已按行做 L2 归一化
    popularity: pd.Series               # 游戏热度（兴趣加权）
    plays: pd.Series                    # 活动出场次数
    heat: pd.Series                     # 综合热度
    game_tags: dict[str, list[str]] = field(default_factory=dict)

    # ---- 便捷查询 ----
    def game(self, game_id: str) -> pd.Series:
        return self.games.loc[game_id]

    def member(self, member_id: str) -> pd.Series:
        return self.members.loc[member_id]

    def member_name(self, member_id: str) -> str:
        if member_id == "GUEST":
            return "访客"
        return str(self.members.loc[member_id, "name"])

    def member_interests(self, member_id: str) -> pd.DataFrame:
        if member_id == "GUEST":
            return self.interests.iloc[0:0].copy()
        return self.interests[self.interests["member_id"] == member_id].copy()

    def mechanic_names(self) -> list[str]:
        return self.mech_vocab

    def category_names(self) -> list[str]:
        return self.cat_vocab

    def tag_vector(self, tags: list[str]) -> np.ndarray:
        vec = np.zeros(len(self.tag_vocab), dtype=float)
        for tag in tags:
            if tag in self.tag_kind:
                idx = self.tag_vocab.index(tag)
                vec[idx] = max(vec[idx], MECH_WEIGHT if self.tag_kind[tag] == "机制" else CAT_WEIGHT)
        norm = np.linalg.norm(vec)
        return vec / norm if norm > 0 else vec

    def tag_kind_list(self) -> list[str]:
        return [self.tag_kind[t] for t in self.tag_vocab]


def _split(value: object) -> list[str]:
    if pd.isna(value):
        return []
    return [x.strip() for x in str(value).split("|") if x.strip()]


INTEREST_COLUMNS = ["member_id", "game_id", "interest", "recorded_at"]
MEMBER_COLUMNS = ["member_id", "name", "archetype", "role", "grade", "joined_week"]
ACTIVITY_COLUMNS = ["activity_id", "date", "week_no", "theme", "game_id", "game_name", "location"]
CHECKIN_COLUMNS = ["activity_id", "member_id"]


@lru_cache(maxsize=1)
def load_games() -> pd.DataFrame:
    """读取并解析桌游元数据（演示与实操两套数据共用）。"""
    games = pd.read_csv(DATA_DIR / "boardgames.csv", encoding="utf-8-sig")
    games["mechanism_list"] = games["mechanisms"].map(_split)
    games["category_list"] = games["categories"].map(_split)
    games["all_tags"] = games.apply(
        lambda r: r["mechanism_list"] + r["category_list"], axis=1
    )
    return games.set_index("game_id", drop=False)


@lru_cache(maxsize=1)
def load_dataset() -> Dataset:
    """演示数据集：data/ 下随仓库分发的 CSV，只读。"""
    members = pd.read_csv(DATA_DIR / "members.csv", encoding="utf-8-sig")
    interests = pd.read_csv(DATA_DIR / "interests.csv", encoding="utf-8-sig")
    activities = pd.read_csv(DATA_DIR / "activities.csv", encoding="utf-8-sig")
    checkins = pd.read_csv(DATA_DIR / "checkins.csv", encoding="utf-8-sig")
    return build_dataset(load_games(), members, interests, activities, checkins)


def build_dataset(
    games: pd.DataFrame,
    members: pd.DataFrame,
    interests: pd.DataFrame,
    activities: pd.DataFrame,
    checkins: pd.DataFrame,
) -> Dataset:
    """把「游戏元数据 + 四张业务表」装配成分析用的 Dataset。

    演示数据与实操数据都走这一条路径，保证两套数据的计算口径完全一致。
    """
    games = games.set_index("game_id", drop=False) if "game_id" in games.columns else games
    members = members.set_index("member_id", drop=False) if "member_id" in members.columns else members
    interests = interests.reindex(columns=INTEREST_COLUMNS)
    activities = activities.reindex(columns=ACTIVITY_COLUMNS)
    checkins = checkins.reindex(columns=CHECKIN_COLUMNS)

    mech_counts: dict[str, int] = {}
    cat_counts: dict[str, int] = {}
    for _, row in games.iterrows():
        for t in row["mechanism_list"]:
            mech_counts[t] = mech_counts.get(t, 0) + 1
        for t in row["category_list"]:
            cat_counts[t] = cat_counts.get(t, 0) + 1

    mech_vocab = [t for t, _ in sorted(mech_counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    cat_vocab = [
        t for t, _ in sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if t not in mech_counts
    ]
    tag_vocab = mech_vocab + cat_vocab
    tag_kind = {t: "机制" for t in mech_vocab} | {t: "类型" for t in cat_vocab}
    tag_index = {t: i for i, t in enumerate(tag_vocab)}

    G = np.zeros((len(games), len(tag_vocab)), dtype=float)
    game_ids = list(games.index)
    for i, gid in enumerate(game_ids):
        row = games.loc[gid]
        for t in row["mechanism_list"]:
            G[i, tag_index[t]] = MECH_WEIGHT
        for t in row["category_list"]:
            if t in tag_index:
                G[i, tag_index[t]] = max(G[i, tag_index[t]], CAT_WEIGHT)
    norms = np.linalg.norm(G, axis=1, keepdims=True)
    G = G / np.where(norms == 0, 1, norms)

    member_ids = list(members.index)
    V = np.zeros((len(members), len(tag_vocab)), dtype=float)
    for j, mid in enumerate(member_ids):
        recs = interests[interests["member_id"] == mid]
        if recs.empty:
            continue
        vec = np.zeros(len(tag_vocab), dtype=float)
        for _, rec in recs.iterrows():
            gid = rec["game_id"]
            if gid not in games.index:
                continue
            vec += float(rec["interest"]) * G[game_ids.index(gid)]
        norm = np.linalg.norm(vec)
        if norm > 0:
            V[j] = vec / norm

    popularity = (
        interests.groupby("game_id")["interest"].sum()
        .reindex(game_ids, fill_value=0).astype(float)
    )
    played = checkins.merge(
        activities[["activity_id", "game_id"]], on="activity_id", how="left"
    )
    plays = (
        played.groupby("game_id").size()
        .reindex(game_ids, fill_value=0).astype(float)
    )
    heat = popularity + 2.0 * plays

    game_tags = {gid: list(games.loc[gid, "all_tags"]) for gid in game_ids}

    return Dataset(
        games=games,
        members=members,
        interests=interests,
        activities=activities,
        checkins=checkins,
        game_ids=game_ids,
        game_pos={g: i for i, g in enumerate(game_ids)},
        member_ids=member_ids,
        member_pos={m: i for i, m in enumerate(member_ids)},
        tag_vocab=tag_vocab,
        mech_vocab=mech_vocab,
        cat_vocab=cat_vocab,
        tag_kind=tag_kind,
        G=G,
        V=V,
        popularity=popularity,
        plays=plays,
        heat=heat,
        game_tags=game_tags,
    )


def build_live_dataset() -> Dataset:
    """实操数据集：data/live/live.sqlite3 里的真实录入，游戏元数据与演示集共用。"""
    from . import store  # 延迟导入，避免与 store 的字段定义互相依赖

    return build_dataset(
        load_games(),
        store.members_frame(),
        store.interests_frame(),
        store.activities_frame(),
        store.checkins_frame(),
    )


if __name__ == "__main__":
    ds = load_dataset()
    print(f"games={len(ds.games)} members={len(ds.members)} tags={len(ds.tag_vocab)}")
    print("top heat:", ds.heat.sort_values(ascending=False).head().to_dict())
    print("G shape", ds.G.shape, "V shape", ds.V.shape)
