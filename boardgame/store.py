# -*- coding: utf-8 -*-
"""实操数据仓库（SQLite）。

设计目标：把「课程案例演示数据」和「社团实际录入数据」彻底分开。

- 演示数据：``data/members.csv``、``interests.csv`` 等随仓库分发的只读 CSV；
- 实操数据：本模块管理的 ``data/live/live.sqlite3``，由应用运行时写入，
  已被 ``.gitignore`` 忽略，不会污染仓库，也不会上传到 GitHub。

两套数据使用完全相同的字段结构，分析层只需换一个 Dataset 数据源即可，
从而保证「演示口径」和「实操口径」的指标可以直接对比。
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date as _date
from pathlib import Path

import pandas as pd

from .config import DATA_DIR
from .data import (
    ACTIVITY_COLUMNS, CHECKIN_COLUMNS, INTEREST_COLUMNS, MEMBER_COLUMNS,
)

LIVE_DIR = DATA_DIR / "live"
DB_PATH = LIVE_DIR / "live.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    member_id   TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    archetype   TEXT DEFAULT '未分类',
    role        TEXT DEFAULT '成员',
    grade       TEXT DEFAULT '—',
    joined_week INTEGER DEFAULT 1,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS interests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id   TEXT NOT NULL,
    game_id     TEXT NOT NULL,
    interest    INTEGER NOT NULL CHECK (interest BETWEEN 1 AND 5),
    recorded_at TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    UNIQUE (member_id, game_id)
);
CREATE TABLE IF NOT EXISTS activities (
    activity_id TEXT PRIMARY KEY,
    date        TEXT NOT NULL,
    week_no     INTEGER NOT NULL,
    theme       TEXT,
    game_id     TEXT,
    game_name   TEXT,
    location    TEXT,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checkins (
    activity_id TEXT NOT NULL,
    member_id   TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    PRIMARY KEY (activity_id, member_id)
);
"""


# ---------------------------------------------------------------------------
# 连接与建表
# ---------------------------------------------------------------------------
@contextmanager
def connect():
    LIVE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def _now() -> str:
    return pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")


def _today() -> str:
    return _date.today().isoformat()


def _next_id(conn: sqlite3.Connection, table: str, column: str, prefix: str) -> str:
    rows = conn.execute(f"SELECT {column} FROM {table}").fetchall()
    numbers = []
    for row in rows:
        value = str(row[0])
        if value.startswith(prefix) and value[len(prefix):].isdigit():
            numbers.append(int(value[len(prefix):]))
    return f"{prefix}{max(numbers, default=0) + 1:02d}"


# ---------------------------------------------------------------------------
# 读取
# ---------------------------------------------------------------------------
def members_frame() -> pd.DataFrame:
    with connect() as conn:
        df = pd.read_sql_query(
            "SELECT member_id, name, archetype, role, grade, joined_week "
            "FROM members ORDER BY member_id", conn)
    return df.reindex(columns=MEMBER_COLUMNS)


def interests_frame() -> pd.DataFrame:
    with connect() as conn:
        df = pd.read_sql_query(
            "SELECT member_id, game_id, interest, recorded_at "
            "FROM interests ORDER BY recorded_at, id", conn)
    return df.reindex(columns=INTEREST_COLUMNS)


def activities_frame() -> pd.DataFrame:
    with connect() as conn:
        df = pd.read_sql_query(
            "SELECT activity_id, date, week_no, theme, game_id, game_name, location "
            "FROM activities ORDER BY date, activity_id", conn)
    return df.reindex(columns=ACTIVITY_COLUMNS)


def checkins_frame() -> pd.DataFrame:
    with connect() as conn:
        df = pd.read_sql_query(
            "SELECT activity_id, member_id FROM checkins ORDER BY activity_id, member_id",
            conn)
    return df.reindex(columns=CHECKIN_COLUMNS)


def counts() -> dict[str, int]:
    with connect() as conn:
        return {
            "members": conn.execute("SELECT COUNT(*) FROM members").fetchone()[0],
            "interests": conn.execute("SELECT COUNT(*) FROM interests").fetchone()[0],
            "activities": conn.execute("SELECT COUNT(*) FROM activities").fetchone()[0],
            "checkins": conn.execute("SELECT COUNT(*) FROM checkins").fetchone()[0],
        }


def is_empty() -> bool:
    return counts()["members"] == 0


def member_exists(member_id: str) -> bool:
    with connect() as conn:
        return conn.execute(
            "SELECT 1 FROM members WHERE member_id = ?", (member_id,)
        ).fetchone() is not None


def last_updated() -> str | None:
    """返回最近一次写入时间（四张表取最大值）。"""
    with connect() as conn:
        rows = conn.execute(
            "SELECT MAX(created_at) FROM members UNION ALL "
            "SELECT MAX(created_at) FROM interests UNION ALL "
            "SELECT MAX(created_at) FROM activities UNION ALL "
            "SELECT MAX(created_at) FROM checkins"
        ).fetchall()
    stamps = [r[0] for r in rows if r[0]]
    return max(stamps) if stamps else None


def fingerprint() -> str:
    """实操库指纹：用于让 Streamlit 缓存随数据库变化自动失效。

    覆盖「应用内写入」和「直接改库 / 从云端拉取」两类改动。
    """
    try:
        stat = DB_PATH.stat()
        base = f"{stat.st_mtime_ns}-{stat.st_size}"
    except FileNotFoundError:
        base = "none"
    counts_ = counts()
    return base + "-" + "-".join(str(counts_[k]) for k in
                                 ("members", "interests", "activities", "checkins"))


# ---------------------------------------------------------------------------
# 写入：成员
# ---------------------------------------------------------------------------
def add_member(name: str, archetype: str = "未分类", role: str = "成员",
               grade: str = "—", joined_week: int = 1) -> str:
    name = (name or "").strip()
    if not name:
        raise ValueError("姓名不能为空")
    with connect() as conn:
        member_id = _next_id(conn, "members", "member_id", "L")
        conn.execute(
            "INSERT INTO members (member_id, name, archetype, role, grade, "
            "joined_week, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (member_id, name, archetype, role, grade, int(joined_week), _now()),
        )
    return member_id


def update_member(member_id: str, **fields) -> None:
    allowed = {k: v for k, v in fields.items()
               if k in {"name", "archetype", "role", "grade", "joined_week"}}
    if not allowed:
        return
    assignment = ", ".join(f"{k} = ?" for k in allowed)
    with connect() as conn:
        conn.execute(
            f"UPDATE members SET {assignment} WHERE member_id = ?",
            (*allowed.values(), member_id),
        )


def delete_member(member_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM interests WHERE member_id = ?", (member_id,))
        conn.execute("DELETE FROM checkins WHERE member_id = ?", (member_id,))
        conn.execute("DELETE FROM members WHERE member_id = ?", (member_id,))


# ---------------------------------------------------------------------------
# 写入：兴趣
# ---------------------------------------------------------------------------
def add_interest(member_id: str, game_id: str, interest: int,
                 recorded_at: str | None = None) -> None:
    interest = int(interest)
    if interest < 1 or interest > 5:
        raise ValueError("兴趣程度必须在 1–5 之间")
    with connect() as conn:
        conn.execute(
            "INSERT INTO interests (member_id, game_id, interest, recorded_at, created_at) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT (member_id, game_id) DO UPDATE SET "
            "interest = excluded.interest, recorded_at = excluded.recorded_at, "
            "created_at = excluded.created_at",
            (member_id, game_id, interest, recorded_at or _today(), _now()),
        )


def add_interests(member_id: str, games: dict[str, int],
                  recorded_at: str | None = None) -> int:
    for game_id, level in games.items():
        add_interest(member_id, game_id, level, recorded_at)
    return len(games)


def delete_interest(member_id: str, game_id: str) -> None:
    with connect() as conn:
        conn.execute(
            "DELETE FROM interests WHERE member_id = ? AND game_id = ?",
            (member_id, game_id),
        )


def clear_interests(member_id: str | None = None) -> None:
    with connect() as conn:
        if member_id is None:
            conn.execute("DELETE FROM interests")
        else:
            conn.execute("DELETE FROM interests WHERE member_id = ?", (member_id,))


# ---------------------------------------------------------------------------
# 写入：活动与签到
# ---------------------------------------------------------------------------
def add_activity(date: str, theme: str, game_id: str | None = None,
                 game_name: str | None = None, location: str = "",
                 week_no: int | None = None) -> str:
    with connect() as conn:
        activity_id = _next_id(conn, "activities", "activity_id", "A")
        if week_no is None:
            first = conn.execute("SELECT MIN(date) FROM activities").fetchone()[0]
            if not first:
                week_no = 1
            else:
                delta = (pd.Timestamp(date) - pd.Timestamp(first)).days
                week_no = max(1, delta // 7 + 1)
        conn.execute(
            "INSERT INTO activities (activity_id, date, week_no, theme, game_id, "
            "game_name, location, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (activity_id, date, int(week_no), theme, game_id, game_name,
             location, _now()),
        )
    return activity_id


def delete_activity(activity_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM checkins WHERE activity_id = ?", (activity_id,))
        conn.execute("DELETE FROM activities WHERE activity_id = ?", (activity_id,))


def add_checkin(activity_id: str, member_id: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO checkins (activity_id, member_id, created_at) "
            "VALUES (?, ?, ?)",
            (activity_id, member_id, _now()),
        )


def set_checkins(activity_id: str, member_ids: list[str]) -> int:
    with connect() as conn:
        conn.execute("DELETE FROM checkins WHERE activity_id = ?", (activity_id,))
        for member_id in member_ids:
            conn.execute(
                "INSERT OR IGNORE INTO checkins (activity_id, member_id, created_at) "
                "VALUES (?, ?, ?)",
                (activity_id, member_id, _now()),
            )
    return len(member_ids)


def delete_checkin(activity_id: str, member_id: str) -> None:
    with connect() as conn:
        conn.execute(
            "DELETE FROM checkins WHERE activity_id = ? AND member_id = ?",
            (activity_id, member_id),
        )


# ---------------------------------------------------------------------------
# 快照：本地 JSON 备份 / 云端同步共用
# ---------------------------------------------------------------------------
def _records(df: pd.DataFrame) -> list[dict]:
    clean = df.astype(object).where(pd.notna(df), None)
    return clean.to_dict("records")


def export_snapshot() -> dict:
    return {
        "version": 1,
        "exported_at": _now(),
        "members": _records(members_frame()),
        "interests": _records(interests_frame()),
        "activities": _records(activities_frame()),
        "checkins": _records(checkins_frame()),
    }


def import_snapshot(snapshot: dict, replace: bool = True) -> dict[str, int]:
    """把快照写回本地库；replace=True 时先清空（默认）。"""
    if not isinstance(snapshot, dict):
        raise ValueError("快照格式不正确：需要 JSON 对象")
    members = pd.DataFrame(snapshot.get("members") or [],
                           columns=MEMBER_COLUMNS)
    interests = pd.DataFrame(snapshot.get("interests") or [],
                             columns=INTEREST_COLUMNS)
    activities = pd.DataFrame(snapshot.get("activities") or [],
                              columns=ACTIVITY_COLUMNS)
    checkins = pd.DataFrame(snapshot.get("checkins") or [],
                            columns=CHECKIN_COLUMNS)

    with connect() as conn:
        if replace:
            conn.execute("DELETE FROM checkins")
            conn.execute("DELETE FROM activities")
            conn.execute("DELETE FROM interests")
            conn.execute("DELETE FROM members")
        for row in members.to_dict("records"):
            conn.execute(
                "INSERT OR REPLACE INTO members (member_id, name, archetype, role, "
                "grade, joined_week, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (row["member_id"], row["name"], row.get("archetype") or "未分类",
                 row.get("role") or "成员", row.get("grade") or "—",
                 int(row.get("joined_week") or 1), _now()),
            )
        for row in interests.to_dict("records"):
            conn.execute(
                "INSERT OR REPLACE INTO interests (member_id, game_id, interest, "
                "recorded_at, created_at) VALUES (?, ?, ?, ?, ?)",
                (row["member_id"], row["game_id"], int(row["interest"]),
                 str(row["recorded_at"]), _now()),
            )
        for row in activities.to_dict("records"):
            conn.execute(
                "INSERT OR REPLACE INTO activities (activity_id, date, week_no, theme, "
                "game_id, game_name, location, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (row["activity_id"], str(row["date"]), int(row.get("week_no") or 1),
                 row.get("theme"), row.get("game_id"), row.get("game_name"),
                 row.get("location"), _now()),
            )
        for row in checkins.to_dict("records"):
            conn.execute(
                "INSERT OR IGNORE INTO checkins (activity_id, member_id, created_at) "
                "VALUES (?, ?, ?)",
                (row["activity_id"], row["member_id"], _now()),
            )
    return counts()


def clear_all() -> None:
    with connect() as conn:
        conn.execute("DELETE FROM checkins")
        conn.execute("DELETE FROM activities")
        conn.execute("DELETE FROM interests")
        conn.execute("DELETE FROM members")


def snapshot_json(snapshot: dict | None = None) -> str:
    return json.dumps(snapshot or export_snapshot(), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    print("live db:", DB_PATH)
    print(counts())
