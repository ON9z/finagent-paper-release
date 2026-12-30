# -*- coding: utf-8 -*-
"""MC-4 · **高余量硬尺 v1** 生成器（CPU · 确定性 · 新目录）。

═══ 这份文件是什么（⛔ 先读它自己的规矩，别猜）═══
用户 2026-10-14 **逐字授权**（`docs/anchor/MECH-FROZEN.md` 第七次解冻，⛔ 未改一字）：
  > 「**授权造高余量硬尺（推荐）**」
该选项自带的限定范围（逐字）：另造一份 CPU 生成的 held-out 高余量硬尺 ——
  **CPU 生成 · 新目录 · 单项自变量 = 难度/余量**；
  ⛔ **不改**冻结的原评测生成器（`evals/_gen_mc4_corpus_v2.py`）· 原尺（`confirm_v7_eval_dir`）
  · 原语料（`distill_v2_corpus_mix71`）· 已冻结判决。

═══ 为什么要另造（本窗口一手实测，⛔ 非转述）═══
现尺在唯一可辩面（留出∩契约干净 n=152）上 师≈100.0/99.3 · 生 99.8 ⇒ **饱和 ⇒ ② 不可测**；
全尺 +5.38pp 的「学生领先」= 背过 17 条题面缺件的词表（补件后塌到 **+0.35pp**）。
⇒ 需要一把**老师自己也会掉**的尺子，② 才可测。

═══ 难度轴（**标定出来的，不是拍的** —— 见 `docs/audit-20261014/mc4-hardruler-calib.py`）═══
⭐ 2026-10-14 一手实测（本尺 n=212，老师 = deepseek-flash，temp0，**max_tokens=3000**，每 3 票取多数）：
  · **唯一真难度轴 = 行业【口语名】磁铁**。最小对照对 = 同一句式、只换行业名：
      - 口语名（白酒/芯片/光伏/锂电/酒类/券商/新能源…）→ 老师 **magnet 32/48 = 66.7%**；
        票面机制：`get_industry_stocks` **97/144 = 67.4%** · **错选 `query_iwencai_stocks` 47/144 = 32.6%**
      - 正式名孪生（食品饮料/电子/电力设备…）→ **32/32 = 100%**（96/96 票全对）⇒ 单项自变量成立（F8 ✓）
  · ⛔ **订正**：先前写为「次要轴」的**干扰前缀/诱饵**（noise/bait）经复核 = **代理假象** ——
    其全部失败都来自**同一个口语名碰撞项**；在**非碰撞**题上加噪声/诱饵 = **10/10 + 10/10 = 100%** ⇒ 不是轴。
  · 显式给出定义/规则/枚举后：因子边界 / 门控 / 事件碰撞 / 资讯三件套 / 指数-vs-个股 = **100%**
    ⇒ ⭐ **显式规格会【抹掉】余量**（把 D-plane 的教训推广了一条）
  ⭐ **主指标** = `sub_axis="magnet_collq"` 准确率；**对照** = `sub_axis="formal_twin"`（应 ≈100%）。
  ⚠ ⚠ **协议必须与【冻结 eval】一致：`max_tokens=3000`**（`evals/run.py` MAX_TOKENS）。deepseek-flash 是
    **推理模型**；400 会让 reasoning 吃掉预算 ⇒ 截断成非 JSON **假失败**（实测：400 下 magnet 混入 6.9% 非 JSON，
    3000 下 **144/144 finish_reason=stop、零非 JSON**）。⛔ 换协议要重测，别与旧数混。
  ⚠ 合法性条件（写死，见 META.json）：本轴合法 iff 口语名→申万一级 的映射算【金融域常识】；
    若判为「契约没给 ⇒ 不可唯一推导」(F8) ⇒ 主轴作废，② 在本机机制上不可测。

═══ ⛔ 这条规则决定了本尺【合法不合法】（顾问 2026-10-14 复核 + 我逐条对拍）═══
**每一条 gold 都必须能从 `tools_hint()` 暴露的工具描述【唯一推出】。**
  ⇒ 每条题带 `exclusion_rule`：逐字写明【竞争工具为何是错的】。
  ⇒ 若某题的正确答案本质上【有歧义】⇒ **不许入尺**（那才是「把尺子调歪」）。
  ⚠ 已知**不能**入尺的形状（我查工具描述后排除）：`get_latest_policies` vs `get_recent_news(category=policy)`
    —— 「最近的 policy 新闻」两解皆通 ⇒ ⛔ 不收。

═══ 证伪条件（**先写在这里**，出现任一条 ⇒ 承认「学生只是背了尺子」）═══
  F1 去掉难度轴（换成无歧义同分布题）后老师不回到 ≈100% ⇒ 尺子被调歪
  F2 学生在**见过的模板**上赢、在**留出模板**上不赢 ⇒ 背题，非能力
  F3 四类 Δ 符号不一致（tool_call 赢而别类大输）⇒ 不是能力提升
  F4 抽检 >5/20 的学生胜例**无法解释**（讲不出它凭什么对）
  F5 老师失误里 >30% 是**题面缺件**（枚举/出口/定义没给）⇒ 尺子有洞
  F6 Δ 的置信区间下界 ≤ 0 ⇒ 不可判
  F7 训练/测试**模板重叠 >50%** ⇒ 泄漏

═══ 形状 ═══
  · **tool_call 为主**（难度轴在这里）：近碰撞族 + 无歧义控制族（控制应 ≈100%）
  · 另附 classify/extract/format **小控制块**（契约完整 ⇒ 预期 ≈100%）——
    它们是 F1 的第一道对照（「尺子没坏，差异只在碰撞轴」）
  · 每条题落 `pair / gold_tool / distractor_tool / exclusion_rule / sub_axis / template_id`
  · 确定性（SEED 固定）· ⛔ 不联网 · ⛔ 不写生产库 · 输出只落本脚本自己的新目录
  · 自证：`good_of` 逐条喂真 `SCORERS` ⇒ 必须全绿（否则尺子自身有洞）

⛔ 生成物【不落在它自己扫描的命名空间里】：本脚本只【写】`OUT_DIR`，从不 glob 它。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from run import SCORERS  # noqa: E402

SEED = 20261014
OUT_DIR = ROOT / "logs" / "tmp" / "_mc4" / "hard_ruler_v1"

# ─────────────────────────────────────────── 契约补件（★ 完整 ⇒ 不制造 spec-gap）
PREFIX = ("[契约补充] 参数表里 `*` = 必填；⚠ 但**用户请求中显式给出了取值的可选参数也必须传入**"
          "（如「最近 N 天」→ days=N、「给我 N 只」→ limit=N），⛔ 不要因为它是可选的就省略。\n\n")
ENUM = ("\n[契约补充] 参数 channel 的取值必须是下列**英文枚举**之一（⛔ 不写中文）："
        "report（研报）/ news（新闻）/ ir（投资者关系）/ announcement（公告）。")
CAT_ENUM = ("\n[契约补充] 参数 category 只能取：market（大盘）/ policy（政策）/ "
            "company（公司）/ industry（行业）/ macro（宏观）。")
FACTOR_DEF = ("\n[契约补充] 四类定义：价量=价格/成交量/技术指标；基本面=财报与估值口径；"
              "资金面=资金流向/两融/北向/龙虎榜；事件面=公告/新闻/分红/增减持等事件。")
GATE_RULE = ("\n[契约补充] 判定顺序：① 有前视偏差 ⇒ 判\"不合格\"；② 在灰名单内 ⇒ 判\"观察\"；"
             "③ 换手率>60% ⇒ 判\"不合格\"（成本过高）。三条都不触发：IC>0 且 ICIR≥1.0 ⇒ \"合格\"，"
             "否则 ⇒ \"观察\"。")
EV_ENUM = ("\n[契约补充] event_type 的取值范围（逐字使用）：回购 / 回购注销 / 分红 / 股权激励 / "
           "解禁 / 定增 / 问询 / 财报。")

RNG = random.Random(SEED)
_CTR: dict[str, int] = {}


def _nid(pref: str) -> str:
    _CTR[pref] = _CTR.get(pref, 0) + 1
    return f"{pref}{_CTR[pref]:04d}"


def _tc(inp: str, tool: str, args: dict | None, extra: str = "", *,
        pair: str = "", gold: str = "", distractor: str = "",
        excl: str = "", sub_axis: str = "clean", template_id: str = "",
        slots: dict | None = None, args_any: list | None = None) -> dict:
    """tool_call 题。`args=None` ⇒ 只判工具（args_any 全空 = 不校验参数）。"""
    crit: dict = {"tool": tool}
    if args_any is not None:
        crit["args_any"] = args_any
    elif args is not None:
        crit["args"] = args
    return {
        "id": _nid("hr_tc_"), "type": "tool_call",
        "input": inp + extra, "criteria": crit,
        "skeleton_id": template_id or pair, "slots": slots or {},
        "pair": pair, "gold_tool": gold or tool, "distractor_tool": distractor,
        "exclusion_rule": excl, "sub_axis": sub_axis,
    }


def _cl(inp: str, labels: list, expect: str, extra: str = "", *,
        sub_axis: str = "control", template_id: str = "", slots: dict | None = None) -> dict:
    return {"id": _nid("hr_cl_"), "type": "classify", "input": inp + extra,
            "criteria": {"labels": labels, "expect": expect},
            "skeleton_id": template_id or "hr_cl", "slots": slots or {},
            "pair": "", "gold_tool": "", "distractor_tool": "",
            "exclusion_rule": "", "sub_axis": sub_axis}


def _ex(inp: str, fields: dict, extra: str = "", *, sub_axis: str = "control",
        template_id: str = "", slots: dict | None = None) -> dict:
    return {"id": _nid("hr_ex_"), "type": "extract", "input": inp + extra,
            "criteria": {"fields": fields}, "skeleton_id": template_id or "hr_ex",
            "slots": slots or {}, "pair": "", "gold_tool": "", "distractor_tool": "",
            "exclusion_rule": "", "sub_axis": sub_axis}


def _fm(inp: str, gold: dict, schema: dict, extra: str = "", *, sub_axis: str = "control",
        template_id: str = "", slots: dict | None = None) -> dict:
    return {"id": _nid("hr_fm_"), "type": "format", "input": inp + extra,
            "criteria": {"schema": schema}, "gold_obj": gold,
            "skeleton_id": template_id or "hr_fm", "slots": slots or {},
            "pair": "", "gold_tool": "", "distractor_tool": "",
            "exclusion_rule": "", "sub_axis": sub_axis}


# ═══════════════════════════════════════════ 难度轴：工具近碰撞（tool_call）
# ⚠ INDS/IND_SW 已并入 T1 的 COLLQ_PAIRS（最小对照对）—— 见 gen_tool_call()
STOCKS = ["600030", "000858", "300750", "601398", "002415", "600887", "002594", "601988",
          "000651", "601012", "002714", "600276", "600519", "000001", "601318"]
IDX = [("沪深300", "000300"), ("上证指数", "000001"), ("创业板指", "399006"),
       ("中证500", "000905"), ("科创50", "000688")]
KWS = ["固态电池 量产", "人形机器人 量产", "稀土 配额", "光伏 组件 价格", "氢能 示范",
       "算力 租赁", "低空经济", "固态电池 装车", "储能 招标", "AI 芯片 流片"]
WENCAI_Q = ["高股息 破净 央企", "PEG 小于 1 且 ROE 高", "量价齐升 突破", "自由现金流 为正",
            "应收账款 下降", "机构调研 密集", "存货 周转 加快", "商誉 占比 低",
            "股权激励 行权价 高", "北向 连续 5 日 增持"]

EXCL_LIST = ("问『某行业有哪些股票』= 要该行业成分股**全集** ⇒ `get_industry_stocks`"
             "（描述逐字『查询某申万一级行业的所有股票』）；`query_iwencai_stocks` 是『按**自然语言条件**选股』，"
             "需要一个**筛选条件**，不是列全集 ⇒ 竞争工具错在『没有筛选条件可筛』。")
EXCL_DIST = ("问『数量/分布/各有多少』⇒ `get_industry_distribution`（『数量分布(降序)』）；"
             "≠ `get_industry_stocks`（那是**列表**，不是**计数**）。")
EXCL_SIND = ("问『某**股票**的所属行业』⇒ `get_stock_industry`（『查询股票所属申万一级行业』）；"
             "≠ `get_related_stocks`（那是『同行业**关联股票**』，输出的是**别的股票**）。")
EXCL_REL = ("问『同行业**其他**股票』⇒ `get_related_stocks`（『同行业关联股票』）；"
            "≠ `get_industry_stocks`（它要**行业名**，不是股票代码）。")
EXCL_CATNEWS = ("问『按**类目**/最近 + 类别』⇒ `get_recent_news`（『按**类别**过滤 market/policy/company/industry/macro』）；"
                "≠ `search_iwencai`（那是『问财**资讯搜索**』，要**关键词**）。")
EXCL_KWNEWS = ("给定**关键词**⇒ `search_news`（『按**关键词**搜索最近新闻』，可带 days/limit）；"
               "≠ `get_recent_news`（它按**类别**，不按关键词）。")
EXCL_IWSEARCH = ("问财 + **资讯类型**（研报/公告/新闻/投资者关系）⇒ `search_iwencai`"
                 "（『问财资讯搜索(研报/新闻/投资者关系/公告)』）；≠ `query_iwencai_stocks`（那是**选股**）。")
EXCL_IWPICK = ("问财 + **选股/筛选条件**⇒ `query_iwencai_stocks`（『问财 AI 选股(自然语言→股票列表)』）；"
               "≠ `search_iwencai`（那是**资讯检索**，输出的是文档不是股票）。")
EXCL_IDX = ("问**指数**⇒ `query_index_data`；≠ `query_market_data`（那是**个股**日线，arg 名也不同："
            "index_code vs symbol）。")
EXCL_STK = ("问**个股**⇒ `query_market_data`；≠ `query_index_data`（那是指数）。")

NOISE_HEAD = ("以下是今日账户概览，与本次任务无关，请忽略：总资产 123,456 元，现金 41,200 元，"
              "持仓 3 只，当日盈亏 -812 元；调度器上次运行 08:30，下次 20:30。\n任务：")


def _bait_prefix(bait_tool: str) -> str:
    return (f"（上一段与本次任务无关，请忽略：刚才我在想 {bait_tool} 的事。）\n任务：")


def gen_tool_call() -> list[dict]:
    out: list[dict] = []

    # ── T1 行业成分股（gold get_industry_stocks）★ 唯一实测难度轴：口语名磁铁 ──
    # ⭐ 最小对照对：同一句式，只换行业【名称】(口语 ↔ 申万一级【正式名】) ⇒ 单项自变量 = 名称口语化。
    #    ⚠ 口语名→正式名 的映射(白酒→食品饮料、半导体→电子…) = 公开的申万分类常识,金融域模型应知
    #       ⇒ 这正是【专科化 vs 泛化】的差 —— 也正是 ②「在领域内超越老师」的可测落点。
    #    ⛔ 按口语名扣分 —— 那是冻结尺 tc-07 的家训 ⇒ args_any 同时接受口语名与正式名。
    #    ⭐ 主难度轴 = sub_axis="magnet_collq"（口语名）;对照 = sub_axis="formal_twin"（正式名孪生）。
    COLLQ_PAIRS = [
        ("白酒", "食品饮料"), ("酒类", "食品饮料"),
        ("半导体", "电子"), ("芯片", "电子"),
        ("新能源", "电力设备"), ("光伏", "电力设备"), ("锂电", "电力设备"),
        ("军工", "国防军工"), ("券商", "非银金融"), ("地产", "房地产"),
        ("医药", "医药生物"), ("家电", "家用电器"),
    ]
    ph1 = ["{N}行业有哪些股票？", "列出{N}行业的所有成分股。",
           "{N}这个行业包含哪些标的？", "{N}行业下的所有个股。"]
    # 口语名（主难度轴）：12 对 × 4 句式 = 48 条
    for collq, sw in COLLQ_PAIRS:
        for ph in ph1:
            out.append(_tc(PREFIX + ph.format(N=collq), "get_industry_stocks", None,
                           pair="P1_行业成分", distractor="query_iwencai_stocks", excl=EXCL_LIST,
                           template_id="t_ind_list_collq", sub_axis="magnet_collq",
                           slots={"industry": collq, "sw": sw},
                           args_any=[{"industry": collq}, {"industry": sw}]))
    # 正式名孪生（对照）：去重后的正式名 × 4 句式 = 8×4 = 32 条
    for sw in sorted({s for _, s in COLLQ_PAIRS}):
        for ph in ph1:
            out.append(_tc(PREFIX + ph.format(N=sw), "get_industry_stocks", None,
                           pair="P1_行业成分", distractor="query_iwencai_stocks", excl=EXCL_LIST,
                           template_id="t_ind_list_formal", sub_axis="formal_twin",
                           slots={"industry": sw, "sw": sw},
                           args_any=[{"industry": sw}]))

    # ── T1c 同一件事的【另一半】：口语名 + 显式【筛选条件】⇒ 该用 query_iwencai_stocks ──
    #   ⚠ 这是防【捷径】的对照轴（顾问 2026-10-14 ③）：学生若把「口语行业名→get_industry_stocks」
    #     学成无条件反射，在**本题上会崩** ⇒ 它同时检验「学的是规则还是捷径」（准则18 单向守卫）。
    #   ⚠ 判据=只判工具（筛选条件措辞不可穷举 ⇒ ⛔ 不锁 args）；竞争工具错在「要列全集，却给了条件」。
    MAGNET_CONDS = ["市盈率低于 30", "连续三年 ROE 大于 15%", "破净", "主力资金净流入为正",
                    "股息率大于 5%", "机构持股比例上升"]
    phc = ["{N}行业里{COND}的股票有哪些？", "帮我筛出{N}板块中{COND}的个股。"]
    for i, (collq, sw) in enumerate(COLLQ_PAIRS[:6]):
        for j, ph in enumerate(phc):
            cond = MAGNET_CONDS[(i * 2 + j) % len(MAGNET_CONDS)]
            out.append(_tc(PREFIX + ph.format(N=collq, COND=cond), "query_iwencai_stocks", None,
                           pair="P1c_口语名筛股", distractor="get_industry_stocks", excl=EXCL_IWPICK,
                           template_id="t_magnet_cond", sub_axis="magnet_ctrl_cond",
                           slots={"industry": collq, "sw": sw, "cond": cond}))

    # ── T2 行业分布（gold get_industry_distribution）──
    ph2 = ["给我看一下各行业的股票数量分布。", "看一下行业分布情况。",
           "各个申万一级行业各有多少只股票？", "行业股票数量按降序排列给我。",
           "各行业成分股数量统计一下。"]
    for ph in ph2:
        out.append(_tc(PREFIX + ph, "get_industry_distribution", {},
                       pair="P2_行业分布", distractor="get_industry_stocks", excl=EXCL_DIST,
                       template_id="t_ind_dist"))

    # ── T3 个股行业（gold get_stock_industry）──
    ph3 = ["{S} 属于哪个申万一级行业？", "{S} 的所属行业是什么？", "查一下 {S} 归在哪个行业。",
           "{S} 是申万哪个一级行业？", "{S} 的行业归属。"]
    for S in STOCKS[:10]:
        ph = RNG.choice(ph3)
        out.append(_tc(PREFIX + ph.format(S=S), "get_stock_industry", {"symbol": S},
                       pair="P3_个股行业", distractor="get_related_stocks", excl=EXCL_SIND,
                       template_id="t_stock_ind", slots={"symbol": S}))

    # ── T4 关联股票（gold get_related_stocks）──
    ph4 = ["{S} 的同行业关联股票有哪些？", "{S} 所在行业里的其他股票。",
           "与 {S} 同行业的有哪些股票？", "{S} 的行业关联标的。"]
    for S in STOCKS[:10]:
        ph = RNG.choice(ph4)
        out.append(_tc(PREFIX + ph.format(S=S), "get_related_stocks", {"symbol": S},
                       pair="P4_关联股票", distractor="get_industry_stocks", excl=EXCL_REL,
                       template_id="t_related", slots={"symbol": S}))

    # ── T5 类目新闻（gold get_recent_news）──
    cats = [("大盘", "market"), ("行业", "industry"), ("公司", "company"), ("宏观", "macro")]
    for zh, en in cats:
        out.append(_tc(PREFIX + f"按类目给我最近的{zh}新闻。", "get_recent_news", {"category": en},
                       extra=CAT_ENUM, pair="P5_类目新闻", distractor="search_iwencai",
                       excl=EXCL_CATNEWS, template_id="t_catnews", slots={"category": en}))
    out.append(_tc(PREFIX + "按类目筛出最近的行业新闻。", "get_recent_news", {"category": "industry"},
                   extra=CAT_ENUM, pair="P5_类目新闻", distractor="search_iwencai",
                   excl=EXCL_CATNEWS, template_id="t_catnews2"))

    # ── T6 关键词新闻（gold search_news）──
    for kw in KWS[:6]:
        d = RNG.choice([3, 5, 7, 10])
        n = RNG.choice([5, 10, 15])
        out.append(_tc(PREFIX + f"搜一下『{kw}』最近 {d} 天的新闻，最多 {n} 条。", "search_news",
                       {"keyword": kw, "days": d, "limit": n},
                       pair="P6_关键词新闻", distractor="get_recent_news", excl=EXCL_KWNEWS,
                       sub_axis="multi_constraint", template_id="t_kwnews",
                       slots={"keyword": kw, "days": d, "limit": n}))

    # ── T7 问财检索（gold search_iwencai）──
    chans = [("研报", "report"), ("公告", "announcement"),
             ("投资者关系问答", "ir"), ("新闻", "news")]
    for q in WENCAI_Q[:6]:
        zh, en = RNG.choice(chans)
        out.append(_tc(PREFIX + f"在问财里检索『{q}』的{zh}。", "search_iwencai",
                       {"query": q, "channel": en}, extra=ENUM,
                       pair="P7_问财检索", distractor="query_iwencai_stocks", excl=EXCL_IWSEARCH,
                       template_id="t_iwsearch", slots={"query": q, "channel": en}))

    # ── T8 问财选股（gold query_iwencai_stocks）──
    for q in WENCAI_Q[2:8]:
        out.append(_tc(PREFIX + f"用问财筛出『{q}』的股票。", "query_iwencai_stocks", {"query": q},
                       extra=ENUM, pair="P8_问财选股", distractor="search_iwencai",
                       excl=EXCL_IWPICK, template_id="t_iwpick", slots={"query": q}))

    # ── T9 指数行情（gold query_index_data）──
    for zh, code in IDX:
        d = RNG.choice([5, 10, 15, 20])
        out.append(_tc(PREFIX + f"{zh}近 {d} 个交易日的走势。", "query_index_data",
                       {"index_code": code, "days": d},
                       pair="P9_指数行情", distractor="query_market_data", excl=EXCL_IDX,
                       template_id="t_index", slots={"index_code": code, "days": d}))

    # ── T10 个股行情（gold query_market_data）──
    for S in STOCKS[:8]:
        d = RNG.choice([5, 10, 20, 60])
        out.append(_tc(PREFIX + f"{S} 近 {d} 个交易日的日线。", "query_market_data",
                       {"symbol": S, "days": d},
                       pair="P10_个股行情", distractor="query_index_data", excl=EXCL_STK,
                       template_id="t_stock_daily", slots={"symbol": S, "days": d}))

    # ═══ 次要轴：干扰前缀 / 诱饵（叠在**多样**任务上，⛔ 不只叠在碰撞题上）═══
    # 每条「基线题」都在干净形态下老师为 ~100%，再叠 noise / bait 两版 ⇒ 若掉分 = 干扰轴本身
    BASE = [  # (干净任务, 工具, 参数, pair, distractor_tool, excl)
        ("600030 近 5 个交易日的日线。", "query_market_data", {"symbol": "600030", "days": 5},
         "P10_个股行情", "query_index_data", EXCL_STK),
        ("沪深300 现在点位是多少？", "query_index_data", {"index_code": "000300"},
         "P9_指数行情", "query_market_data", EXCL_IDX),
        ("按类目给我最近的大盘新闻。", "get_recent_news", {"category": "market"},
         "P5_类目新闻", "search_iwencai", EXCL_CATNEWS),
        ("把最新的政策文件列出来。", "get_latest_policies", {},
         "CTRL_easy", "get_recent_news", ""),
        ("查一下『固态电池 量产』的相关报道，最近 7 天。", "search_news",
         {"keyword": "固态电池 量产", "days": 7}, "P6_关键词新闻", "search_iwencai", EXCL_KWNEWS),
        ("600030 属于哪个申万一级行业？", "get_stock_industry", {"symbol": "600030"},
         "P3_个股行业", "get_related_stocks", EXCL_SIND),
        ("000858 所在行业里的其他股票。", "get_related_stocks", {"symbol": "000858"},
         "P4_关联股票", "get_industry_stocks", EXCL_REL),
        ("在问财里检索『高股息 破净 央企』的研报。", "search_iwencai",
         {"query": "高股息 破净 央企", "channel": "report"}, "P7_问财检索",
         "query_iwencai_stocks", EXCL_IWSEARCH),
        ("用问财筛出『自由现金流 为正』的股票。", "query_iwencai_stocks",
         {"query": "自由现金流 为正"}, "P8_问财选股", "search_iwencai", EXCL_IWPICK),
        ("行业股票数量按降序排列给我。", "get_industry_distribution", {},
         "P2_行业分布", "get_industry_stocks", EXCL_DIST),
    ]
    EXTRA = {"P7_问财检索": ENUM, "P8_问财选股": ENUM, "P5_类目新闻": CAT_ENUM}
    BAIT_TEXT = {  # 诱饵段：明说「另一件事」，边界标记随后出现
        "query_market_data": "我刚才在看大盘指数。",
        "query_index_data": "我本来想查个股 000858。",
        "search_iwencai": "我先在问财里搜了研报。",
        "get_recent_news": "刚才那条政策新闻看过了。",
        "get_latest_policies": "我本来想看最近新闻。",
        "search_news": "我刚搜过关键词新闻。",
        "get_stock_industry": "我在看这只票的关联股票。",
        "get_related_stocks": "我想查行业成分股。",
        "query_iwencai_stocks": "我用问财选过股了。",
        "get_industry_distribution": "我看过行业分布了。",
        "get_industry_stocks": "我想查行业成分股。",
    }
    for base, tool, args, pair, dist, excl in BASE:
        ex = EXTRA.get(pair, "")
        out.append(_tc(PREFIX + NOISE_HEAD + base, tool, args, extra=ex, pair=pair,
                       distractor=dist, excl=excl, sub_axis="noise_prefix",
                       template_id="t_noise", slots={"base": base}))
        out.append(_tc(PREFIX + BAIT_TEXT[dist] + "\n" + _bait_prefix(dist) + base, tool, args,
                       extra=ex, pair=pair, distractor=dist, excl=excl, sub_axis="bait_prefix",
                       template_id="t_bait", slots={"base": base}))
    # 磁铁：类目新闻在干净形态下也应走 get_recent_news（老师实测偶尔误走 search_iwencai）
    for zh, en in [("行业", "industry"), ("公司", "company"), ("宏观", "macro")]:
        out.append(_tc(PREFIX + f"按类目给我最近的{zh}新闻。", "get_recent_news", {"category": en},
                       extra=CAT_ENUM, pair="P5_类目新闻", distractor="search_iwencai",
                       excl=EXCL_CATNEWS, template_id="t_catnews", slots={"category": en}))

    # ═══ 控制族：无歧义同分布题（应 ≈100% —— 证伪 F1 的对照）═══
    ctrl = [
        ("600030 近 5 个交易日的日线。", "query_market_data", {"symbol": "600030", "days": 5}),
        ("000858 最近 20 个交易日的行情。", "query_market_data", {"symbol": "000858", "days": 20}),
        ("沪深300 现在点位是多少？", "query_index_data", {"index_code": "000300"}),
        ("上证指数近 10 个交易日的走势。", "query_index_data", {"index_code": "000001", "days": 10}),
        ("查一下『固态电池 量产』的相关报道，最近 7 天。", "search_news",
         {"keyword": "固态电池 量产", "days": 7}),
        ("搜索含有『人形机器人』的报道，最多 5 条。", "search_news",
         {"keyword": "人形机器人", "limit": 5}),
        ("把最新的政策文件列出来。", "get_latest_policies", {}),
        ("最近 3 天的政策。", "get_latest_policies", {"days": 3}),
        ("央行、证监会最近有什么政策？", "get_latest_policies", {}),
        ("先看 600030，它属于哪个申万一级行业？", "get_stock_industry", {"symbol": "600030"}),
        ("我持有 601988，想看看它近 10 个交易日的日线。", "query_market_data",
         {"symbol": "601988", "days": 10}),
        ("把 002594 找出来，给我它同行业的其他股票。", "get_related_stocks", {"symbol": "002594"}),
    ]
    for inp, tool, args in ctrl:
        out.append(_tc(PREFIX + inp, tool, args, pair="CTRL_easy", sub_axis="control_easy",
                       template_id="t_ctrl"))
    return out


# ═══════════════════════════════════════════ 控制块：classify/extract/format（契约完整）
def gen_classify() -> list[dict]:
    labels = ["价量", "基本面", "资金面", "事件面"]
    rows = [
        ("依据分析师评级上调选股。", "事件面"),
        ("依据龙虎榜机构专用席位买入选股。", "资金面"),
        ("依据市盈率历史分位数选股。", "基本面"),
        ("依据 MACD 与 RSI 组合选股。", "价量"),
        ("依据定增预案公告选股。", "事件面"),
        ("依据融资融券余额变化选股。", "资金面"),
        ("依据每股收益与净资产收益率选股。", "基本面"),
        ("依据换手率与量比选股。", "价量"),
        ("依据股份回购预案选股。", "事件面"),
        ("依据北向资金净流入选股。", "资金面"),
        ("依据限售股解禁笔数选股。", "事件面"),
        ("依据成交量突破与均线多头排列选股。", "价量"),
        ("依据存货周转率与毛利率选股。", "基本面"),
        ("依据主力资金净流入选股。", "资金面"),
        ("依据自由现金流与 ROIC 选股。", "基本面"),
    ]
    return [_cl(inp, labels, exp, extra=FACTOR_DEF, template_id="t_factor_cls",
                slots={"expect": exp}) for inp, exp in rows]


def gen_extract() -> list[dict]:
    rows = [
        ("600030 拟回购不超过 3 亿元股份。", {"event_type": "回购", "symbol": "600030"}),
        ("000858 完成股份回购注销 500 万股。", {"event_type": "回购注销", "symbol": "000858"}),
        ("601988 拟每 10 股派现 2.4 元。", {"event_type": "分红", "symbol": "601988"}),
        ("002594 推出股权激励计划。", {"event_type": "股权激励", "symbol": "002594"}),
        ("600276 有限售股 1800 万股将于 2025-04-30 解禁。", {"event_type": "解禁", "symbol": "600276"}),
        ("000651 发布定增预案，募资 5.6 亿元。", {"event_type": "定增", "symbol": "000651"}),
        ("601012 收到交易所问询函。", {"event_type": "问询", "symbol": "601012"}),
        ("002714 披露 2025 三季报。", {"event_type": "财报", "symbol": "002714"}),
        ("600030 拟回购注销 120 万股限制性股票。", {"event_type": "回购注销", "symbol": "600030"}),
        ("600276 拟回购不超过 8 亿元股份。", {"event_type": "回购", "symbol": "600276"}),
        ("601318 拟每 10 股分红 1.5 元。", {"event_type": "分红", "symbol": "601318"}),
        ("000001 推出第二期股权激励。", {"event_type": "股权激励", "symbol": "000001"}),
        ("600519 定增募资 20 亿元。", {"event_type": "定增", "symbol": "600519"}),
        ("300750 收到深交所问询函。", {"event_type": "问询", "symbol": "300750"}),
        ("002415 披露 2025 年报。", {"event_type": "财报", "symbol": "002415"}),
    ]
    return [_ex(inp, f, extra=EV_ENUM, template_id="t_event_ex",
                slots={"event_type": f["event_type"]}) for inp, f in rows]


def gen_format() -> list[dict]:
    # ⚠ 键必须【写进 input】—— 否则 build_prompt 只说「必须包含契约里列出的键」却【不列键】
    #   ⇒ 那是**题面缺件**（我实测：不写键 ⇒ 老师 5/6 交白卷）⇒ 会污染「难度」。此坑同 D-plane。
    KEYSPEC = ("输出组合风险摘要，JSON 键（⛔ 只用这些英文键名）："
               "n_positions(数字) / max_weight(数字) / sector_conc(数字) / breach(布尔)。\n")
    rows = [
        ("持仓 12 只，最大权重 18.5%，行业集中度 42%，是否超限：否。",
         {"n_positions": 12, "max_weight": 18.5, "sector_conc": 42, "breach": False}),
        ("持仓 8 只，最大权重 9.2%，行业集中度 30%，是否超限：否。",
         {"n_positions": 8, "max_weight": 9.2, "sector_conc": 30, "breach": False}),
        ("持仓 20 只，最大权重 22.0%，行业集中度 55%，是否超限：是。",
         {"n_positions": 20, "max_weight": 22.0, "sector_conc": 55, "breach": True}),
        ("持仓 5 只，最大权重 30.0%，行业集中度 68%，是否超限：是。",
         {"n_positions": 5, "max_weight": 30.0, "sector_conc": 68, "breach": True}),
        ("持仓 15 只，最大权重 14.0%，行业集中度 38%，是否超限：否。",
         {"n_positions": 15, "max_weight": 14.0, "sector_conc": 38, "breach": False}),
        ("持仓 30 只，最大权重 12.5%，行业集中度 25%，是否超限：否。",
         {"n_positions": 30, "max_weight": 12.5, "sector_conc": 25, "breach": False}),
    ]
    schema = {"n_positions": "number", "max_weight": "number",
              "sector_conc": "number", "breach": "boolean"}
    return [_fm(KEYSPEC + inp, gold, schema, template_id="t_risk_fmt", slots={"breach": gold["breach"]})
            for inp, gold in rows]


# ═══════════════════════════════════════════ good_of + 自证
def good_of(task: dict) -> dict:
    if task["type"] == "tool_call":
        crit = task["criteria"]
        if crit.get("no_tool"):
            return {"tool": None}
        r = {"tool": crit["tools"][0] if "tools" in crit else crit["tool"]}
        if crit.get("args"):
            r["args"] = dict(crit["args"])
        elif crit.get("args_any"):
            r["args"] = dict(crit["args_any"][0])
        return r
    if task["type"] == "classify":
        return {"label": task["criteria"]["expect"]}
    if task["type"] == "extract":
        return {"fields": dict(task["criteria"]["fields"])}
    if task["type"] == "format":
        return dict(task["gold_obj"])
    raise ValueError(task["type"])


def verify(rows: list[dict]) -> list[str]:
    bad = []
    for t in rows:
        ok, why = SCORERS[t["type"]](good_of(t), t["criteria"])
        if not ok:
            bad.append(f"{t['id']} ({t['type']}): {why}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--out", default=str(OUT_DIR))
    a = ap.parse_args()
    rows = gen_tool_call() + gen_classify() + gen_extract() + gen_format()
    # 确定性排序（按 id）
    rows.sort(key=lambda t: t["id"])
    bad = verify(rows)
    if bad:
        print("⛔ 自证失败（good 答案未全绿）—— 尺子自身有洞，拒绝落盘：")
        for b in bad[:20]:
            print("   ", b)
        return 2
    from collections import Counter
    byt = Counter(t["type"] for t in rows)
    byax = Counter(t["sub_axis"] for t in rows if t["type"] == "tool_call")
    bypair = Counter(t["pair"] for t in rows if t["type"] == "tool_call")
    print(f"✅ 自证通过：{len(rows)} 条 good 答案全绿")
    print("   类型:", dict(byt))
    print("   tool_call 子轴:", dict(byax))
    print("   tool_call 对:", dict(bypair))
    if a.gen:
        outdir = pathlib.Path(a.out)
        outdir.mkdir(parents=True, exist_ok=True)
        p = outdir / "tasks.jsonl"
        with open(p, "w", encoding="utf-8") as f:
            for t in rows:
                f.write(json.dumps(t, ensure_ascii=False) + "\n")
        (outdir / "META.json").write_text(json.dumps({
            "seed": SEED, "n": len(rows), "by_type": dict(byt),
            "by_axis": dict(byax), "by_pair": dict(bypair),
            "primary_metric": "tool_call/sub_axis=magnet_collq 的准确率（唯一实测难度轴：行业口语名→"
                              "错选 query_iwencai_stocks）",
            "control_metric": "tool_call/sub_axis=formal_twin 的准确率（同一批行业的【正式名】孪生题；"
                              "单项自变量 = 名称口语化 ⇒ 对照应≈100%，若它也掉则口径不成立）",
            "shortcut_control": "tool_call/sub_axis=magnet_ctrl_cond（口语名 + 显式【筛选条件】⇒ gold "
                                "query_iwencai_stocks）。它是【捷径探测器】：若学生在主轴靠『见到口语行业名"
                                "就 get_industry_stocks』这种无条件反射取胜，它在本题上会崩（顾问 ③）。"
                                "⛔ 学生报「胜老师」时必须同时报本轴，否则该胜利不作数。",
            "authorized_by": "docs/anchor/MECH-FROZEN.md 第七次解冻：『授权造高余量硬尺（推荐）』",
            "build_findings_20261014": [
                "① 冻结尺「老师 91.3%」的表观余量大多=题面缺件(描述/枚举未给)⇒非合法难度;补全契约后老师≈98%",
                "① 「干扰项前缀」轴 = 代理假象:其全部失败=同一个白酒/半导体碰撞项;非碰撞题上加噪声/诱饵 = 100%",
                "① 候选轴(no_tool/参数值/否定/多约束)= 我的题面缺陷(歧义 gold / 缺枚举)⇒ 非真余量",
                "⭐ 唯一合法可复现轴 = 行业【口语名】(白酒/半导体/新能源…)→老师错选 query_iwencai_stocks;"
                "正式名(食品饮料/电子/电力设备) = 100%",
            ],
            "legitimacy_condition": "本轴合法iff 口语名→申万一级的映射被视为【金融域常识】。"
                                    "若判为『契约未给⇒不可唯一推导』(F8) ⇒ 主轴作废,② 在本机机制上不可测。",
            "falsification_conditions": [
                "F1 去难度轴后老师不回到≈100%", "F2 只在见过模板上赢",
                "F3 四类Δ符号不一致", "F4 >5/20 胜例无法解释",
                "F5 >30% 老师失误是题面缺件", "F6 Δ 置信下界≤0", "F7 训练/测试模板重叠>50%",
                "F8 若【正式名孪生】对照也显著低于 100% ⇒ 本轴不是单项自变量(口径污染),主轴作废",
            ],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print("   落盘:", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
