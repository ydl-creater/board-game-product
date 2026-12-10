# -*- coding: utf-8 -*-
"""云端同步：把实操数据快照推到 Supabase（PostgREST）或从云端拉回。

为什么用「整份快照」而不是逐行同步：
- 实操数据规模很小（几百到几千行），一次请求就够；
- 只需在云端建一张表（id / payload / updated_at），不需要为四张业务表
  分别建表和维护外键；
- 离线时仍可用本地 SQLite，联网后再推送，不会阻塞录入。

局限（必须在 README 里讲清楚）：这是「单写者 + 最后写入覆盖」模型。
多人同时编辑同一份数据时，后推送的会覆盖先推送的；如果需要真正的多人协作，
应改用带行级锁的数据库（如 Postgres 直连）或把写入拆成行级 API。

配置优先级：``st.secrets["cloud"]`` > 环境变量。

    # .streamlit/secrets.toml
    [cloud]
    url = "https://xxxx.supabase.co"
    key = "eyJhbGciOi..."      # anon / service_role key
    table = "boardgame_sync"
    auto = true                # 写入后自动推送
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

import requests

from . import store

TIMEOUT = 20
DEFAULT_TABLE = "boardgame_sync"
ROW_ID = "live"


def load_config() -> dict | None:
    """读取云端配置；没有配置或配置不完整时返回 None。"""
    cfg: dict = {}
    try:
        import streamlit as st

        section = st.secrets.get("cloud") if hasattr(st, "secrets") else None
        if section:
            cfg = {k: section[k] for k in section}
    except Exception:
        cfg = {}

    if not cfg:
        url = os.environ.get("BGSYNC_URL")
        key = os.environ.get("BGSYNC_KEY")
        if url and key:
            cfg = {
                "url": url,
                "key": key,
                "table": os.environ.get("BGSYNC_TABLE", DEFAULT_TABLE),
                "auto": os.environ.get("BGSYNC_AUTO", "0") in {"1", "true", "yes"},
            }

    url = str(cfg.get("url") or "").strip().rstrip("/")
    key = str(cfg.get("key") or "").strip()
    if not url or not key:
        return None
    return {
        "url": url,
        "key": key,
        "table": str(cfg.get("table") or DEFAULT_TABLE),
        "auto": bool(cfg.get("auto", False)),
    }


def _headers(cfg: dict, extra: dict | None = None) -> dict:
    headers = {
        "apikey": cfg["key"],
        "Authorization": f"Bearer {cfg['key']}",
        "Content-Type": "application/json",
    }
    if extra:
        headers.update(extra)
    return headers


def _endpoint(cfg: dict) -> str:
    return f"{cfg['url']}/rest/v1/{cfg['table']}"


def _error_text(resp: requests.Response) -> str:
    text = (resp.text or "").strip().replace("\n", " ")
    return f"HTTP {resp.status_code}: {text[:240]}"


def test_connection(cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    if not cfg:
        return {"ok": False, "message": "尚未配置云端地址与密钥"}
    try:
        resp = requests.get(
            _endpoint(cfg),
            headers=_headers(cfg),
            params={"select": "id,updated_at", "limit": 1},
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        return {"ok": False, "message": f"网络不可达：{exc}"}
    if resp.status_code >= 400:
        hint = "（表可能还没建，请先执行 README 里的建表 SQL）" \
            if resp.status_code in (404, 400) else ""
        return {"ok": False, "message": _error_text(resp) + hint}
    return {"ok": True, "message": "连接正常"}


def push(cfg: dict | None = None, snapshot: dict | None = None) -> dict:
    cfg = cfg or load_config()
    if not cfg:
        return {"ok": False, "message": "尚未配置云端地址与密钥"}
    payload = snapshot or store.export_snapshot()
    body = [{
        "id": ROW_ID,
        "payload": payload,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }]
    try:
        resp = requests.post(
            _endpoint(cfg),
            headers=_headers(cfg, {
                "Prefer": "resolution=merge-duplicates,return=minimal",
            }),
            json=body,
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        return {"ok": False, "message": f"网络不可达：{exc}"}
    if resp.status_code >= 400:
        return {"ok": False, "message": _error_text(resp)}
    return {
        "ok": True,
        "message": "已推送到云端",
        "counts": {
            "members": len(payload.get("members", [])),
            "interests": len(payload.get("interests", [])),
            "activities": len(payload.get("activities", [])),
            "checkins": len(payload.get("checkins", [])),
        },
    }


def pull(cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    if not cfg:
        return {"ok": False, "message": "尚未配置云端地址与密钥"}
    try:
        resp = requests.get(
            _endpoint(cfg),
            headers=_headers(cfg),
            params={"id": f"eq.{ROW_ID}", "select": "payload,updated_at"},
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        return {"ok": False, "message": f"网络不可达：{exc}"}
    if resp.status_code >= 400:
        return {"ok": False, "message": _error_text(resp)}
    rows = resp.json() or []
    if not rows:
        return {"ok": False, "message": "云端还没有快照，请先推送一次"}
    row = rows[0]
    snapshot = row.get("payload") or {}
    if not isinstance(snapshot, dict) or "members" not in snapshot:
        return {"ok": False, "message": "云端快照格式不正确"}
    counts = store.import_snapshot(snapshot, replace=True)
    return {
        "ok": True,
        "message": "已从云端恢复到本地",
        "updated_at": row.get("updated_at"),
        "counts": counts,
    }
