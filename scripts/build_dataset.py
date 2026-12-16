# -*- coding: utf-8 -*-
"""生成桌游兴趣画像平台使用的演示数据。

设计原则
--------
1. 桌游元数据（名称、人数、时长、复杂度、评分、机制、类型）按 BoardGameGeek
   公开资料整理，评分为近似值，用于离线演示；
2. 成员、兴趣记录、活动签到为**模拟数据**（不含任何真实个人信息），
   但按“兴趣画像 + 同好匹配”的假设生成：每位成员有稳定的偏好原型
   （重策 / 美式 / 派对 / 抽象 / 卡牌 / 新人），兴趣记录围绕原型展开，
   并保留少量噪声，保证相似度与推荐评估有可解释的结构；
3. 使用固定随机种子，重复运行结果完全一致，便于核查。

运行：
    python scripts/build_dataset.py
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SEED = 20261210

# 目录扩充的游戏不参与演示兴趣抽样，保证既有演示数据与评估指标稳定
CATALOG_ONLY_FROM = "BG069"

# ---------------------------------------------------------------------------
# 1. 桌游元数据（BGG 公开资料整理，评分为近似值）
# ---------------------------------------------------------------------------
# (id, 中文名, 英文名, 发行年, 最少人数, 最多人数, 最佳人数, 时长(分钟),
#  复杂度, 评分, 机制, 类型, 一句话介绍)
GAMES = [
    ("BG001", "卡坦岛", "Catan", 1995, 3, 4, 4, 75, 2.3, 7.1, "资源管理|交易谈判|板块放置|骰子驱动", "经济|建设", "在无人岛上开拓定居点，靠资源与交易抢先达到 10 分。"),
    ("BG002", "车票之旅", "Ticket to Ride", 2004, 2, 5, 4, 60, 1.9, 7.4, "成套收集|路线规划|手牌管理", "家庭|旅行", "收集车厢卡，连接北美城市，完成目的地路线。"),
    ("BG003", "展翅翱翔", "Wingspan", 2019, 1, 5, 3, 70, 2.4, 8.1, "卡牌构筑|引擎构建|成套收集", "动物|家庭", "吸引鸟类进入你的自然保护区，构建产蛋引擎。"),
    ("BG004", "璀璨宝石", "Splendor", 2014, 2, 4, 3, 30, 1.8, 7.4, "引擎构建|成套收集", "文艺复兴|经济", "用宝石筹码购买发展卡，率先达到 15 分。"),
    ("BG005", "多米诺王国", "Kingdomino", 2016, 2, 4, 3, 20, 1.3, 7.3, "板块放置|拼图", "王国|家庭", "挑选地形板块扩建 5×5 王国，同地形连片得分。"),
    ("BG006", "阿瓦隆", "The Resistance: Avalon", 2012, 5, 10, 7, 30, 1.7, 7.6, "隐藏身份|推理|投票", "奇幻|派对", "好人阵营完成任务，坏人暗中破坏并嫁祸。"),
    ("BG007", "狼人杀", "Werewolf", 2001, 5, 18, 10, 30, 1.4, 6.6, "隐藏身份|推理|发言", "派对|魔幻", "村民通过发言找出混在人群中的狼人。"),
    ("BG008", "UNO", "UNO", 1971, 2, 10, 6, 30, 1.1, 5.6, "手牌管理|聚会", "派对|卡牌", "匹配颜色或数字，先出完手牌者胜。"),
    ("BG009", "行动代号", "Codenames", 2015, 2, 8, 6, 15, 1.3, 7.6, "猜词|团队|推理", "派对|间谍", "队长用一个词提示，队友猜出己方特工。"),
    ("BG010", "画物语", "Dixit", 2008, 3, 8, 5, 30, 1.2, 7.2, "故事叙述|猜图|投票", "派对|奇幻", "用一句话描述抽象插画，让部分人猜中又不太容易。"),
    ("BG011", "谁是牛头王", "6 Nimmt!", 1994, 2, 10, 5, 45, 1.2, 6.9, "手牌管理|同时行动", "派对|动物", "同时出牌插入牛头数列，收走牛头最少者胜。"),
    ("BG012", "花砖物语", "Azul", 2017, 2, 4, 3, 40, 1.8, 7.7, "板块放置|成套收集|抽象", "抽象|艺术", "挑选彩色瓷砖铺满墙面，避免碎裂扣分。"),
    ("BG013", "七大奇迹", "7 Wonders", 2010, 2, 7, 4, 30, 2.3, 7.7, "卡牌轮抽|资源管理|文明", "古代|文明", "轮抽卡牌建设城市与奇观，三时代后比总分。"),
    ("BG014", "农场主", "Agricola", 2007, 1, 5, 4, 120, 3.6, 7.9, "工人放置|资源管理|农场", "农业|经济", "安排家庭成员做工，经营农场并养活全家。"),
    ("BG015", "洞穴农夫", "Caverna", 2013, 1, 7, 4, 150, 3.9, 7.9, "工人放置|资源管理", "奇幻|农业", "矮人开垦洞穴与农田，扩张自己的家园。"),
    ("BG016", "历史巨轮", "Through the Ages", 2006, 2, 4, 3, 180, 4.2, 8.2, "文明|资源管理|卡牌", "历史|文明", "从古代发展到现代，管理资源、科技与军事。"),
    ("BG017", "盖亚计划", "Gaia Project", 2017, 1, 4, 3, 150, 4.4, 8.4, "区域控制|资源管理|太空", "科幻|文明", "改造星球、建立联邦，在银河中扩张。"),
    ("BG018", "神秘大地", "Terra Mystica", 2012, 2, 5, 4, 120, 4.0, 8.0, "区域控制|资源管理|可变能力", "奇幻|文明", "不同种族改造地形，争夺领地与信仰。"),
    ("BG019", "工业革命：伯明翰", "Brass: Birmingham", 2018, 2, 4, 3, 120, 3.9, 8.6, "经济|路线规划|手牌管理", "工业|经济", "在工业革命中建厂、铺运河与铁路，赚取最高分。"),
    ("BG020", "大西部之路", "Great Western Trail", 2016, 2, 4, 3, 120, 3.7, 8.2, "路线规划|手牌管理|资源管理", "西部|经济", "赶牛沿路前行，管理牌组把牛群卖个好价钱。"),
    ("BG021", "冷战热斗", "Twilight Struggle", 2005, 2, 2, 2, 180, 3.6, 8.2, "双人|卡牌驱动|区域控制", "冷战|历史", "美苏争霸，通过事件卡与影响力争夺全球。"),
    ("BG022", "魔戒圣战", "War of the Ring", 2004, 2, 4, 2, 150, 4.1, 7.8, "战争|骰子驱动|区域控制", "奇幻|战争", "自由人民对抗索伦军团，护送魔戒摧毁至尊戒。"),
    ("BG023", "幽港迷城", "Gloomhaven", 2017, 1, 4, 3, 120, 3.9, 8.6, "合作|战役|手牌管理", "奇幻|冒险", "合作闯关的战役桌游，角色成长与战术战斗。"),
    ("BG024", "瘟疫危机", "Pandemic", 2008, 2, 4, 4, 45, 2.0, 7.5, "合作|行动点|角色能力", "现代|医疗", "团队合作，在全球消灭四种病毒。"),
    ("BG025", "诡镇奇谈：卡牌版", "Arkham Horror: The Card Game", 2016, 1, 2, 2, 120, 3.6, 8.1, "合作|卡牌|故事叙述", "克苏鲁|冒险", "调查员深入诡镇，用卡牌构筑对抗未知恐惧。"),
    ("BG026", "卡卡颂", "Carcassonne", 2000, 2, 5, 3, 45, 1.9, 7.4, "板块放置|区域控制", "中世纪|家庭", "拼接地形板块，占领城市、道路与修道院。"),
    ("BG027", "石器时代", "Stone Age", 2008, 2, 4, 4, 60, 2.5, 7.5, "工人放置|骰子驱动|资源管理", "史前|经济", "派工人采集资源，用骰子运气换取文明点数。"),
    ("BG028", "波多黎各", "Puerto Rico", 2002, 2, 5, 4, 90, 3.3, 7.9, "角色选择|资源管理", "殖民|经济", "轮流选择角色行动，种植并运输货物。"),
    ("BG029", "电力公司", "Power Grid", 2004, 2, 6, 4, 120, 3.0, 7.8, "拍卖|经济|路线规划", "能源|经济", "竞拍电厂、购买燃料，为城市供电扩张网络。"),
    ("BG030", "大富翁", "Monopoly", 1935, 2, 8, 4, 120, 1.6, 5.3, "骰子驱动|经济|交易谈判", "城市|家庭", "买地建房收取租金，让对手破产。"),
    ("BG031", "富饶之城", "Citadels", 2000, 2, 8, 4, 60, 2.1, 7.1, "角色选择|城市建造|虚张声势", "中世纪|城市", "选择角色能力，建造城区并猜测对手身份。"),
    ("BG032", "圣托里尼", "Santorini", 2016, 2, 4, 2, 20, 1.7, 7.4, "抽象策略|可变能力", "神话|抽象", "移动工人搭建建筑，率先登上三层楼。"),
    ("BG033", "国际象棋", "Chess", 1475, 2, 2, 2, 60, 3.5, 7.6, "抽象策略|双人", "抽象|经典", "经典双人棋类，将死对方国王。"),
    ("BG034", "围棋", "Go", -500, 2, 2, 2, 90, 3.9, 7.7, "抽象策略|双人", "抽象|经典", "围地与吃子的东方棋类，变化深邃。"),
    ("BG035", "万智牌", "Magic: The Gathering", 1993, 2, 2, 2, 20, 3.2, 7.6, "卡牌构筑|集换式", "奇幻|卡牌", "自组牌库，用地牌与法术击败对手。"),
    ("BG036", "领土", "Dominion", 2008, 2, 4, 3, 30, 2.4, 7.6, "卡牌构筑", "中世纪|卡牌", "从同一市场购买卡牌，逐步优化自己的牌库。"),
    ("BG037", "勃根地城堡", "The Castles of Burgundy", 2011, 2, 4, 3, 90, 2.9, 8.0, "骰子驱动|板块放置|资源管理", "中世纪|经济", "用骰子点数执行行动，拼建自己的领地。"),
    ("BG038", "凯吕斯", "Caylus", 2005, 2, 5, 4, 150, 3.8, 7.8, "工人放置|经济", "中世纪|建设", "在城堡工地放置工人，竞争资源与声望。"),
    ("BG039", "勒阿弗尔", "Le Havre", 2008, 1, 5, 3, 150, 3.7, 7.9, "工人放置|经济", "港口|经济", "经营港口，购买建筑并加工货物致富。"),
    ("BG040", "银河竞逐", "Race for the Galaxy", 2007, 2, 4, 2, 45, 3.0, 7.7, "卡牌|引擎构建|同时行动", "科幻|卡牌", "同时选择行动，建设星系与科技引擎。"),
    ("BG041", "现代艺术", "Modern Art", 1992, 3, 5, 4, 45, 2.4, 7.5, "拍卖|经济", "艺术|经济", "拍卖五位艺术家的画作，低买高卖赚差价。"),
    ("BG042", "七大奇迹：对决", "7 Wonders Duel", 2015, 2, 2, 2, 30, 2.2, 8.1, "双人|卡牌轮抽|资源管理", "古代|文明", "双人对决版七大奇迹，有三种胜利方式。"),
    ("BG043", "拼布艺术", "Patchwork", 2014, 2, 2, 2, 30, 1.6, 7.7, "拼图|经济", "手工|抽象", "用布块拼满 7×7 拼布，效率与时间并重。"),
    ("BG044", "斋普尔", "Jaipur", 2009, 2, 2, 2, 30, 1.5, 7.5, "双人|成套收集|交易", "印度|贸易", "与对手竞购货物，先赚到两个封印者胜。"),
    ("BG045", "失落的城市", "Lost Cities", 1999, 2, 2, 2, 30, 1.5, 7.2, "双人|手牌管理", "探险|卡牌", "排列五条探险路线，权衡投入与风险。"),
    ("BG046", "血染钟楼", "Blood on the Clocktower", 2022, 5, 20, 9, 90, 2.6, 8.0, "隐藏身份|推理|主持", "哥特|派对", "有主持人的社交推理游戏，死亡也能继续发言。"),
    ("BG047", "秘密希特勒", "Secret Hitler", 2016, 5, 10, 7, 30, 1.8, 7.5, "隐藏身份|投票", "政治|派对", "自由派与法西斯暗中角力，通过法案找出希特勒。"),
    ("BG048", "一夜终极狼人", "One Night Ultimate Werewolf", 2014, 3, 10, 6, 10, 1.4, 7.0, "隐藏身份|推理", "派对|狼人", "只需一夜的狼人杀，靠发言与投票找出狼人。"),
    ("BG049", "电波人类", "Wavelength", 2019, 2, 12, 6, 30, 1.3, 7.6, "猜心|团队|沟通", "派对|抽象", "用旋钮标注心理刻度，让队友猜出目标区间。"),
    ("BG050", "时间线", "Timeline", 2012, 2, 8, 4, 15, 1.1, 6.7, "知识|手牌管理", "历史|教育", "把历史事件插入正确时间线，先出完牌者胜。"),
    ("BG051", "爆炸猫", "Exploding Kittens", 2015, 2, 5, 4, 15, 1.2, 6.5, "卡牌|运气", "派对|猫", "抽牌别抽到爆炸猫，用道具保命。"),
    ("BG052", "行动代号：图片", "Codenames: Pictures", 2016, 2, 8, 6, 15, 1.2, 7.3, "猜图|团队|推理", "派对|间谍", "用词语串联抽象图片，帮队友找出目标。"),
    ("BG053", "达芬奇密码", "Da Vinci Code", 2002, 2, 4, 4, 15, 1.3, 6.5, "推理|消除", "推理|数字", "猜对手隐藏数字牌，先破译全部密码。"),
    ("BG054", "熊熊公园", "Barenpark", 2017, 2, 4, 3, 40, 1.6, 7.2, "板块放置|拼图", "动物|家庭", "拼放园区板块，打造高分熊公园。"),
    ("BG055", "星际探险队", "The Crew", 2019, 2, 5, 4, 20, 2.0, 8.0, "合作|手牌管理|吃墩", "太空|合作", "合作完成吃墩任务，靠有限通讯解开航程。"),
    ("BG056", "提戈与幼发拉底", "Tigris & Euphrates", 1997, 2, 4, 4, 90, 3.5, 7.8, "区域控制|文明|板块放置", "古代|文明", "在四大领域争夺影响力，平衡发展。"),
    ("BG057", "深水城领主", "Lords of Waterdeep", 2012, 2, 5, 4, 60, 2.5, 7.4, "工人放置|任务|资源管理", "奇幻|城市", "派遣代理人完成任务，积累声望。"),
    ("BG058", "奥尔良", "Orleans", 2014, 2, 4, 3, 90, 3.1, 8.0, "工人放置|袋抽|资源管理", "中世纪|贸易", "从袋中抽取随从执行行动，发展贸易网络。"),
    ("BG059", "大饭店", "Grand Austria Hotel", 2015, 2, 4, 3, 90, 3.2, 7.9, "骰子驱动|资源管理", "酒店|经济", "用骰子安排客人入住，经营维也纳酒店。"),
    ("BG060", "康考迪亚", "Concordia", 2013, 2, 5, 4, 100, 3.0, 8.0, "手牌管理|路线规划|经济", "罗马|贸易", "打出卡牌执行行动，在地中海扩张贸易。"),
    ("BG061", "特鲁瓦", "Troyes", 2010, 2, 4, 3, 90, 3.3, 7.8, "骰子驱动|工人放置", "中世纪|经济", "购买骰子执行行动，建设特鲁瓦大教堂。"),
    ("BG062", "洛可可", "Rococo", 2013, 2, 5, 4, 120, 3.2, 7.8, "牌库构建|资源管理", "宫廷|经济", "管理裁缝铺，为宫廷舞会准备礼服。"),
    ("BG063", "三国杀", "SanGuoSha", 2008, 2, 10, 6, 30, 1.9, 6.8, "隐藏身份|手牌管理|角色能力", "三国|卡牌", "身份阵营对抗，用武将技能与卡牌击败对手。"),
    ("BG064", "麻将", "Mahjong", 1850, 4, 4, 4, 120, 2.0, 7.0, "成套收集|运气|策略", "传统|经典", "传统四人牌戏，通过碰杠胡组成和牌。"),
    ("BG065", "五子棋", "Gomoku", 700, 2, 2, 2, 15, 1.5, 6.5, "抽象策略|双人", "抽象|经典", "黑白落子，先连成五子者胜。"),
    ("BG066", "大搜查", "Unlock!", 2017, 1, 6, 3, 60, 2.0, 7.0, "合作|解谜|卡牌", "冒险|解谜", "限时解谜卡牌游戏，配合 App 破解密室。"),
    ("BG067", "推理事件簿", "Detective: A Modern Crime Board Game", 2018, 1, 5, 4, 120, 3.0, 7.5, "合作|推理|叙事", "推理|现代", "调查案件、串联线索，在有限时间内破案。"),
    ("BG068", "山屋惊魂", "Betrayal at House on the Hill", 2004, 3, 6, 4, 60, 2.4, 7.0, "探索|隐藏身份|故事叙述", "恐怖|冒险", "探索鬼屋，触发叛徒与剧本，展开非对称对抗。"),
    ("BG069", "大杀四方", "Da Sha Si Fang", 2012, 2, 8, 5, 30, 1.9, 6.8, "虚张声势|手牌管理|角色能力", "卡牌|派对", "国产身份对抗卡牌，靠出牌与技能淘汰对手，易上手。"),
    ("BG070", "权力对决", "Power Duel", 2015, 2, 4, 3, 30, 2.2, 7.0, "区域控制|卡牌驱动|谈判", "政治|策略", "以势力争夺为核心的对抗卡牌，靠卡牌组合取得优势。"),
    ("BG071", "星弧航记", "Star Arc Chronicle", 2018, 2, 4, 3, 60, 2.6, 7.2, "路线规划|资源管理|卡牌", "科幻|太空", "在星图上规划航线、管理资源，完成星际探索目标。"),
    ("BG072", "兵棋", "Wargame", 1970, 2, 6, 4, 120, 3.5, 7.0, "战争|区域控制|骰子驱动", "军事|战争", "兵棋类战争模拟桌游的统称，用地图与单位推演对抗；具体规则随版本而定。"),
    ("BG073", "璀璨宝石：宝可梦", "Splendor: Pokemon", 2024, 2, 4, 3, 30, 1.8, 7.4, "引擎构建|成套收集", "宝可梦|卡牌", "璀璨宝石的宝可梦主题版，以宝可梦卡替代发展卡，规则与经典版相近。"),
    ("BG074", "拉密经典款", "Rummikub", 1977, 2, 4, 4, 45, 1.6, 7.3, "成套收集|手牌管理|排列", "家庭|经典", "用数字牌组成顺子或同数字组，先出完牌者胜。"),
    ("BG075", "出包魔法师", "Bungled Wizard", 2016, 3, 6, 5, 30, 1.7, 6.8, "手牌管理|虚张声势|运气", "派对|奇幻", "轻快魔法主题卡牌，靠出牌与干扰对手取胜。"),
    ("BG076", "卧底游戏", "Who Is The Spy", 2010, 4, 12, 8, 20, 1.2, 6.8, "隐藏身份|发言|推理", "派对|推理", "每人拿到不同词语，通过描述找出卧底；无需道具即可开场。"),
    ("BG077", "狩魂者", "Soul Hunter", 2017, 2, 5, 4, 60, 2.7, 7.1, "卡牌驱动|战斗|角色能力", "奇幻|冒险", "扮演猎魂者组队冒险，用卡牌与角色技能完成狩猎。"),
    ("BG078", "双城争霸", "Twin Cities", 2019, 2, 4, 3, 60, 2.8, 7.2, "区域控制|卡牌驱动|经济", "奇幻|策略", "在两座城市间布局与争夺，兼顾发展与对抗。"),
    ("BG079", "文艺复兴", "Renaissance", 2020, 2, 4, 3, 60, 2.9, 7.3, "工人放置|资源管理|卡牌", "历史|艺术", "经营艺术工坊，招募匠人、完成委托赢得声望。"),
    ("BG080", "沙丘", "Dune", 2021, 2, 4, 4, 120, 3.6, 8.2, "卡牌驱动|区域控制|角色能力", "科幻|战争", "在厄拉科斯星争夺香料与势力，派系能力差异明显。"),
    ("BG081", "火车大亨", "Train Tycoon", 2006, 2, 5, 4, 60, 2.0, 7.2, "路线规划|成套收集|手牌管理", "铁路|经济", "收集车厢并连接城市，完成运输目标赚取分数。"),
    ("BG082", "卡坦：觉醒", "Catan: Awakening", 2022, 2, 4, 4, 75, 2.5, 7.3, "资源管理|交易谈判|板块放置", "经济|建设", "卡坦系列的新版本，在拓荒与交易中抢先达成目标分。"),
    ("BG083", "统治与反抗", "Rule & Revolt", 2018, 2, 6, 4, 45, 2.5, 7.0, "隐藏身份|投票|区域控制", "政治|策略", "统治者与反抗者阵营对抗，靠投票与行动争夺控制权。"),
    ("BG084", "股海纵横", "Stock Market Tycoon", 2019, 2, 6, 4, 60, 2.2, 7.0, "经济|手牌管理|投资", "金融|经济", "模拟股票交易，低买高卖并经营自己的投资组合。"),
]

MEMBERS = [
    ("M01", "张三", "重策党", "组织者", "大三", 1),
    ("M02", "李四", "重策党", "老成员", "大四", 1),
    ("M03", "王五", "重策党", "老成员", "大三", 2),
    ("M04", "赵六", "重策党", "老成员", "大二", 3),
    ("M05", "孙七", "重策党", "组织者", "大三", 1),
    ("M06", "周八", "重策党", "老成员", "大四", 2),
    ("M07", "吴九", "美式党", "老成员", "大三", 2),
    ("M08", "郑十", "美式党", "老成员", "大二", 4),
    ("M09", "王十一", "美式党", "老成员", "大三", 3),
    ("M10", "李十二", "美式党", "老成员", "大四", 1),
    ("M11", "张十三", "美式党", "老成员", "大二", 5),
    ("M12", "刘十四", "派对党", "组织者", "大三", 1),
    ("M13", "陈十五", "派对党", "老成员", "大二", 2),
    ("M14", "杨十六", "派对党", "老成员", "大三", 2),
    ("M15", "黄十七", "派对党", "老成员", "大四", 1),
    ("M16", "赵十八", "派对党", "老成员", "大二", 4),
    ("M17", "吴十九", "派对党", "老成员", "大三", 5),
    ("M18", "周二十", "抽象党", "老成员", "大三", 2),
    ("M19", "徐二一", "抽象党", "老成员", "大四", 1),
    ("M20", "孙二二", "抽象党", "老成员", "大二", 3),
    ("M21", "胡二三", "抽象党", "老成员", "大三", 4),
    ("M22", "朱二四", "卡牌党", "老成员", "大三", 2),
    ("M23", "高二五", "卡牌党", "老成员", "大二", 3),
    ("M24", "林二六", "卡牌党", "老成员", "大四", 1),
    ("M25", "何二七", "卡牌党", "老成员", "大三", 5),
    ("M26", "郭二八", "新人", "新人", "大一", 9),
    ("M27", "马二九", "新人", "新人", "大一", 10),
    ("M28", "罗三十", "新人", "新人", "大二", 11),
]

ARCHETYPE_TAGS = {
    "重策党": ["工人放置", "资源管理", "经济", "路线规划", "文明", "区域控制", "拍卖", "板块放置"],
    "美式党": ["合作", "故事叙述", "战役", "冒险", "奇幻", "战争", "骰子驱动", "探索", "推理"],
    "派对党": ["隐藏身份", "推理", "派对", "猜词", "团队", "投票", "猜图", "沟通", "发言", "聚会"],
    "抽象党": ["抽象策略", "双人", "拼图", "手牌管理", "抽象", "吃墩", "消除"],
    "卡牌党": ["卡牌构筑", "卡牌", "引擎构建", "轮抽", "成套收集", "牌库构建", "同时行动"],
    "新人": ["家庭", "聚会", "派对", "运气", "手牌管理", "板块放置", "猜图"],
}

WEIGHT_RANGE = {
    "重策党": (2.8, 4.5),
    "美式党": (2.0, 4.2),
    "派对党": (1.0, 2.4),
    "抽象党": (1.4, 3.8),
    "卡牌党": (1.8, 3.8),
    "新人": (1.0, 2.2),
}


def tag_set(mech: str, cats: str) -> set[str]:
    return set(mech.split("|")) | set(cats.split("|"))


def _weight_vector(base_tags: list[str], favorites: set[str], peak: float) -> dict[str, float]:
    """成员偏好向量：原型标签权重 1.0，个人偏爱标签权重 peak。"""
    vec = {t: 1.0 for t in base_tags}
    for t in favorites:
        vec[t] = peak
    return vec


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    keys = set(a) | set(b)
    num = sum(a.get(k, 0.0) * b.get(k, 0.0) for k in keys)
    na = sum(v * v for v in a.values()) ** 0.5
    nb = sum(v * v for v in b.values()) ** 0.5
    return num / (na * nb) if na and nb else 0.0


def build_games() -> pd.DataFrame:
    rows = []
    for g in GAMES:
        (gid, cn, en, year, mn, mx, best, time, weight, rating,
         mech, cats, desc) = g
        rows.append({
            "game_id": gid,
            "name_cn": cn,
            "name_en": en,
            "year": year,
            "min_players": mn,
            "max_players": mx,
            "best_players": best,
            "play_time": time,
            "weight": weight,
            "rating": rating,
            "mechanisms": mech,
            "categories": cats,
            "description": desc,
        })
    return pd.DataFrame(rows)


def weighted_choice(rng: random.Random, items, weights):
    total = sum(weights)
    r = rng.uniform(0, total)
    acc = 0.0
    for item, w in zip(items, weights):
        acc += w
        if r <= acc:
            return item
    return items[-1]


def sample_interests(rng, member, games):
    mid, name, arch, role, grade, joined = member
    base_tags = ARCHETYPE_TAGS[arch]
    lo, hi = WEIGHT_RANGE[arch]

    # 每名成员在原型标签中再偏爱 2 个标签，兴趣记录围绕这个偏好向量展开；
    # 这样画像与推荐才有可解释的“个人差异”，而不是所有同党成员一模一样。
    favorites = set(rng.sample(base_tags, min(2, len(base_tags))))
    weight_vec = _weight_vector(base_tags, favorites, peak=2.2)

    scored = []
    # 只用原有 68 款生成演示兴趣，新增目录条目保持“无演示记录”状态
    for _, g in games[games["game_id"] < CATALOG_ONLY_FROM].iterrows():
        if not (lo <= g["weight"] <= hi):
            continue
        gtags = tag_set(g["mechanisms"], g["categories"])
        sim = _cosine(weight_vec, {t: 1.0 for t in gtags})
        # 新人额外偏好短时长；口碑只作为很小的先验，避免盖过个人偏好
        bonus = (60 - min(g["play_time"], 120)) / 600.0 if arch == "新人" else 0.0
        fit = sim + bonus + (g["rating"] - 7.0) * 0.02 + rng.gauss(0, 0.03)
        scored.append((g["game_id"], fit, sim))

    if not scored:  # 极端情况兜底
        scored = [(g["game_id"], 1.0, 0.0) for _, g in games.iterrows()]

    # 只在最契合的 30% 里抽取，保留少量随机性，模拟真实成员的兴趣广度
    scored.sort(key=lambda x: -x[1])
    scored = scored[: max(10, int(len(scored) * 0.3))]

    if arch == "新人":
        k = rng.randint(5, 7)
    elif role == "组织者":
        k = rng.randint(18, 22)
    else:
        k = rng.randint(14, 20)

    pool = [s[0] for s in scored]
    # 用 fit^3 放大头部差异，但不做完全确定性截断
    weights = [max(0.01, s[1]) ** 3 for s in scored]
    chosen = []
    while len(chosen) < min(k, len(pool)):
        pick = weighted_choice(rng, pool, weights)
        if pick not in chosen:
            chosen.append(pick)

    records = []
    start = date(2026, 9, 8)
    end = date(2026, 12, 5)
    sim_by_game = {gid: sim for gid, _, sim in scored}
    for gid in chosen:
        sim = sim_by_game.get(gid, 0.0)
        interest = 2 + sim * 3.2 + rng.gauss(0, 0.3)
        interest = int(max(1, min(5, round(interest))))
        day = start + timedelta(days=rng.randint(0, (end - start).days))
        records.append({
            "member_id": mid,
            "game_id": gid,
            "interest": interest,
            "recorded_at": day.isoformat(),
        })
    records.sort(key=lambda r: r["recorded_at"])
    return records


def build_activities(rng, interests, members):
    """12 周活动，游戏按社团热度抽取，参与者按活跃度抽取。"""
    pop = interests.groupby("game_id")["interest"].sum().sort_values(ascending=False)
    games = list(pop.index)
    weights = [float(v) for v in pop.values]

    active = {m[0]: (1.0 if m[3] == "组织者" else 0.75 if m[3] == "老成员" else 0.5)
              for m in members}
    joined = {m[0]: m[5] for m in members}

    rows, checkins = [], []
    themes = ["迎新专场", "德式重策夜", "美式主题夜", "欢乐派对夜", "双人对抗赛",
              "卡牌构筑夜", "合作闯关夜", "新人友好场", "经典桌游夜", "年度积分赛"]
    start = date(2026, 9, 18)
    for w in range(12):
        aid = f"A{w + 1:02d}"
        day = start + timedelta(days=7 * w)
        game_id = weighted_choice(rng, games, weights)
        game_name = GAMES[int(game_id[2:]) - 1][1]
        theme = themes[w % len(themes)]
        rows.append({
            "activity_id": aid,
            "date": day.isoformat(),
            "week_no": w + 1,
            "theme": theme,
            "game_id": game_id,
            "game_name": game_name,
            "location": rng.choice(["学生活动中心 302", "图书馆研讨室 B", "经世楼咖啡角", "三味堂二楼"]),
        })
        # 参与者：老成员更常来，新成员加入后才出现
        candidates = [m[0] for m in members if joined[m[0]] <= w + 1]
        picked = set()
        target = rng.randint(8, 14)
        while len(picked) < min(target, len(candidates)):
            cand = weighted_choice(rng, candidates, [active[c] for c in candidates])
            picked.add(cand)
        # 每场至少安排一位组织者
        organizers = [m[0] for m in members if m[3] == "组织者" and joined[m[0]] <= w + 1]
        picked.add(rng.choice(organizers))
        for mid in sorted(picked):
            checkins.append({"activity_id": aid, "member_id": mid})
    return pd.DataFrame(rows), pd.DataFrame(checkins)


def main():
    rng = random.Random(SEED)
    DATA_DIR.mkdir(exist_ok=True)

    games = build_games()
    interests = []
    for m in MEMBERS:
        interests.extend(sample_interests(rng, m, games))
    interests_df = pd.DataFrame(interests)

    members_df = pd.DataFrame(
        MEMBERS, columns=["member_id", "name", "archetype", "role", "grade", "joined_week"]
    )

    activities_df, checkins_df = build_activities(rng, interests_df, MEMBERS)

    files = {
        "boardgames.csv": games,
        "members.csv": members_df,
        "interests.csv": interests_df,
        "activities.csv": activities_df,
        "checkins.csv": checkins_df,
    }
    for name, df in files.items():
        df.to_csv(DATA_DIR / name, index=False, encoding="utf-8-sig")
        print(f"{name}: {len(df)} rows")

    print("\n数据概览")
    print("成员数：", len(members_df), "| 桌游数：", len(games))
    print("兴趣记录：", len(interests_df),
          "| 人均：", round(len(interests_df) / len(members_df), 1))
    print("活动场次：", len(activities_df), "| 签到记录：", len(checkins_df))
    print("\n最热机制 Top 5：")
    tags = []
    for _, row in interests_df.iterrows():
        g = games.set_index("game_id").loc[row["game_id"]]
        for t in g["mechanisms"].split("|"):
            tags.extend([t] * int(row["interest"]))
    print(pd.Series(tags).value_counts().head())


if __name__ == "__main__":
    main()
