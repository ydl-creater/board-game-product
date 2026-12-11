# 学习日志

## 2026-12-11

- **今天做了什么**：把项目正式部署到 Streamlit Community Cloud，公网地址 `https://board-game-appuct-ydl42531045.streamlit.app`；同时把产品中文名从「桌游同好局」改为「游人聚」（12-10 日志里的旧称），英文仓库名 `board-game-product`、目录名与代码文件名全部保持不变。
- **关键决定**：只改产品对外的中文名（页面标题、侧栏品牌、概览页 hero、`APP_NAME`、README），不动仓库名和 URL，避免链接失效、作业与提交记录对不上。
- **新东西**：Streamlit Cloud 的应用网址是部署时另起的子域名，和仓库名无关；要改就在 Settings 的 App URL 改，改完旧链接立即失效。
- **卡点**：手输 Streamlit 自动生成的子域名（`...sxo8daihbn3o2tyjmbtp6`）触发 "You do not have access to this app"，正确做法是从 Settings 复制 App URL，不靠手打。
- **互助记录**：无。

## 2026-12-10

- **今天做了什么**：把课程里的可视化与推荐方法落成一个完整产品「桌游同好局」——8 个 Streamlit 页面、68 款桌游 / 28 名模拟成员 / 311 条兴趣 / 12 场活动；重写数据生成器，让每位成员在兴趣原型上再偏爱 2 个标签；完成画像、余弦同好匹配、内容推荐、时间留出法评估（P@5=0.440、R@5=0.440、NDCG@5=0.446，热度榜基线约 0.19）；导出 11 张 README 图表，并把中文字体从 16 MB 子集化到 0.5 MB。
- **关键决定**：① 图表全部用 matplotlib，和 W6 / W11 / W13 保持一致，不引入 pyecharts 或 networkx；② 关系网络用 SVD/PCA 二维投影 + 相似度阈值连边，少一个依赖也能讲清原理；③ 评估如实报告「内容推荐 vs 热度榜」，并写清模拟数据、测试集只有 5 条等局限，不把 0.44 包装成真实上线效果；④ 数据生成器固定随机种子，保证任何人重跑都能得到同一份 CSV。
- **新东西**：pandas 3.x 的字符串 dtype 不再支持 `Series | Series` 做集合并集，改用 `set(a) | set(b)`；`Styler.format` 不能对混合了字符串的整张表套 `"{:.3f}"`，要按列指定；Streamlit 1.67 的 `use_container_width` 已弃用，统一改成 `width="stretch"`；`AppTest` 里表单控件的值要和提交按钮放在同一次 `run()` 才会生效。
- **卡点**：GitHub 直连 `github.com` 被 DNS / 连接阻断，`api.github.com` 与 `140.82.112.3 + Host: github.com` 仍可用；推送时用后者并临时关闭 SSL 校验，token 只从 Windows 凭据管理器读取，不写进仓库。另外 P@5 一开始只有 0.10 左右，排查后确认是「同一原型的候选游戏太多、留出项不突出」，调整数据生成器让个人偏好更集中后，指标才回到可解释区间。
- **互助记录**：无。

## 2026-11-18

- **今天做了什么**：走完 W10 三个实验——① 用 `git init` / `add` / `commit` / `push` 把个人项目推上 GitHub（`ydl-creater/board-game-product`）；② 给仓库加最小 Streamlit 复利计算器，本地建 `.venv` 装包验证，用 `python -m pip freeze > requirements.txt` 把依赖清单写全后推上 GitHub；③ 按实验三「无密钥路线」完成部署前检查清单、本地回归验证与收尾。
- **关键决定**：项目目前没用到 tushare / 大模型 API 等密钥，按实验三开头指引跳过第 2、5 节（密钥代码改造与云端 Secrets 配置）。`.env` 只留在本地、永不入库——`.gitignore` 已挡住，`git status` 实测看不到它。将来真要接 AI / 取数时采用「本地 `.env` + 云端 Secrets 双通道」：云端拿不到仓库外的 `.env`，密钥必须由平台 Secrets 单独加密传递；代码用 `get_key()` 兼容写法，一份代码本地读 `.env`、云端读 `st.secrets`。
- **新东西**：git 日常三连（status → add → commit → push）；`push` 后 Streamlit Cloud 会自动重新部署；`pip freeze` 冻结版本号让依赖可复现；Streamlit 的 `AppTest` 可在无浏览器环境下验证应用是否正常。
- **卡点**：建 GitHub 仓库时误勾了 "Add a README file"，云端多出一条自动生成的提交导致 push 被拒；确认远端只有模板内容后，用 `git push --force` 覆盖解决。
- **互助记录**：无。
