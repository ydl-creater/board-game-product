# -*- coding: utf-8 -*-
"""游人聚 · 高校棋牌社桌游兴趣画像与同好匹配平台

运行：
    streamlit run app.py
"""

from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from boardgame.analytics import (
    build_profile, club_average_vector, club_summary, evaluate_recommender,
    explain_recommendation, interest_tag_counts, match_reasons, network_edges,
    network_layout, newcomer_picks, popularity_table, recommend, shared_games,
    shared_tags, similarity_matrix, similarity_to_members, tag_profile,
    weekly_trend,
)
from boardgame.charts import (
    activity_trend, bubble, donut, empty_figure, eval_bars, histogram,
    member_tag_heatmap, network, popularity_bar, radar, reco_bar,
    similarity_bar, similarity_heatmap, similarity_hist,
)
from boardgame.config import (
    ARCHETYPE_COLORS, CLUB_NAME, REPO_URL, setup_matplotlib,
)
from boardgame.data import Dataset, build_live_dataset, load_dataset
from boardgame import cloud, store

st.set_page_config(
    page_title="游人聚 · 兴趣画像与同好匹配",
    page_icon="🎲",
    layout="wide",
    initial_sidebar_state="expanded",
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@600;700&display=swap');

:root {
  --ink: #22302f;
  --muted: #6b7c7a;
  --primary: #2f6f6a;
  --accent: #e07a5f;
  --paper: #fbfaf7;
  --line: #e2e8e5;
}
.stApp { background: var(--paper); }
html, body, [class*="css"] { color: var(--ink); }
.block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1240px; }

h1, h2, h3 { letter-spacing: .01em; }
h1 { font-size: 2.05rem !important; font-weight: 700 !important; }
h2 { font-size: 1.35rem !important; margin-top: 1.4rem !important; }
h3 { font-size: 1.08rem !important; }

.brand {
  display: flex; align-items: center; gap: .6rem;
  padding: .2rem 0 .9rem 0;
}
.brand-mark {
  width: 42px; height: 42px; border-radius: 12px;
  background: linear-gradient(135deg, #2f6f6a, #77a8a2);
  color: #fff; display: flex; align-items: center; justify-content: center;
  font-size: 1.35rem; box-shadow: 0 6px 18px rgba(47,111,106,.25);
}
.brand-name { font-family: 'Noto Serif SC', serif; font-size: 1.18rem; font-weight: 700; line-height: 1.45; }
.brand-sub { color: var(--muted); font-size: .72rem; letter-spacing: .08em; line-height: 1.75; margin-top: .15rem; display: block; }

.hero {
  border-radius: 18px; padding: 1.6rem 1.8rem 1.4rem 1.8rem;
  background:
    radial-gradient(1200px 300px at 10% -10%, rgba(224,122,95,.16), transparent 55%),
    radial-gradient(900px 260px at 90% 0%, rgba(47,111,106,.18), transparent 60%),
    #ffffff;
  border: 1px solid var(--line);
  box-shadow: 0 10px 26px rgba(34,48,47,.05);
  margin-bottom: 1.1rem;
}
.hero h1 { margin: 0 0 .45rem 0 !important; line-height: 1.45 !important; }
.hero p { color: var(--muted); margin: 0; font-size: .95rem; line-height: 1.85; }
.hero .tag {
  display: inline-block; margin: .75rem .35rem 0 0; padding: .2rem .6rem;
  border-radius: 999px; font-size: .74rem; color: var(--primary);
  background: rgba(47,111,106,.09); border: 1px solid rgba(47,111,106,.15);
}

.chip {
  display: inline-block; padding: .2rem .58rem; margin: .15rem .28rem .15rem 0;
  border-radius: 999px; font-size: .78rem;
  background: rgba(47,111,106,.09); color: var(--primary);
  border: 1px solid rgba(47,111,106,.16);
}
.chip.warm { background: rgba(224,122,95,.10); color: #b9573f; border-color: rgba(224,122,95,.2); }

.note {
  border-left: 3px solid var(--primary); background: rgba(47,111,106,.05);
  padding: .7rem .9rem; border-radius: 0 8px 8px 0; color: #3f5350;
  font-size: .88rem; line-height: 1.6;
}
.card-title { font-size: .92rem; color: var(--muted); margin-bottom: .2rem; }
.card-big { font-size: 1.5rem; font-weight: 700; }
.small { color: var(--muted); font-size: .8rem; }

div[data-testid="stMetric"] {
  background: #fff; border: 1px solid var(--line); border-radius: 14px;
  padding: .7rem .9rem; box-shadow: 0 4px 14px rgba(34,48,47,.035);
}
div[data-testid="stMetricLabel"] p { color: var(--muted) !important; font-size: .78rem !important; }
div[data-testid="stMetricValue"] { color: var(--ink) !important; font-size: 1.45rem !important; }

section[data-testid="stSidebar"] {
  background: #f4f6f3; border-right: 1px solid var(--line);
}
section[data-testid="stSidebar"] .block-container { padding-top: 1.4rem; }

div[data-testid="stRadio"] label { font-size: .92rem; }
div[data-baseweb="select"] { border-radius: 10px; }

div[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; border: 1px solid var(--line); }

.stTabs [data-baseweb="tab"] { font-size: .9rem; }
hr { border-color: var(--line); }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


DATA_MODES = {
    "demo": "演示数据（课程案例）",
    "live": "实操数据（真实录入）",
}


@st.cache_resource(show_spinner=False)
def get_data(mode: str = "demo", version: int = 0, fingerprint: str = "") -> Dataset:
    """按数据源装配 Dataset；version / fingerprint 用于实操库变化时让缓存失效。"""
    return load_dataset() if mode == "demo" else build_live_dataset()


@st.cache_data(show_spinner=False)
def get_eval(mode: str = "demo", version: int = 0, fingerprint: str = "",
             holdout: int = 5):
    return evaluate_recommender(
        get_data(mode, version, fingerprint), holdout=holdout)


def bump_live() -> None:
    """实操库写入后：版本号 +1，清空数据与评估缓存。"""
    st.session_state.live_version = st.session_state.get("live_version", 0) + 1
    get_data.clear()
    get_eval.clear()


def live_mode() -> bool:
    return st.session_state.get("data_mode", "demo") == "live"


def maybe_auto_push() -> str | None:
    """配置了 auto = true 时，写入后自动推送云端；返回错误信息（成功或未配置时 None）。"""
    cfg = cloud.load_config()
    if not cfg or not cfg.get("auto"):
        return None
    result = cloud.push(cfg)
    return None if result["ok"] else result["message"]


# ---------------------------------------------------------------------------
# 会话状态
# ---------------------------------------------------------------------------
if "extras" not in st.session_state:
    st.session_state.extras = {}
if "page" not in st.session_state:
    st.session_state.page = "项目概览"
if "data_mode" not in st.session_state:
    st.session_state.data_mode = "demo"
if "live_version" not in st.session_state:
    st.session_state.live_version = 0

# 创建成员后希望自动切换身份：必须在侧边栏 selectbox 实例化之前改，
# 否则 Streamlit 会忽略对已实例化 widget 的 session_state 赋值。
if "_pending_user" in st.session_state:
    st.session_state.user = st.session_state.pop("_pending_user")

PAGES = ["项目概览", "兴趣录入", "兴趣画像", "同好匹配", "智能推荐",
         "桌游百科", "效果评估", "数据管理", "关于项目"]


def user_options() -> list[str]:
    return ["GUEST"] + ds.member_ids


def user_label(mid: str) -> str:
    if mid == "GUEST":
        return "👤 访客（自定义兴趣）"
    row = ds.members.loc[mid]
    return f"{row['name']} · {row['archetype']}"


def extras_of(mid: str) -> dict[str, int]:
    return st.session_state.extras.get(mid, {})


def profile_of(mid: str):
    # 实操模式下不使用会话里的演示试算数据，避免两种口径混在一起
    return build_profile(ds, mid, None if live_mode() else extras_of(mid))


def game_label(row) -> str:
    return (f"{row['name_cn']} · 复杂度{row['weight']:.1f}"
            f" · {int(row['min_players'])}-{int(row['max_players'])}人"
            f" · {int(row['play_time'])}分钟")


# ---------------------------------------------------------------------------
# 侧边栏
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        f"""
        <div class="brand">
          <div class="brand-mark">♟</div>
          <div>
            <div class="brand-name">游人聚</div>
            <div class="brand-sub">TABLE MEET · 兴趣画像工作台</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    mode_key = st.radio(
        "数据源", list(DATA_MODES), key="data_mode",
        format_func=lambda k: DATA_MODES[k],
        help="演示数据随仓库分发、只读；实操数据写入 data/live/live.sqlite3，"
             "可导出、可同步云端，两者分开统计，互不覆盖。",
    )
    ds = get_data(mode_key, st.session_state.live_version,
                  store.fingerprint() if mode_key == "live" else "demo")

    if st.session_state.get("user") not in user_options():
        if live_mode():
            st.session_state.user = ds.member_ids[0] if ds.member_ids else "GUEST"
        else:
            st.session_state.user = "M01"

    st.divider()
    page = st.radio("导航", PAGES, key="page", label_visibility="collapsed")
    st.divider()

    st.caption("当前体验身份")
    current_user = st.selectbox(
        "当前体验身份", user_options(), key="user",
        format_func=user_label, label_visibility="collapsed",
    )
    if current_user == "GUEST":
        hint = ("访客录入只存在当前会话、不会写入实操库；"
                "要正式采集请先在「数据管理」建成员。"
                if live_mode() else
                "访客没有历史记录，可去「兴趣录入」勾选 2-3 款游戏，"
                "体验冷启动推荐与同好匹配。")
        st.markdown(f'<div class="small">{hint}</div>', unsafe_allow_html=True)
    st.divider()

    st.caption("当前数据源规模")
    c1, c2 = st.columns(2)
    c1.metric("桌游", len(ds.games))
    c2.metric("成员", len(ds.members))
    c3, c4 = st.columns(2)
    c3.metric("兴趣记录", len(ds.interests))
    c4.metric("活动", len(ds.activities))

    if live_mode():
        counts = store.counts()
        st.markdown(
            f'<div class="small">实操库：{counts["members"]} 人 / '
            f'{counts["interests"]} 条兴趣 / {counts["activities"]} 场活动 / '
            f'{counts["checkins"]} 条签到<br>'
            f'最近写入：{store.last_updated() or "—"}<br>'
            f'云端同步：{"已配置" if cloud.load_config() else "未配置（本地保存）"}</div>',
            unsafe_allow_html=True,
        )

    st.divider()
    st.markdown(
        f'<div class="small">演示数据为课程案例：桌游元数据按 BGG 公开资料整理，'
        f'成员与兴趣记录为脱敏模拟数据；实操数据只保存在本机（或你配置的云端）。<br><br>'
        f'<a href="{REPO_URL}" target="_blank">GitHub 仓库 ↗</a></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# 通用小组件
# ---------------------------------------------------------------------------
setup_matplotlib()


def show_fig(fig: plt.Figure) -> None:
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def chips(items: list[str], warm: bool = False) -> str:
    cls = "chip warm" if warm else "chip"
    return "".join(f'<span class="{cls}">{x}</span>' for x in items)


def hero(title: str, subtitle: str, tags: list[str] | None = None) -> None:
    tag_html = ""
    if tags:
        tag_html = "".join(f'<span class="tag">{t}</span>' for t in tags)
    st.markdown(
        f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p>{tag_html}</div>',
        unsafe_allow_html=True,
    )


def empty_hint(text: str) -> None:
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)


def taste_words(p) -> str:
    if p.count == 0:
        return "还没有形成画像"
    w = p.avg_weight
    if w < 1.8:
        level = "轻量欢乐型"
    elif w < 2.5:
        level = "中轻度策略型"
    elif w < 3.3:
        level = "中重度策略型"
    else:
        level = "硬核重策型"
    tags = "、".join(p.top_tags(3, kind="机制"))
    return f"{level}：偏好{tags}，常玩复杂度约 {w:.1f} 的桌游"


# ---------------------------------------------------------------------------
# 页面：项目概览
# ---------------------------------------------------------------------------
def page_overview() -> None:
    hero(
        "游人聚",
        f"{CLUB_NAME}的桌游兴趣画像与同好匹配工作台：把「成员兴趣」「桌游信息」「同好关系」"
        "整合成一张可读、可查、可解释的图。",
        ["活动前兴趣录入", "兴趣画像", "余弦相似度匹配", "内容推荐", "可视化选品"],
    )

    summary = (club_summary(ds, {m: build_profile(ds, m) for m in ds.member_ids})
               if ds.member_ids else {"avg_top_sim": 0.0})
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("收录桌游", f"{len(ds.games)} 款", help="覆盖机制与类型两级标签")
    m2.metric("活跃成员", f"{len(ds.members)} 人", help="演示集 / 实操库按当前数据源统计")
    m3.metric("兴趣记录", f"{len(ds.interests)} 条", help="成员-游戏-兴趣程度-时间")
    m4.metric("平均同好相似度",
              f"{summary['avg_top_sim']:.2f}" if ds.member_ids else "—",
              help="每位成员与其最相似成员余弦相似度的均值")
    m5.metric("活动场次", f"{len(ds.activities)} 场", help="按活动签到统计")

    st.write("")
    left, right = st.columns([1.18, 1.0])
    with left:
        st.subheader("活动参与趋势")
        trend = weekly_trend(ds) if not ds.activities.empty else pd.DataFrame()
        if trend.empty:
            empty_hint("还没有活动与签到数据。到「数据管理」新增活动并勾选签到后，"
                       "这里会出现每周参与趋势。" if live_mode() else "暂无活动数据。")
        else:
            show_fig(activity_trend(trend))
            st.markdown(
                """
**数据特征与整体趋势**：12 场活动共 129 人次签到，单场 8–15 人，均值约 10.8 人；折线围绕 10–11 人波动，没有持续上升或下滑，说明社团基本盘稳定。波动主要受主题影响：推理推新夜（第 6 周，15 人）、自然主题周（第 10 周，14 人）、新人友好场（第 8 周，13 人）高于均值；迎新专场/常规重开局多落在 8–10 人。

**结论**：出勤峰值更容易出现在“有新鲜感 + 上手门槛可控”的主题场；只靠老局重复，拉新和回流都有限。

**活动举办建议**：每月固定 1 场“新人友好/轻策”保基本盘、1 场“推新或主题夜”冲人气；报名页提前标注复杂度、时长和人数（可直接用本项目录入页）；按 12–16 人备桌，至少 2 桌轻策/派对 + 1 桌中重策，避免新人到了没位置或只剩重策局。
"""
            )
    with right:
        st.subheader("桌游热度排行")
        show_fig(popularity_bar(popularity_table(ds), top=12))
        st.markdown(
                """
**数据特征与整体趋势**：热度 = 兴趣加权 + 2×活动出场。Top 区间同时有中轻策略（卡卡颂 2.9/90 分钟、拼布艺术 1.8/40 分钟）、中重策略（七大奇迹 3.9、冷战热斗 3.6）和派对社交（阿瓦隆、一夜狼人杀、炸弹猫），说明偏好分层明显；也有 UNO、重塑火星这类“兴趣在但出场为 0”的潜在缺口。

**结论**：高热度且已出场的游戏是“想玩也真玩”的确定项；高兴趣低出场的游戏适合先试开，再决定是否长期购入。

**购入与排桌建议**：A 常备优先（覆盖 3–5 人、上手快）：卡卡颂、拼布艺术、得分沙拉、阿瓦隆；B 活动主力（兼顾策略感与人数）：七大奇迹、璀璨宝石、骆驼大赛；C 试购观察：UNO/重塑火星先借用或单次试开，确认成局率后再买。重策（>3.5、120 分钟）每场最多 1 桌，并配 1 款 30 分钟内轻游戏做开场/收尾。
"""
            )

    st.write("")
    c1, c2, c3 = st.columns([1.0, 1.0, 1.15])
    with c1:
        st.subheader("社团兴趣原型")
        counts = ds.members["archetype"].value_counts()
        if counts.empty:
            empty_hint("还没有成员，无法统计兴趣原型。")
        else:
            labels = counts.index.tolist()
            show_fig(donut(labels, counts.values.tolist(), "成员构成",
                           center_top=str(len(ds.members)), center_bottom="位成员"))
    with c2:
        st.subheader("最热机制 Top 8")
        counts = interest_tag_counts(ds).head(8)[::-1]
        if counts.empty:
            empty_hint("还没有兴趣记录，无法统计机制偏好。")
        else:
            fig, ax = plt.subplots(figsize=(6.0, 4.0))
            ax.barh(np.arange(len(counts)), counts.values, color="#8fbcb6",
                    edgecolor="white", height=0.66)
            ax.set_yticks(np.arange(len(counts)))
            ax.set_yticklabels(counts.index, fontsize=9)
            for i, v in enumerate(counts.values):
                ax.text(v + counts.max() * 0.02, i, f"{int(v)}", va="center",
                        fontsize=8, color="#6b7c7a")
            ax.set_xlim(0, counts.max() * 1.16)
            ax.set_xlabel("兴趣加权次数", fontsize=9, color="#6b7c7a")
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
            ax.tick_params(length=0, colors="#6b7c7a", labelsize=9)
            ax.set_title("社团整体偏好（按机制）", loc="left", fontsize=12,
                         color="#22302f", fontweight="bold", pad=10)
            fig.tight_layout()
            show_fig(fig)
    with c3:
        st.subheader("本周选品建议")
        recent_games = set(
            ds.activities.sort_values("date").tail(3)["game_id"].tolist()
        )
        cand = ds.games[
            (~ds.games.index.isin(recent_games))
            & (ds.games["weight"] <= 2.6)
            & (ds.games["rating"] >= 7.4)
        ].copy()
        cand["heat"] = ds.heat.reindex(cand.index).values
        pick = cand.sort_values("heat", ascending=False).head(1)
        if not pick.empty:
            r = pick.iloc[0]
            st.markdown(
                f"""
                <div class="note">
                  <div class="card-title">兼顾新人、口碑与近期新鲜度</div>
                  <div class="card-big" style="margin:.15rem 0 .35rem 0">{r['name_cn']}</div>
                  <div class="small">{r['description']}</div>
                  <div style="margin-top:.6rem">{chips([
                      f"复杂度 {r['weight']:.1f}", f"{int(r['play_time'])} 分钟",
                      f"{int(r['best_players'])} 人最佳", f"评分 {r['rating']:.1f}", r['mechanisms'].replace('|', ' / ')
                  ])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.caption("规则：排除最近 3 场已玩过的游戏，复杂度 ≤ 2.6，评分 ≥ 7.4，按综合热度排序。")
        st.markdown("**为什么强调活动前录入？**")
        st.markdown(
            "微信群接龙只能一次性收集、无法沉淀。把录入变成活动报名的前置步骤后，"
            "画像、同好匹配与推荐会随每次输入重算——这才是可复用的数据资产。"
        )


# ---------------------------------------------------------------------------
# 页面：兴趣录入
# ---------------------------------------------------------------------------
def page_input() -> None:
    live = live_mode()
    hero(
        "活动前兴趣录入",
        "勾选你想玩的桌游并标注兴趣程度。提交后，画像、同好匹配和推荐会立即重算。",
        ["演示模式：会话内试算", "实操模式：写入本地库",
         "改输入 → 重算 → 刷新结果"],
    )

    if live:
        if not ds.member_ids:
            st.markdown(
                '<div class="note">实操库还没有成员。先建一位真实成员，'
                '之后所有录入都会持久保存到 <code>data/live/live.sqlite3</code>，'
                '并与演示案例分开统计。</div>',
                unsafe_allow_html=True,
            )
            st.write("")
            with st.form("first_live_member"):
                c1, c2, c3 = st.columns([1.4, 1.0, 1.0])
                with c1:
                    nm = st.text_input("姓名 / 昵称", placeholder="例如：张三")
                with c2:
                    arch = st.selectbox("兴趣原型", list(ARCHETYPE_COLORS))
                with c3:
                    grd = st.selectbox("年级", ["大一", "大二", "大三", "大四", "研究生", "—"])
                submitted = st.form_submit_button("创建成员，开始录入", type="primary")
            if submitted:
                if not nm.strip():
                    st.warning("请填写姓名或昵称。")
                else:
                    mid = store.add_member(nm, arch, "成员", grd, 1)
                    bump_live()
                    st.session_state["_pending_user"] = mid
                    st.success(f"已创建实操成员 {nm}（{mid}）")
                    st.rerun()
            return
        st.info("当前为**实操数据模式**：录入会写入本地数据库并参与统计；"
                "演示案例仍完整保留在「演示数据」里，随时可切回对照。")

    p = profile_of(current_user)
    name = ds.member_name(current_user)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("当前身份", name)
    c2.metric("有效兴趣记录", p.count)
    c3.metric("平均复杂度", f"{p.avg_weight:.1f}" if p.count else "—")
    c4.metric("主导机制", p.top_tags(1, kind="机制")[0] if p.count else "—")

    st.write("")
    left, right = st.columns([1.08, 1.0], gap="large")

    with left:
        st.subheader("添加一款想玩的桌游" if not live else "录入想玩的桌游（写入实操库）")
        games_sorted = ds.games.sort_values(["weight", "name_cn"])
        label_to_gid = {game_label(r): r.game_id for _, r in games_sorted.iterrows()}
        with st.form("add_interest", clear_on_submit=True):
            picked = st.multiselect(
                "选择桌游（可搜索）",
                list(label_to_gid.keys()),
                placeholder="输入名称、机制或人数搜索，例如：展翅翱翔 / 工人放置",
            )
            level = st.slider("兴趣程度", 1, 5, 4,
                              help="1 = 可以一试，5 = 非常想玩。会作为画像向量的权重。")
            submitted = st.form_submit_button(
                "写入实操库" if live else "加入兴趣清单",
                type="primary", width="stretch",
            )
        if submitted:
            if not picked:
                st.warning("先选择至少一款桌游。")
            elif live:
                if current_user == "GUEST":
                    st.warning("实操模式下访客不落库。请先在「数据管理」创建成员，"
                               "再回到这里录入。")
                else:
                    n = store.add_interests(
                        current_user, {label_to_gid[lab]: level for lab in picked})
                    bump_live()
                    err = maybe_auto_push()
                    st.toast(f"已写入实操库 {n} 条记录。")
                    if err:
                        st.warning(f"已保存到本地，但云端推送失败：{err}")
                    st.rerun()
            else:
                bucket = st.session_state.extras.setdefault(current_user, {})
                for lab in picked:
                    bucket[label_to_gid[lab]] = level
                st.toast(f"已加入 {len(picked)} 款，画像与推荐已重算。")
                st.rerun()

        if live and current_user != "GUEST":
            st.markdown("##### 我在实操库里的记录")
            mine = ds.member_interests(current_user)
            if mine.empty:
                empty_hint("实操库里还没有你的记录。选择桌游后点击「写入实操库」。")
            else:
                show = mine.merge(
                    ds.games[["game_id", "name_cn"]].reset_index(drop=True),
                    on="game_id")
                show = show[["game_id", "name_cn", "interest", "recorded_at"]]
                show.columns = ["game_id", "游戏", "兴趣", "录入时间"]
                show["兴趣"] = show["兴趣"].map(
                    lambda v: "★" * int(v) + "☆" * (5 - int(v)))
                st.dataframe(show.drop(columns=["game_id"]), hide_index=True,
                             width="stretch")

                remove = st.multiselect(
                    "选择要删除的记录", show["游戏"] + " · " + show["录入时间"],
                    label_visibility="collapsed")
                if st.button("删除所选记录", width="stretch") and remove:
                    labels = (show["游戏"] + " · " + show["录入时间"]).tolist()
                    for lab in remove:
                        row = show.iloc[labels.index(lab)]
                        store.delete_interest(current_user, row["game_id"])
                    bump_live()
                    maybe_auto_push()
                    st.rerun()
                if st.button("清空我的实操记录", width="stretch"):
                    store.clear_interests(current_user)
                    bump_live()
                    maybe_auto_push()
                    st.rerun()
                st.download_button(
                    "下载我的实操记录 CSV",
                    show.drop(columns=["game_id"]).to_csv(
                        index=False).encode("utf-8-sig"),
                    file_name=f"live_interests_{current_user}.csv",
                    mime="text/csv", width="stretch",
                )
        else:
            st.markdown("##### 本次录入清单" if not live else "本次试算清单（不落库）")
            extras = extras_of(current_user)
            if extras:
                rows = []
                for gid, lv in extras.items():
                    g = ds.games.loc[gid]
                    rows.append({
                        "游戏": g["name_cn"],
                        "兴趣": "★" * int(lv) + "☆" * (5 - int(lv)),
                        "复杂度": g["weight"],
                        "时长(分钟)": int(g["play_time"]),
                    })
                st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

                remove_labels = {f"{ds.games.loc[g, 'name_cn']}": g for g in extras}
                rm = st.multiselect("选择要移除的游戏", list(remove_labels),
                                    label_visibility="collapsed")
                if st.button("移除所选", width="stretch"):
                    for lab in rm:
                        extras.pop(remove_labels[lab], None)
                    st.session_state.extras[current_user] = extras
                    st.rerun()
                if st.button("清空本次录入", width="stretch"):
                    st.session_state.extras[current_user] = {}
                    st.rerun()
            elif not (live and current_user == "GUEST"):
                empty_hint("还没有本次录入。选择几款游戏后点击「加入兴趣清单」。"
                           + ("访客需要至少 3 款才能形成稳定画像。"
                              if current_user == "GUEST" else ""))

        if p.count and not (live and current_user != "GUEST"):
            st.download_button(
                "下载当前兴趣清单 CSV",
                p.interests.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"interests_{current_user}.csv",
                mime="text/csv",
                width="stretch",
            )

    with right:
        st.subheader("实时画像预览")
        if p.count == 0:
            empty_hint("提交兴趣后，这里会出现你的机制偏好和 Top 3 推荐。")
        else:
            st.markdown(chips(p.top_tags(8)))
            st.markdown(
                f'<div class="note" style="margin-top:.6rem">{taste_words(p)}</div>',
                unsafe_allow_html=True,
            )
            st.markdown("##### 依据当前输入推荐的 Top 3")
            rec = recommend(ds, p, top_n=3)
            if rec.empty:
                st.info("当前筛选下没有候选，试试放宽条件。")
            else:
                for _, r in rec.iterrows():
                    st.markdown(
                        f"**{r['name_cn']}** · 相似度 {r['score']:.2f}  \n"
                        f"<span class='small'>{r['reason']}</span>",
                        unsafe_allow_html=True,
                    )
            st.markdown("##### 历史记录（只读）")
            base = ds.member_interests(current_user)
            if base.empty:
                st.caption("访客没有历史记录，本次录入就是全部数据。")
            else:
                show = base.merge(ds.games[["game_id", "name_cn"]].reset_index(drop=True),
                                  on="game_id")
                show = show[["name_cn", "interest", "recorded_at"]].rename(
                    columns={"name_cn": "游戏", "interest": "兴趣", "recorded_at": "录入时间"}
                ).sort_values("录入时间", ascending=False)
                st.dataframe(show, hide_index=True, width="stretch", height=230)


# ---------------------------------------------------------------------------
# 页面：兴趣画像
# ---------------------------------------------------------------------------
def page_profile() -> None:
    p = profile_of(current_user)
    hero(
        "兴趣画像",
        f"把「{ds.member_name(current_user)}」标记过的游戏映射到机制 / 类型标签，"
        "加权聚合后得到可解释的偏好向量。",
        ["标签向量化", "机制雷达图", "与社团平均对照"],
    )
    if p.count == 0:
        empty_hint("还没有兴趣记录。请先到「兴趣录入」勾选几款桌游。")
        return

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("兴趣记录", p.count)
    c2.metric("平均复杂度", f"{p.avg_weight:.1f}")
    c3.metric("平均时长", f"{p.avg_time:.0f} 分钟")
    c4.metric("偏好人数", f"{p.avg_players:.1f} 人")
    c5.metric("画像标签数", len(p.tags))

    st.markdown(
        f'<div class="note" style="margin-top:.9rem">{taste_words(p)}。</div>',
        unsafe_allow_html=True,
    )
    st.markdown("##### 你的画像标签")
    st.markdown(chips(p.top_tags(10)), unsafe_allow_html=True)

    st.write("")
    left, right = st.columns([1.0, 1.0], gap="large")
    top_mech = p.tags[p.tags["kind"] == "机制"].head(8)
    labels = top_mech["tag"].tolist()
    raw_vals = top_mech["weight"].tolist()
    club = tag_profile(ds, club_average_vector(ds))
    club_map = dict(zip(club["tag"], club["weight"]))
    club_vals = [club_map.get(t, 0) for t in labels]
    # 两条线共用同一把尺子，才能看出「高于/低于社团平均」
    scale = max(max(raw_vals, default=1.0), max(club_vals, default=1.0), 1e-9)
    values = [v / scale for v in raw_vals]
    avg_vals = [v / scale for v in club_vals]

    with left:
        st.subheader("偏好雷达")
        show_fig(radar(labels, values, avg_vals, title="机制偏好：我 vs 社团平均",
                       name=p.name))
        st.caption("实线是你的画像，虚线是社团平均。两条线差距最大的方向，"
                   "往往就是「你能带给社团的新口味」。")
    with right:
        st.subheader("机制构成")
        mech_share = top_mech.head(6).copy()
        other = p.tags[p.tags["kind"] == "机制"].iloc[6:]["weight"].sum()
        labels_d = mech_share["tag"].tolist() + (["其他机制"] if other > 0 else [])
        values_d = mech_share["weight"].tolist() + ([other] if other > 0 else [])
        show_fig(donut(labels_d, values_d, "偏好机制占比",
                       center_top=p.archetype, center_bottom="兴趣原型"))
        st.caption("占比按画像向量的标签权重计算，兴趣程度越高的游戏贡献越大。")

    st.write("")
    st.subheader("谁和你像？——成员 × 机制 热力图")
    sim = similarity_to_members(ds, p.vec, exclude=current_user)
    if current_user == "GUEST":
        ids = sim.head(10)["member_id"].tolist()
    else:
        ids = [current_user] + sim.head(9)["member_id"].tolist()
    tags = [t for t in ds.mech_vocab if t in set(p.tags["tag"]) | set(club["tag"])][:8]
    if not tags:
        tags = p.top_tags(8, kind="机制")
    mat = ds.V[[ds.member_pos[m] for m in ids]][:, [ds.tag_vocab.index(t) for t in tags]]
    names = [ds.member_name(m) for m in ids]
    show_fig(member_tag_heatmap(mat, names, tags, "Top 10 相似成员的机制偏好强度"))
    st.caption("颜色越深代表该成员在这个机制上的画像权重越高。"
               + ("访客不在成员矩阵中，这里展示与你最接近的 10 位成员；" if current_user == "GUEST" else "第一行是你自己；")
               + "相似的成员往往在同一批机制上同时偏深。")

    with st.expander("画像怎么算的？"):
        st.markdown(
            r"""
1. **游戏向量**：每款桌游的机制标签权重为 1.0，类型标签权重为 0.55，再做 L2 归一化。
2. **成员向量**：把标记过的游戏向量按兴趣程度（1–5）加权求和，再归一化：
   $$\mathbf{v}_u=\frac{\sum_{i \in I_u} r_{ui}\,\mathbf{g}_i}{\left\|\sum_{i \in I_u} r_{ui}\,\mathbf{g}_i\right\|}$$
3. **标签权重**：向量每一维就是该标签的强度，除以最大值后映射到雷达图的 0–1 刻度。
4. **可解释性**：每个标签都对应 BGG 的机制 / 类型，因此画像可以直接翻译成
   「喜欢工人放置和资源管理」这样的自然语言。
"""
        )


# ---------------------------------------------------------------------------
# 页面：同好匹配
# ---------------------------------------------------------------------------
def page_match() -> None:
    p = profile_of(current_user)
    hero(
        "同好匹配",
        "把成员兴趣向量两两做余弦相似度，取 Top-K 作为同好推荐，并给出匹配依据。",
        ["cos(θ) = A·B / (‖A‖‖B‖)", "Top-K 同好", "PCA 关系网络"],
    )
    if p.count == 0:
        empty_hint("还没有兴趣记录。先到「兴趣录入」勾选几款桌游，再来找同好。")
        return
    if len(ds.members) < 2:
        empty_hint("实操库里目前只有你一位成员，暂时没有可匹配的同好。"
                   "到「数据管理」再添加几位成员和他们的兴趣后，这里就会出现排序。"
                   if live_mode() else "成员不足 2 人，无法计算同好相似度。")
        return

    matches = similarity_to_members(ds, p.vec, exclude=current_user)
    if matches.empty:
        empty_hint("当前数据下没有可匹配的其他成员。")
        return
    if current_user == "GUEST":
        st.info("访客只有少量输入，匹配结果方差较大——这正是冷启动的真实样子。"
                "补到 5 款以上，排序会明显稳定。")

    top3 = matches.head(3)
    cols = st.columns(3)
    for col, (_, r) in zip(cols, top3.iterrows()):
        reason = match_reasons(ds, p, r["member_id"])
        with col:
            st.metric(f"{r['name']} · {r['archetype']}", f"{r['sim']:.0%}",
                      help=reason)
            st.markdown(f'<div class="small">{reason}</div>', unsafe_allow_html=True)

    st.write("")
    left, right = st.columns([1.0, 1.05], gap="large")
    with left:
        st.subheader("相似度排序")
        show_fig(similarity_bar(matches, top=8, me=p.name))
        st.caption("相似度只看兴趣结构，不看活跃度；同原型成员之间通常更高。")
    with right:
        st.subheader("Top 12 相似度矩阵")
        ids = [current_user] + matches.head(11)["member_id"].tolist()
        if current_user == "GUEST":
            ids = matches.head(12)["member_id"].tolist()
        mat = similarity_matrix(ds, ids)
        show_fig(similarity_heatmap(mat, [ds.member_name(m) for m in ids],
                                    "成员两两余弦相似度"))
        st.caption("只展示与你最接近的 12 人，避免 28×28 大图不可读。"
                   "矩阵对称，下三角标注数值。")

    st.write("")
    st.subheader("同好关系网络")
    # 仅展示与当前用户兴趣最相近的 20 个人，避免全员网络拥挤重叠
    if current_user == "GUEST":
        net_ids = matches.head(20)["member_id"].tolist()
        selected_for_net = None
    else:
        net_ids = [current_user] + matches.head(19)["member_id"].tolist()
        selected_for_net = current_user
    coords, ids_all = network_layout(ds, net_ids)
    edges = network_edges(ds, ids_all, top_k=3, threshold=0.40)
    show_fig(network(coords, edges, ids_all, ds, selected=selected_for_net))
    st.caption(f"仅展示与当前身份兴趣最相近的 {len(ids_all)} 人。"
               "每个圆点是一位成员，颜色代表兴趣原型，点大小反映兴趣记录数；"
               "连线表示相似度 ≥ 0.40 的 Top 3 同好，名字已全部标注。")

    st.subheader("匹配依据明细")
    rows = []
    for _, r in matches.head(8).iterrows():
        other = ds.V[ds.member_pos[r["member_id"]]]
        rows.append({
            "成员": r["name"],
            "原型": r["archetype"],
            "相似度": round(float(r["sim"]), 3),
            "共同机制": "、".join(shared_tags(ds, p.vec, other, n=3)) or "—",
            "共同游戏": "、".join(shared_games(
                ds, p.interests, ds.member_interests(r["member_id"]))[:3]) or "—",
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption("「共同游戏」只统计双方历史标记的交集；访客只有本次录入，交集可能为空。")


# ---------------------------------------------------------------------------
# 页面：智能推荐
# ---------------------------------------------------------------------------
def page_recommend() -> None:
    p = profile_of(current_user)
    hero(
        "智能推荐",
        "基于内容的推荐：成员向量与候选游戏向量做余弦相似度，排除已标记游戏后取 Top-N。",
        ["冷启动友好", "可解释推荐理由", "复杂度 / 时长 / 人数筛选"],
    )

    f1, f2, f3, f4 = st.columns(4)
    with f1:
        max_weight = st.slider("复杂度上限", 1.0, 4.5, 3.6, 0.1)
    with f2:
        max_time = st.select_slider("单局时长上限", [15, 30, 45, 60, 90, 120, 180, 240],
                                    value=120, format_func=lambda x: f"{x} 分钟")
    with f3:
        players = st.selectbox("适合人数", ["不限", "2 人", "3 人", "4 人", "5 人", "6 人及以上"])
    with f4:
        top_n = st.slider("推荐数量", 3, 12, 8)

    if players == "不限":
        pmin, pmax = 1, 20
    elif players == "6 人及以上":
        pmin, pmax = 6, 20
    else:
        pmin = pmax = int(players.replace(" 人", ""))

    if p.count == 0:
        empty_hint("还没有兴趣记录。先到「兴趣录入」勾选几款游戏；"
                   "即使只有 1-2 款，也能看到冷启动推荐。")
        return
    if p.cold_start:
        st.warning("冷启动模式：记录少于 3 条，推荐分数混合了内容相似度、社团热度与口碑。"
                   "补充兴趣后会自动切换为纯内容推荐。")

    rec = recommend(ds, p, top_n=top_n, max_weight=max_weight,
                    max_time=max_time, min_players=pmin, max_players=pmax)
    if rec.empty:
        st.info("当前筛选条件下没有候选，试着放宽复杂度或时长。")
        return

    left, right = st.columns([1.05, 1.0], gap="large")
    with left:
        st.subheader("推荐得分")
        show_fig(reco_bar(rec, me=p.name))
        st.caption("得分是成员向量与游戏向量的余弦相似度（0–1），"
                   "不是「好玩程度」，而是「与你口味的接近程度」。")
    with right:
        st.subheader("推荐清单与理由")
        show = rec[["rank", "name_cn", "rating", "weight", "play_time", "score", "reason"]].copy()
        show.columns = ["#", "桌游", "评分", "复杂度", "时长", "相似度", "推荐理由"]
        show["相似度"] = show["相似度"].round(3)
        st.dataframe(show, hide_index=True, width="stretch", height=420)

    st.write("")
    st.subheader("新人第一桌游")
    st.caption("面向「第一次来活动、不知道自己适合什么」的新成员："
               "复杂度 ≤ 2.2、时长 ≤ 60 分钟、评分 ≥ 7.0。")
    picks = newcomer_picks(ds, p, n=3)
    if picks.empty:
        st.info("暂无符合入门条件的桌游。")
    else:
        cols = st.columns(3)
        for col, (_, r) in zip(cols, picks.iterrows()):
            with col:
                st.markdown(
                    f"""
                    <div class="note" style="min-height:158px">
                      <div class="card-title">入门推荐 · 评分 {r['rating']:.1f}</div>
                      <div class="card-big" style="margin:.1rem 0 .3rem 0">{r['name_cn']}</div>
                      <div class="small">{r['description']}</div>
                      <div style="margin-top:.55rem">{chips([
                          f"复杂度 {r['weight']:.1f}", f"{int(r['play_time'])} 分钟",
                          f"{int(r['best_players'])} 人最佳"])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with st.expander("为什么推荐这些？——算法与冷启动策略"):
        st.markdown(
            r"""
**主方案：基于内容的推荐**

1. 构建游戏特征矩阵 $G$（游戏 × 机制/类型标签，机制权重 1.0、类型 0.55）；
2. 用成员标记过的游戏与兴趣程度聚合出成员向量 $v_u$；
3. 计算 $v_u$ 与每个候选游戏向量的余弦相似度；
4. 过滤掉已经标记过的游戏，按相似度排序取 Top-N；
5. 对每款推荐回溯「共同标签」和「最接近的已标记游戏」，生成推荐理由。

**冷启动**：新成员交互数据少，协同过滤会严重稀疏。因此先走内容推荐（不依赖他人行为，
可解释），当记录 ≥ 3 条后自动切换。若数据继续积累，可加入 item-based 协同过滤，
再进一步使用矩阵分解。

**推荐不等于热度榜**：热度榜是「大家都喜欢什么」，内容推荐回答的是
「**你**可能喜欢什么」。第 7 页用离线评估对比两者。
"""
        )


# ---------------------------------------------------------------------------
# 页面：桌游百科
# ---------------------------------------------------------------------------
def page_encyclopedia() -> None:
    hero(
        "桌游百科",
        "按机制、类型、人数、复杂度、时长筛选桌游，并用「复杂度 × 口碑 × 时长」气泡图快速定位。",
        [f"{len(ds.games)} 款桌游", "筛选与检索", "新人友好标记"],
    )
    c1, c2, c3, c4 = st.columns([1.4, 1.0, 1.0, 1.0])
    with c1:
        q = st.text_input("搜索名称 / 机制 / 类型", placeholder="例如：工人放置、合作、展翅")
    with c2:
        cats = st.multiselect("类型", sorted({c for row in ds.games["category_list"] for c in row}),
                              placeholder="全部类型")
    with c3:
        wr = st.slider("复杂度区间", 1.0, 4.5, (1.0, 3.6), 0.1)
    with c4:
        tmax = st.select_slider("时长上限", [15, 30, 45, 60, 90, 120, 180, 240],
                                value=120, format_func=lambda x: f"{x} 分钟")

    df = ds.games.copy()
    if q:
        hay = (df["name_cn"] + " " + df["name_en"] + " " + df["mechanisms"]
               + " " + df["categories"] + " " + df["description"])
        df = df[hay.str.contains(q, case=False, na=False)]
    if cats:
        df = df[df["category_list"].map(lambda xs: bool(set(xs) & set(cats)))]
    df = df[(df["weight"] >= wr[0]) & (df["weight"] <= wr[1])
            & (df["play_time"] <= tmax)]
    df = df.sort_values("rating", ascending=False)

    st.caption(f"当前筛选：{len(df)} 款。气泡图始终展示全部桌游，方便对照。")
    show_fig(bubble(ds.games))
    st.caption("左上角 = 轻量高分（新人友好），右下角 = 重度硬核。"
               "气泡越大，单局时间越长。")

    if df.empty:
        st.info("没有符合条件的桌游，放宽筛选试试。")
        return

    left, right = st.columns([1.9, 1.0], gap="large")
    with left:
        show = df[["name_cn", "name_en", "year", "min_players", "max_players",
                   "best_players", "play_time", "weight", "rating",
                   "mechanisms", "categories"]].copy()
        show.columns = ["中文名", "英文名", "年份", "最少", "最多", "最佳",
                        "时长", "复杂度", "评分", "机制", "类型"]
        st.dataframe(show, hide_index=True, width="stretch", height=430)
        st.download_button("下载筛选结果 CSV",
                           show.to_csv(index=False).encode("utf-8-sig"),
                           file_name="boardgames_filtered.csv", mime="text/csv")
    with right:
        pick = st.selectbox("查看详情", df["name_cn"].tolist())
        r = df[df["name_cn"] == pick].iloc[0]
        st.markdown(
            f"""
            <div class="note">
              <div class="card-title">{r['name_en']} · {int(r['year'])}</div>
              <div class="card-big" style="margin:.1rem 0 .35rem 0">{r['name_cn']}</div>
              <div class="small">{r['description']}</div>
              <div style="margin-top:.6rem">{chips([
                  f"复杂度 {r['weight']:.1f}", f"{int(r['play_time'])} 分钟",
                  f"{int(r['min_players'])}-{int(r['max_players'])} 人",
                  f"{int(r['best_players'])} 人最佳", f"评分 {r['rating']:.1f}"])}</div>
              <div style="margin-top:.5rem">{chips(r['mechanism_list'] + r['category_list'], warm=True)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if r["weight"] <= 2.2 and r["play_time"] <= 60:
            st.success("新人友好：轻量、短时长")
        else:
            st.info("建议由老成员带一局，或先看规则视频。")
        st.markdown("**数据字段**：名称 / 机制 / 类型 / 复杂度 / 人数 / 时长 / 评分，"
                    "与开题报告表 5-1 一致。")


# ---------------------------------------------------------------------------
# 页面：效果评估
# ---------------------------------------------------------------------------
def page_eval() -> None:
    hero(
        "效果评估",
        "用时间留出法离线评估推荐效果：每位成员最近 5 条兴趣做测试集，其余做训练集。"
        + ("当前评估的是实操库数据。" if live_mode() else "当前评估的是课程演示数据。"),
        ["前五命中率 ≥ 0.4", "前五覆盖率 ≥ 0.3", "前五排序分 ≥ 0.35", "对比热度榜基线"],
    )
    ev = get_eval(st.session_state.data_mode, st.session_state.live_version,
                  store.fingerprint() if live_mode() else "demo", 5)
    if ev.summary.empty:
        if live_mode():
            st.warning(
                "实操数据还不足以做离线评估：留出法要求每位成员至少有 8 条"
                "带录入时间的兴趣记录，且评估按成员逐人计算。"
                "继续在「兴趣录入」积累数据后，这里会自动出现指标；"
                "也可以切回「演示数据」查看完整评估示例。"
            )
            counts = store.counts()
            st.caption(f"当前实操库：{counts['members']} 位成员、"
                       f"{counts['interests']} 条兴趣记录。")
        else:
            st.warning("有效评估样本不足。")
        return
    targets = {"P@5": 0.4, "R@5": 0.3, "NDCG@5": 0.35}
    name_map = {"P@5": "命中率@5", "R@5": "覆盖率@5", "NDCG@5": "排序分@5"}
    s = ev.summary

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("命中率@5（P@5）", f"{s.loc['P@5', '内容推荐']:.3f}",
              delta=f"{s.loc['P@5', '内容推荐'] - targets['P@5']:+.3f} vs 目标 0.40")
    c2.metric("覆盖率@5（R@5）", f"{s.loc['R@5', '内容推荐']:.3f}",
              delta=f"{s.loc['R@5', '内容推荐'] - targets['R@5']:+.3f} vs 目标 0.30")
    c3.metric("排序分@5（NDCG@5）", f"{s.loc['NDCG@5', '内容推荐']:.3f}",
              delta=f"{s.loc['NDCG@5', '内容推荐'] - targets['NDCG@5']:+.3f} vs 目标 0.35")
    c4.metric("有效评估成员", len(ev.per_user))
    c5.metric("相对热度榜基线提升", f"{(s.loc['P@5', '内容推荐'] / max(s.loc['P@5', '热度榜基线'], 1e-9) - 1):+.0%}")

    st.write("")
    left, right = st.columns([1.25, 1.0], gap="large")
    with left:
        st.subheader("内容推荐 vs 热度榜")
        show_fig(eval_bars(s, targets))
        st.caption("命中率@5（P@5）：前 5 条推荐里命中了几条。"
                   "覆盖率@5（R@5）：命中的兴趣占测试集兴趣的比例。"
                   "排序分@5（NDCG@5）：还看排序位置，命中排越前得分越高。")
    with right:
        st.subheader("相似度分布")
        ids = ds.member_ids
        if len(ids) >= 2:
            mat = similarity_matrix(ds, ids)
            iu = np.triu_indices(len(ids), k=1)
            show_fig(similarity_hist(mat[iu]))
            st.caption(f"本次数据中成员两两相似度均值约 {mat[iu].mean():.2f}，说明兴趣有结构但不过度同质；"
                       "如果所有人都高度相似，同好匹配就失去意义了。")
        else:
            empty_hint("成员不足 2 人，无法计算两两相似度分布。")

    st.subheader("指标明细")
    metric_table = s.copy()
    metric_table.index = [name_map.get(i, i) for i in metric_table.index]
    metric_table["目标值"] = [targets[i] for i in s.index]
    metric_table["是否达标"] = np.where(
        metric_table["内容推荐"] >= metric_table["目标值"], "达标", "未达标"
    )
    metric_table = metric_table.rename_axis("指标")
    st.dataframe(
        metric_table.style.format({
            "内容推荐": "{:.3f}", "热度榜基线": "{:.3f}", "目标值": "{:.3f}",
        }),
        width="stretch",
    )

    st.subheader("分成员结果")
    show = ev.per_user[["name", "archetype", "train_n", "test_n", "hits",
                        "P@5", "R@5", "NDCG@5", "base_hits"]].copy()
    show.columns = ["成员", "原型", "训练记录", "测试记录", "命中数",
                    "命中率@5", "覆盖率@5", "排序分@5", "热度榜基线命中"]
    st.dataframe(show.sort_values("命中率@5", ascending=False).style.format(
        {"命中率@5": "{:.2f}", "覆盖率@5": "{:.2f}", "排序分@5": "{:.2f}"}
    ), hide_index=True, width="stretch", height=360)

    with st.expander("评估方法与局限（诚实说明）"):
        st.markdown(
            r"""
**留出法**：按 `recorded_at` 时间排序，每位成员最近 5 条兴趣作为测试集，其余作为训练集。
用训练集构建画像并推荐 Top-5，统计命中：

- $P@5 = \frac{\text{命中数}}{5}$
- $R@5 = \frac{\text{命中数}}{\text{测试兴趣数}}$
- $NDCG@5 = \frac{DCG@5}{IDCG@5}$，其中 $DCG@5=\sum_{i=1}^{5}\frac{rel_i}{\log_2(i+1)}$

**基线**：给每个人推荐社团热度最高的 5 款（排除已标记）。它代表「不做个性化」的水平。

**局限**：
1. 演示数据是按偏好原型模拟的，指标会偏乐观，不能直接外推到真实社团；
2. 测试集只有 5 条，单成员方差大，应看整体均值；
3. 离线指标只衡量「是否命中」，没有衡量惊喜度、多样性与主观满意度；
4. 真实上线后需要配套问卷（新人引导有效率、匹配满意度）做在线评估。

**结论**：内容推荐在 P@5 / R@5 / NDCG@5 上均优于热度榜，说明「按兴趣结构匹配」确实比
「大家都玩什么就推什么」更贴近个体；但绝对数值仍受数据规模限制，报告里不夸大。
"""
        )


# ---------------------------------------------------------------------------
# 页面：数据管理
# ---------------------------------------------------------------------------
def page_data() -> None:
    hero(
        "数据管理",
        "演示案例与实操记录分开存放：演示数据只读、随仓库分发；实操数据写入本机 SQLite，"
        "可导出备份、可同步到云端，两者统计口径一致、互不覆盖。",
        ["演示 / 实操分层", "实操库增删改", "JSON 备份", "Supabase 云同步"],
    )

    demo = load_dataset()
    lc = store.counts()
    st.subheader("两套数据的分层")
    st.dataframe(
        pd.DataFrame([
            {"数据": "桌游元数据", "演示数据": f"{len(demo.games)} 款",
             "实操数据": f"{len(demo.games)} 款（共用同一份）",
             "存放位置": "data/boardgames.csv"},
            {"数据": "成员", "演示数据": f"{len(demo.members)} 人",
             "实操数据": f"{lc['members']} 人", "存放位置": "data/live/live.sqlite3"},
            {"数据": "兴趣记录", "演示数据": f"{len(demo.interests)} 条",
             "实操数据": f"{lc['interests']} 条", "存放位置": "data/live/live.sqlite3"},
            {"数据": "活动", "演示数据": f"{len(demo.activities)} 场",
             "实操数据": f"{lc['activities']} 场", "存放位置": "data/live/live.sqlite3"},
            {"数据": "签到", "演示数据": f"{len(demo.checkins)} 条",
             "实操数据": f"{lc['checkins']} 条", "存放位置": "data/live/live.sqlite3"},
        ]),
        hide_index=True, width="stretch",
    )
    st.caption("实操库路径只在本机存在，已写入 .gitignore；"
               "需要在多台设备间共享时，用下面的「云端同步」或 JSON 快照。")

    tab_member, tab_interest, tab_activity, tab_cloud, tab_danger = st.tabs(
        ["实操成员", "实操兴趣", "活动与签到", "云同步与备份", "清空实操数据"])

    # ---------------- 成员 ----------------
    with tab_member:
        left, right = st.columns([1.0, 1.15], gap="large")
        with left:
            st.markdown("##### 新增实操成员")
            with st.form("live_member_add", clear_on_submit=True):
                nm = st.text_input("姓名 / 昵称", placeholder="例如：张三")
                c1, c2 = st.columns(2)
                with c1:
                    arch = st.selectbox("兴趣原型", list(ARCHETYPE_COLORS))
                    grade = st.selectbox("年级", ["大一", "大二", "大三", "大四", "研究生", "—"])
                with c2:
                    role = st.selectbox("社团角色", ["成员", "老成员", "组织者", "新人"])
                    week = st.number_input("加入周次", 1, 30, 1)
                if st.form_submit_button("创建成员", type="primary", width="stretch"):
                    if not nm.strip():
                        st.warning("请填写姓名或昵称。")
                    else:
                        mid = store.add_member(nm, arch, role, grade, int(week))
                        bump_live()
                        st.session_state["_pending_user"] = mid
                        err = maybe_auto_push()
                        st.success(f"已创建 {nm}（{mid}）")
                        if err:
                            st.warning(f"本地已保存，云端推送失败：{err}")
                        st.rerun()

            st.markdown("##### 修改成员信息")
            members = store.members_frame()
            if members.empty:
                st.caption("还没有成员。")
            else:
                labels = {f"{r['member_id']} · {r['name']}": r["member_id"]
                          for _, r in members.iterrows()}
                pick = st.selectbox("选择成员", list(labels), key="dm_edit_member")
                row = members[members["member_id"] == labels[pick]].iloc[0]
                with st.form("live_member_edit"):
                    new_name = st.text_input("姓名 / 昵称", value=str(row["name"]))
                    c1, c2 = st.columns(2)
                    with c1:
                        new_arch = st.selectbox(
                            "兴趣原型", list(ARCHETYPE_COLORS),
                            index=list(ARCHETYPE_COLORS).index(row["archetype"])
                            if row["archetype"] in ARCHETYPE_COLORS else 0)
                        new_role = st.selectbox(
                            "社团角色", ["成员", "老成员", "组织者", "新人"],
                            index=["成员", "老成员", "组织者", "新人"].index(row["role"])
                            if row["role"] in ["成员", "老成员", "组织者", "新人"] else 0)
                    with c2:
                        new_grade = st.selectbox(
                            "年级", ["大一", "大二", "大三", "大四", "研究生", "—"],
                            index=["大一", "大二", "大三", "大四", "研究生", "—"].index(row["grade"])
                            if row["grade"] in ["大一", "大二", "大三", "大四", "研究生", "—"] else 5)
                        new_week = st.number_input(
                            "加入周次", 1, 30, int(row["joined_week"]))
                    if st.form_submit_button("保存修改", width="stretch"):
                        store.update_member(
                            labels[pick], name=new_name.strip() or str(row["name"]),
                            archetype=new_arch, role=new_role, grade=new_grade,
                            joined_week=int(new_week))
                        bump_live()
                        maybe_auto_push()
                        st.rerun()

        with right:
            st.markdown("##### 实操成员一览")
            members = store.members_frame()
            if members.empty:
                empty_hint("实操库还没有成员。先在左侧创建，再到「兴趣录入」采集兴趣。")
            else:
                inter = store.interests_frame()
                agg = inter.groupby("member_id").size().rename("兴趣记录")
                show = members.merge(agg, left_on="member_id", right_index=True,
                                     how="left").fillna({"兴趣记录": 0})
                show["兴趣记录"] = show["兴趣记录"].astype(int)
                show.columns = ["成员ID", "姓名", "原型", "角色", "年级", "加入周次", "兴趣记录"]
                st.dataframe(show, hide_index=True, width="stretch", height=320)

                st.markdown("##### 删除成员")
                labels = {f"{r['member_id']} · {r['name']}": r["member_id"]
                          for _, r in members.iterrows()}
                drop = st.multiselect("选择要删除的成员（连带其兴趣与签到）",
                                      list(labels), key="dm_drop_member")
                if st.button("确认删除所选成员", width="stretch") and drop:
                    for lab in drop:
                        store.delete_member(labels[lab])
                    bump_live()
                    maybe_auto_push()
                    st.rerun()

    # ---------------- 兴趣 ----------------
    with tab_interest:
        members = store.members_frame()
        if members.empty:
            empty_hint("先创建实操成员，再录入兴趣。")
        else:
            member_labels = {f"{r['member_id']} · {r['name']}": r["member_id"]
                             for _, r in members.iterrows()}
            left, right = st.columns([1.0, 1.2], gap="large")
            with left:
                st.markdown("##### 代录 / 补录兴趣")
                target = st.selectbox("成员", list(member_labels), key="dm_target")
                games_sorted = ds.games.sort_values(["weight", "name_cn"])
                label_to_gid = {game_label(r): r.game_id
                                for _, r in games_sorted.iterrows()}
                with st.form("live_interest_add", clear_on_submit=True):
                    picked = st.multiselect("桌游（可搜索）", list(label_to_gid))
                    level = st.slider("兴趣程度", 1, 5, 4)
                    if st.form_submit_button("写入实操库", type="primary",
                                             width="stretch"):
                        if not picked:
                            st.warning("请至少选择一款桌游。")
                        else:
                            n = store.add_interests(
                                member_labels[target],
                                {label_to_gid[x]: level for x in picked})
                            bump_live()
                            err = maybe_auto_push()
                            st.success(f"已写入 {n} 条记录。")
                            if err:
                                st.warning(f"本地已保存，云端推送失败：{err}")
                            st.rerun()

                st.markdown("##### 删除记录")
                inter = store.interests_frame()
                if not inter.empty:
                    merged = inter.merge(members[["member_id", "name"]], on="member_id")
                    merged = merged.merge(
                        ds.games[["game_id", "name_cn"]].reset_index(drop=True),
                        on="game_id", how="left")
                    merged["label"] = (merged["name"] + " · "
                                       + merged["name_cn"].fillna(merged["game_id"])
                                       + " · " + merged["recorded_at"])
                    drop = st.multiselect("选择要删除的兴趣记录", merged["label"],
                                          key="dm_drop_interest")
                    if st.button("删除所选记录", width="stretch") and drop:
                        for _, r in merged[merged["label"].isin(drop)].iterrows():
                            store.delete_interest(r["member_id"], r["game_id"])
                        bump_live()
                        maybe_auto_push()
                        st.rerun()

            with right:
                st.markdown("##### 全部实操兴趣记录")
                inter = store.interests_frame()
                if inter.empty:
                    empty_hint("还没有实操兴趣记录。")
                else:
                    merged = inter.merge(members[["member_id", "name"]], on="member_id")
                    merged = merged.merge(
                        ds.games[["game_id", "name_cn"]].reset_index(drop=True),
                        on="game_id", how="left")
                    merged["兴趣程度"] = merged["interest"].map(
                        lambda v: "★" * int(v) + "☆" * (5 - int(v)))
                    show = merged[["member_id", "name", "name_cn", "interest",
                                   "recorded_at"]]
                    show.columns = ["成员ID", "姓名", "桌游", "兴趣", "录入时间"]
                    st.dataframe(show.sort_values("录入时间", ascending=False),
                                 hide_index=True, width="stretch", height=420)
                    st.download_button(
                        "下载全部实操兴趣 CSV",
                        show.to_csv(index=False).encode("utf-8-sig"),
                        file_name="live_interests.csv", mime="text/csv")

    # ---------------- 活动与签到 ----------------
    with tab_activity:
        members = store.members_frame()
        left, right = st.columns([1.0, 1.2], gap="large")
        with left:
            st.markdown("##### 新增活动")
            with st.form("live_activity_add", clear_on_submit=True):
                d = st.date_input("日期")
                theme = st.text_input("主题", placeholder="例如：周三常规局")
                game_options = {f"{r['name_cn']}": r["game_id"]
                                for _, r in ds.games.sort_values("name_cn").iterrows()}
                game_pick = st.selectbox("当场游戏（可选）", ["—"] + list(game_options))
                loc = st.text_input("地点", placeholder="例如：学生活动中心 302")
                if st.form_submit_button("创建活动", type="primary", width="stretch"):
                    gid = None if game_pick == "—" else game_options[game_pick]
                    aid = store.add_activity(
                        d.isoformat(), theme.strip() or "常规活动", gid,
                        None if gid is None else game_pick, loc.strip())
                    bump_live()
                    err = maybe_auto_push()
                    st.success(f"已创建活动 {aid}")
                    if err:
                        st.warning(f"本地已保存，云端推送失败：{err}")
                    st.rerun()

            st.markdown("##### 登记签到")
            acts = store.activities_frame()
            if acts.empty or members.empty:
                st.caption("先创建活动和成员，才能登记签到。")
            else:
                act_labels = {
                    f"{r['activity_id']} · {r['date']} · {r['theme']}": r["activity_id"]
                    for _, r in acts.sort_values("date", ascending=False).iterrows()}
                act_pick = st.selectbox("活动", list(act_labels), key="dm_act")
                aid = act_labels[act_pick]
                member_labels = {
                    f"{r['member_id']} · {r['name']}": r["member_id"]
                    for _, r in members.iterrows()}
                checkins = store.checkins_frame()
                current = checkins[checkins["activity_id"] == aid]["member_id"].tolist()
                default = [lab for lab, mid in member_labels.items()
                           if mid in current]
                chosen = st.multiselect("到场成员", list(member_labels), default=default,
                                        key=f"dm_checkin_{aid}")
                if st.button("保存签到", type="primary", width="stretch"):
                    store.set_checkins(
                        aid, [member_labels[x] for x in chosen])
                    bump_live()
                    maybe_auto_push()
                    st.rerun()

        with right:
            st.markdown("##### 实操活动一览")
            acts = store.activities_frame()
            if acts.empty:
                empty_hint("还没有实操活动。")
            else:
                checkins = store.checkins_frame()
                agg = checkins.groupby("activity_id").size().rename("签到人数")
                show = acts.merge(agg, left_on="activity_id", right_index=True,
                                  how="left").fillna({"签到人数": 0})
                show["签到人数"] = show["签到人数"].astype(int)
                show = show[["activity_id", "date", "week_no", "theme",
                             "game_name", "location", "签到人数"]]
                show.columns = ["活动ID", "日期", "周次", "主题", "游戏", "地点", "签到人数"]
                st.dataframe(show, hide_index=True, width="stretch", height=320)

                drop = st.multiselect("删除活动（连带签到）",
                                      acts["activity_id"] + " · " + acts["theme"],
                                      key="dm_drop_activity")
                if st.button("确认删除所选活动", width="stretch") and drop:
                    for lab in drop:
                        store.delete_activity(lab.split(" · ")[0])
                    bump_live()
                    maybe_auto_push()
                    st.rerun()
                st.download_button(
                    "下载实操活动与签到 CSV",
                    show.to_csv(index=False).encode("utf-8-sig"),
                    file_name="live_activities.csv", mime="text/csv")

    # ---------------- 云同步与备份 ----------------
    with tab_cloud:
        cfg = cloud.load_config()
        st.markdown("##### 同步状态")
        c1, c2, c3 = st.columns(3)
        c1.metric("云端配置", "已配置" if cfg else "未配置")
        c2.metric("本地最近写入", store.last_updated() or "—")
        c3.metric("实操记录", f"{lc['members']} 人 / {lc['interests']} 条兴趣")
        if cfg:
            st.caption(f"目标：{cfg['url']} · 表 {cfg['table']} · "
                       f"自动推送 {'开' if cfg['auto'] else '关'}")

        b1, b2, b3 = st.columns(3)
        with b1:
            if st.button("测试连接", width="stretch"):
                res = cloud.test_connection(cfg)
                (st.success if res["ok"] else st.error)(res["message"])
        with b2:
            if st.button("推送本地 → 云端", type="primary", width="stretch"):
                if not cfg:
                    st.error("先按下方说明配置 .streamlit/secrets.toml。")
                else:
                    res = cloud.push(cfg)
                    (st.success if res["ok"] else st.error)(res["message"])
        with b3:
            confirm = st.checkbox("我确认用云端覆盖本地", key="dm_pull_confirm")
            if st.button("拉取云端 → 本地", width="stretch"):
                if not cfg:
                    st.error("先按下方说明配置 .streamlit/secrets.toml。")
                elif not confirm:
                    st.warning("请先勾选「我确认用云端覆盖本地」。")
                else:
                    res = cloud.pull(cfg)
                    if res["ok"]:
                        bump_live()
                        st.success(res["message"])
                        st.rerun()
                    else:
                        st.error(res["message"])

        st.divider()
        st.markdown("##### JSON 快照（无需云服务，可放网盘/U 盘）")
        d1, d2 = st.columns(2)
        with d1:
            st.download_button(
                "导出实操数据快照 JSON",
                store.snapshot_json().encode("utf-8"),
                file_name="boardgame_live_snapshot.json",
                mime="application/json", width="stretch",
            )
        with d2:
            upload = st.file_uploader("导入快照 JSON（覆盖本地）", type=["json"],
                                      key="dm_snapshot")
            if upload is not None and st.button("导入并覆盖本地", width="stretch"):
                try:
                    data = json.loads(upload.read().decode("utf-8"))
                    counts = store.import_snapshot(data, replace=True)
                except Exception as exc:  # noqa: BLE001
                    st.error(f"导入失败：{exc}")
                else:
                    bump_live()
                    st.success(f"已导入：{counts}")
                    st.rerun()

        with st.expander("如何配置 Supabase 云同步（5 分钟）"):
            st.markdown(
                """
1. 打开 [supabase.com](https://supabase.com) 注册并新建一个免费项目；
2. 在 **SQL Editor** 里执行：

```sql
create table if not exists boardgame_sync (
  id text primary key,
  payload jsonb not null,
  updated_at timestamptz not null default now()
);
alter table boardgame_sync enable row level security;
create policy "read" on boardgame_sync for select using (true);
create policy "insert" on boardgame_sync for insert with check (true);
create policy "update" on boardgame_sync for update using (true);
```

3. 在 **Project Settings → API** 复制 `Project URL` 和 `anon public` key；
4. 在项目根目录新建 `.streamlit/secrets.toml`（本文件已被 `.gitignore` 忽略）：

```toml
[cloud]
url = "https://你的项目.supabase.co"
key = "你的 anon key"
table = "boardgame_sync"
auto = false        # 改成 true 则每次写入后自动推送
```

5. 重启 `streamlit run app.py`，回到本页点「测试连接」→「推送」。

> 说明：这是「整份快照 + 最后写入覆盖」的同步方式，适合一人维护、多人查看的场景。
> 多人同时录入时，后推送的会覆盖先推送的；真要做多人协作，应换成行级写入的数据库。
> `anon key` 会随请求发出，请勿把 `secrets.toml` 提交到仓库；课程演示结束后建议轮换密钥。
"""
            )

    # ---------------- 清空 ----------------
    with tab_danger:
        st.markdown("##### 清空实操数据")
        st.warning("只会清空 `data/live/live.sqlite3` 里的实操记录，"
                   "不会影响随仓库分发的演示数据。操作不可撤销，请先导出快照。")
        if not live_mode():
            st.caption("当前处于演示数据模式，清空后需要切到「实操数据」才能看到变化。")
        phrase = st.text_input('输入「清空实操数据」以确认', key="dm_confirm_clear")
        if st.button("清空", type="primary", width="stretch"):
            if phrase.strip() != "清空实操数据":
                st.warning("确认文字不匹配，未执行。")
            else:
                store.clear_all()
                bump_live()
                st.success("实操数据已清空。")
                st.rerun()


# ---------------------------------------------------------------------------
# 页面：关于项目
# ---------------------------------------------------------------------------
def page_about() -> None:
    hero(
        "关于项目",
        "面向高校棋牌社的桌游兴趣画像与同好匹配数据分析平台——"
        "用推荐系统与数据可视化解决「活动前把对的人和对的游戏撮合到一起」的问题。",
        ["数据分析课程个人项目", "杨岱霖 · 42531045"],
    )
    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("三个痛点")
        st.markdown(
            "- **组织者不了解成员**：几十款桌游，实际只反复开十来款；\n"
            "- **新人门槛高**：不知道自己适合什么，也不知道找谁带；\n"
            "- **同好难发现**：微信群无法结构化表达「我喜欢什么机制」。"
        )
    with c2:
        st.subheader("五个功能")
        st.markdown(
            "1. 活动前兴趣录入\n"
            "2. 兴趣画像生成\n"
            "3. 同好匹配\n"
            "4. 新人桌游百科 + 推荐\n"
            "5. 活动热度可视化"
        )
    with c3:
        st.subheader("技术选型")
        st.markdown(
            "- Python + pandas + NumPy\n"
            "- 基于内容的推荐（余弦相似度）\n"
            "- Streamlit + matplotlib\n"
            "- 演示数据 CSV / 实操数据 SQLite\n"
            "- 可选 Supabase 云端同步"
        )

    st.subheader("数据说明")
    st.markdown(
        f"""
| 数据集 | 字段 | 规模 |
|---|---|---|
| 桌游元数据 | 名称 / 机制 / 类型 / 复杂度 / 人数 / 时长 / 评分 | {len(ds.games)} 款 |
| 成员信息 | 成员ID / 昵称 / 兴趣原型 / 身份 | 演示 {len(load_dataset().members)} 人 |
| 兴趣记录 | 成员ID / 游戏ID / 兴趣程度 / 录入时间 | 演示 {len(load_dataset().interests)} 条 |
| 活动记录 | 活动ID / 日期 / 游戏 / 地点 | 演示 {len(load_dataset().activities)} 场 |
| 签到记录 | 活动ID / 成员ID | 演示 {len(load_dataset().checkins)} 条 |

- 桌游元数据按 BoardGameGeek 公开资料整理，评分为近似值，用于离线演示；
- 演示成员、兴趣与活动为**脱敏模拟数据**，按「偏好原型 + 噪声」生成，不含真实个人信息；
- **演示数据与实操数据分层**：演示数据是随仓库分发的只读 CSV；实操数据写入
  `data/live/live.sqlite3`（已 gitignore），可以在「数据管理」里增删改、导出 JSON，
  或同步到 Supabase；
- 两套数据共用同一套游戏元数据与同一套计算口径，因此指标可以直接对照；
- 生成脚本 `scripts/build_dataset.py` 固定随机种子，演示数据结果可复现。
"""
    )

    st.subheader("评估指标与目标")
    st.markdown(
        """
| 指标 | 定义 | 目标值 |
|---|---|---|
| 推荐准确率 P@5 | 前 5 款中命中的比例 | ≥ 0.4 |
| 召回率 R@5 | 真实兴趣中被覆盖的比例 | ≥ 0.3 |
| NDCG@5 | 考虑排序位置的命中质量 | ≥ 0.35 |
| 新人引导有效率 | 新人试用后能说出 ≥ 3 款适合桌游的比例 | ≥ 0.7 |
| 匹配满意度 | 同好匹配结果的 Likert 5 分制均分 | ≥ 4.0 |
"""
    )

    st.subheader("项目边界（不做清单）")
    st.markdown(
        "不做实时聊天/私信、不做交易支付、不做原生 App、不做大模型推荐、"
        "不做规则文本自动解析——把精力集中在「录入 → 画像 → 匹配 → 可视化」这条可跑通的小闭环上。"
    )

    st.markdown(
        f'<div class="note">代码与数据：<a href="{REPO_URL}" target="_blank">{REPO_URL}</a><br>'
        "运行方式：<code>pip install -r requirements.txt</code>，"
        "然后 <code>streamlit run app.py</code>。</div>",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# 路由
# ---------------------------------------------------------------------------
PAGE_FUNCS = {
    "项目概览": page_overview,
    "兴趣录入": page_input,
    "兴趣画像": page_profile,
    "同好匹配": page_match,
    "智能推荐": page_recommend,
    "桌游百科": page_encyclopedia,
    "效果评估": page_eval,
    "数据管理": page_data,
    "关于项目": page_about,
}

PAGE_FUNCS.get(page, page_overview)()
