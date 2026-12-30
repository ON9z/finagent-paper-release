# -*- coding: utf-8 -*-
"""MC-4 **训练语料 v1** 生成器 —— 形状由 DeepSeek 第 21/22 轮顾问裁（⛔ 不是我拍的）。

出处（逐字）：
  · 设计件 `docs/mc4-criterion-reanchor-and-separation-design-20261008.md` §6.1(c) 双源 · §6.5 干净题面 · §6.7 配比 · §6.8 tc34 兜底；
  · 顾问第 21 轮 `docs/audit-20261008/deepseek-mc4-round21-corpus-shape-20261008.md`（H1–H5）；
  · 顾问第 22 轮 `docs/audit-20261008/deepseek-mc4-round22-skeleton-collision-20261008.md`（J1/J2）—— ⚠ 第 21 轮 H1
    在「骨架字面量撞 203」这个**新测出的事实**上被推翻，本轮以 22 轮为准。

顾问裁决落到本文件的五件事（⛔ 逐条，不是我的概括）：
  J1 **(a) 重写**：训练骨架的**契约行**必须与 203 **零逐字碰撞**（`exact_collision_203 == 0`）。
     目标不是「诚实标注」，是：`S_train ∩ S_203 = ∅` ⇒ **C0=202 才仍然是能力门**。
     顾问原话：「**模板复用不污染能力门的唯一条件是：这些复用模板实例不在能力门评分集合里。**」
     ⇒ 本文件改写 extract（换**字段集**）、classify（换**标签集**）、format（换 **schema**），⛔ 不是换标点/同义词。
  J1 `S(x)` 定义（顾问给的）：extract/format/classify = **归一化契约行**（classify 三行题要把「规则：」行也纳入）；
     tool_call = 归一化整行题面 + 工具签名。
  J2 `slot_value_disjoint` 的域 = **载荷槽位**；排除**仅**当 registry schema 有**显式 `enum`/`const`**。
     ⚠ 本仓实测：`get_tool_registry().schemas()` **13 个工具里没有任何 key 带 `enum`/`const`**
     ⇒ 排除表**为空** ⇒ 域 = **全部声明槽位**（⚠ 这比顾问设想**更严**，不是更松）。
     另记 `enum_arg_reuse`（新实例的答案值是否与 203 同工具同 arg 撞值）。
  H2 泄漏键两个（`input_fp` 同题面、`full_fp` 全文），`canonical` 写死。
  H4 老师答案由 `_mc4_teacher_fill.py` 事后填；未跑 ⇒ manifest 标降级（本文件**只落 `y_hard`**）。
  H5 bf16 已由 `scripts/mc4_qlora_smoke.py` 重跑那道门解决（本文件不涉及 dtype）。

⭐ 判据一律**照抄** `evals/run.py` 的 `_score_*`（⛔ 不另立打分口径）。
⛔ 纯离线：不联网、不连生产库、不执行 DDL。
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from run import (SCORERS, build_prompt, load_tasks,                         # noqa: E402
                 _score_classify, _score_extract, _score_format, _score_tool_call)
from _gen_tool_contract_v1 import good_of as _good_of_203                   # noqa: E402

FROZEN = HERE / "frozen"
TC203 = FROZEN / "tool_contract_v1" / "tasks.jsonl"
P3_TASKS = FROZEN / "p3_semantic_v1" / "tasks.jsonl"
SHOT_BANK = FROZEN / "mc4_shot_bank_v1.json"

# ══════════════════════════════════════════════════════════════ H3 配额
QUOTA_512 = {"tool_call": 208, "classify": 160, "extract": 96, "format": 48}
PROBE_PER_TYPE = 8          # §6.6 Q4：探针 = 32 条 / 8 条每类


# ══════════════════════════════════════════════════════════════ H2 canonical
def _cstr(x) -> str:
    """字符串规范化：NFC + 两端 strip + 内部空白折叠 + 全角空格折成普通空格。"""
    s = unicodedata.normalize("NFC", str(x)).replace("　", " ").strip()
    return " ".join(s.split())


def canon_answer(t: dict, ans: dict) -> dict:
    """答案按类型规范化（H2：`answer 按类型规范化`）。⛔ 只归形，⛔ 不改值。"""
    if t["type"] == "extract":
        return {"fields": {k: _cstr(v) for k, v in sorted((ans.get("fields") or {}).items())}}
    if t["type"] == "classify":
        return {"label": _cstr(ans.get("label"))}
    if t["type"] == "tool_call":
        tool = ans.get("tool")
        args = ans.get("args")
        return {"tool": None if tool is None else _cstr(tool),
                "args": None if args is None else {k: _cstr(v) for k, v in sorted(args.items())}}
    return {k: (_cstr(v) if isinstance(v, str) else v) for k, v in sorted(ans.items())}


def canonical(o) -> str:
    """H2：键排序 + 无多余空格的**字符串**（用于 sha256）。"""
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def input_fp(t: dict) -> str:
    """H2：**同题面**即泄漏（⛔ 与答案无关）⇒ 只看 (type, input)。"""
    return _sha(canonical({"t": t["type"], "input": _cstr(t["input"])}))


def full_fp(t: dict) -> str:
    """H2：全文键 = (type, input, 规范化答案)。"""
    return _sha(canonical({"t": t["type"], "input": _cstr(t["input"]),
                           "a": canon_answer(t, good_of(t))}))


# ══════════════════════════════════════════════════════════════ J1 骨架键 S(x)
def contract_of(text: str, typ: str) -> str:
    """顾问 J1 的 `S(x)`：**契约行**。

    · tool_call：整行就是题面（实测 203 的 tool_call **53/53 全是 1 行**）⇒ `S` = 整行。
    · 其余：题面 = 契约行(1~2 行) + **最后一行是载荷** ⇒ `S` = 除末行外的全部（⚠ classify 的三行题
      会把「规则：」那行**一并纳入** —— 顾问点名要求的）。
    """
    if typ == "tool_call":
        return _cstr(text)
    lines = text.split("\n")
    return _cstr("\n".join(lines[:-1]))


# ══════════════════════════════════════════════════════════════ 干净题面（§6.5 Q3）
def clean_prompt(t: dict) -> str:
    """⛔ **已作废，⛔ 不再用于训练**（保留仅为可追溯）。

    它 = `build_prompt` 去掉 **`*` 标记** 与 **出口从句**（原 §6.5 Q3 的落法）。
    ⛔⛔ **2026-10-08 顾问第二十三轮 G2 推翻了它**（逐字：「**选 (a)：训练就用 `build_prompt` 原样，
      不要用 `clean_prompt`。**」，理由 = 训练题面 ≠ 评测题面会**污染归因**，
      且 `*`/出口从句**是有信息的契约，不是渲染件**）。
    ⇒ ⭐ 训练题面**一律取 `build_prompt` 原样**（= 评测同分布，同一函数产出，准则 32）。
    """
    p = build_prompt(t)
    kept = [ln for ln in p.split("\n") if not ln.startswith("若这条请求**不需要调用任何工具**")]
    out = []
    for ln in kept:
        if ln.startswith("可用工具（"):
            ln = ln.replace("`*` = 必填参数；", "").replace("*", "")
        out.append(ln)
    return "\n".join(out)


# ══════════════════════════════════════════════════════════════ 槽位值池（与 203 不重合）
def _walk(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from _walk(v)
    elif isinstance(o, (str, int, float)):
        yield o


def _used_values_203() -> set[str]:
    """203 的一切字面值（criteria 的值 + expect_values 的值）—— 过滤槽位池用。"""
    used: set[str] = set()
    for t in load_tasks(TC203):
        for v in _walk(t.get("criteria", {})):
            used.add(_cstr(v))
        for v in _walk(t.get("expect_values", {})):
            used.add(_cstr(v))
    return used


_USED_203 = _used_values_203()
_CODES_203 = {s for s in _USED_203 if len(s) == 6 and s.isdigit()}


def _pool_from(cands: list, used: set[str]) -> list:
    return [c for c in cands if _cstr(c) not in used]


# ══════════════════════════════════════════════════════════════ 骨架（手写 · J1(a) 全新契约行）
# ⚠ 每条骨架 = `(sid, type, 题面模板, {槽位名: 值列表}, criteria 构造[, expect_values 构造])`。
#   ⛔ 契约行必须与 203 **零逐字碰撞**（`verify_skeleton_disclosure` 当场断言）。
def _skeletons() -> list[dict]:
    used = _USED_203
    # ⚠ 池子大小由 H3 配额反推（`build()` 按**容量比例**分配；容量不够它当场响亮抛「扩池」）。
    #   203 已用 39 个证券代码（本轮实测）⇒ 下面 40 个与之无交集（`_pool_from` 再兜一次）。
    codes = _pool_from(
        ["600000", "000002", "600887", "000063", "600009", "002001", "600585", "601899",
         "000538", "002032", "300760", "600104", "000333", "002142", "600900", "601288",
         "600028", "601857", "000895", "600690", "000100", "002050", "600438", "601390",
         "600050", "002475", "600176", "601633", "000776", "600309", "002241", "601111",
         "600089", "000625", "600570", "600196", "000998", "601601", "600362", "000860"],
        _CODES_203)
    days = _pool_from([2, 3, 5, 8, 11, 15, 20, 30, 45, 60, 90, 120], used)
    nums = _pool_from(["1.37", "2.04", "5.61", "0.93", "3.08", "6.72",
                       "8.15", "0.47", "4.29", "7.63", "1.92", "5.38"], used)
    ints = _pool_from(["4200", "7300", "9800", "11500", "2600", "15400"], used)
    kws = _pool_from(
        ["固态电池 电解质", "光伏 硅料", "算力 光模块", "低空经济", "稀土永磁", "人形机器人",
         "氢能 电解槽", "半导体 光刻胶", "创新药 出海授权", "白酒 动销", "军工 订单",
         "培育钻石", "合成生物", "可控核聚变", "AI 应用 落地", "车路云一体化",
         "卫星互联网", "脑机接口", "钙钛矿", "超导 材料", "虚拟电厂", "绿电 交易",
         "数据要素 确权", "自动驾驶 法规", "钠离子电池", "商业航天", "中特估 分红",
         "家电 出海", "预制菜 标准", "光模块 速率升级"], used)
    iq = _pool_from(
        ["高股息 破净", "PEG 小于1 成长", "近5日主力净流入 前50", "净利增速 超30% 低负债",
         "ROE 连续3年 上升", "股价 创新高 缩量", "北向资金 连续增持", "自由现金流 为正 高分红",
         "毛利率 环比改善", "机构调研 密集 小市值", "破净 央企 高分红", "次新股 换手率 高",
         "商誉 占比 低 成长", "存货周转 加快", "应收账款 下降 营收增长", "研发投入 占比 高",
         "股权激励 行权价 高于现价", "限售股 解禁 前 减持", "定增 破发", "可转债 转股溢价 低",
         "分红率 提升 连续", "基金重仓 增持", "社保基金 新进", "QFII 增持",
         "大股东 增持 计划", "回购 注销 金额 大", "员工持股 计划 完成", "行业 景气 上行 龙头",
         "量价齐升 突破", "缩量 回踩 均线"], used)
    # ⚠ 申万一级 31 个，减去 203 已用的（医药生物/电力设备/银行/食品饮料/电子）⇒ 26 个。
    inds = _pool_from(
        ["农林牧渔", "基础化工", "钢铁", "有色金属", "家用电器", "纺织服饰", "轻工制造",
         "公用事业", "交通运输", "房地产", "商贸零售", "社会服务", "综合", "建筑材料",
         "建筑装饰", "国防军工", "计算机", "传媒", "通信", "非银金融", "汽车", "机械设备",
         "煤炭", "石油石化", "环保", "美容护理", "电子", "医药生物", "食品饮料", "银行",
         "电力设备"], used)
    idxs = _pool_from(
        ["000016", "000688", "399005", "000852", "000010", "000009", "399975", "399989",
         "000922", "000827", "000906", "399550", "000991", "399967", "000986", "000133",
         "000152", "399905", "000015", "399313", "000820", "000928", "000992", "399998",
         "000990", "399321", "000903", "000005", "000006", "000008"], used)
    # ⚠ 实测：registry 里 get_recent_news 的 description 列了 5 个类别
    #   (market/policy/company/industry/macro)，而 **203 只用了 3 个**(policy/company/macro)
    #   ⇒ `market` / `industry` 是**未被 203 用过的**枚举值 ⇒ 槽位值可判不相交。
    cats = _pool_from(["market", "industry"], used)
    pol_days = _pool_from([2, 3, 5, 7, 9, 11, 14, 18, 21, 25, 30, 40], used)
    fcts = _pool_from(["mom_20", "rev_5", "vol_60", "amt_20", "turn_5", "skew_20",
                       "kurt_60", "illiq_20", "beta_252", "alpha_20", "size_ln", "ep_ttm"], used)
    tiers = _pool_from(["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T11", "T12"],
                       used)
    # ⚠ **标签中性**来源标签 —— 把每条 classify 骨架的容量从 8 抬到 8×12（H3 要 160/4 = 40+ 每条）。
    srcs = [x for x in ["财联社", "证券时报", "上海证券报", "证券日报", "中国证券报", "第一财经",
                        "21世纪经济报道", "经济观察报", "界面新闻", "澎湃新闻", "每日经济新闻",
                        "新华财经"] if _cstr(x) not in used]
    hold_evs = [
        ("张姓账户当日买入 600 股，收盘后持仓增加。", "增持"),
        ("李姓账户当日卖出 400 股，收盘后持仓减少。", "减持"),
        ("王姓账户当日买入 200 股，收盘后持仓增加。", "增持"),
        ("赵姓账户当日卖出 750 股，收盘后持仓减少。", "减持"),
        ("周姓账户当日买入 1200 股，收盘后持仓增加。", "增持"),
        ("吴姓账户当日卖出 150 股，收盘后持仓减少。", "减持"),
        ("郑姓账户当日买入 900 股，收盘后持仓增加。", "增持"),
        ("孙姓账户当日未做任何委托，收盘持仓与前一日相同。", "不变"),
    ]
    # ⚠ 影响范围（⛔ 203 的 classify **没有这条轴**：203 只有 利好/利空/中性 · 开仓/加仓/减仓/清仓 ·
    #   价量/基本面/资金面/事件面 · 通过/拒绝 · 看多/看空/中性 · 上升/下降/震荡 共 6 套标签表）。
    scope_evs = [
        ("某上市公司发布股份回购预案。", "个股"),
        ("工信部延续新能源汽车购置税减免政策。", "行业"),
        ("央行宣布下调存款准备金率 0.5 个百分点。", "大盘"),
        ("美联储公布最新议息会议纪要。", "跨市场"),
        ("某公司实控人变更完成工商登记。", "个股"),
        ("光伏行业协会召集龙头企业讨论产能自律。", "行业"),
        ("证监会就程序化交易新规公开征求意见。", "大盘"),
        ("欧洲央行维持三大关键利率不变。", "跨市场"),
    ]
    stance_cases = [
        ("上方，斜率分别为 +0.5 与 +0.3", "进攻"),
        ("下方，斜率分别为 -0.2 与 -0.4", "防守"),
        ("上方，斜率分别为 +0.5 与 -0.4", "中性"),
        ("上方，斜率分别为 +0.5 与 -0.1", "中性"),
        ("下方，斜率分别为 -0.2 与 +0.3", "中性"),
        ("上方，斜率分别为 -0.2 与 +0.3", "中性"),
        ("下方，斜率分别为 +0.1 与 -0.3", "中性"),
        ("下方，斜率分别为 -0.5 与 -0.1", "防守"),
    ]
    noise_sigs = [
        ("头部券商首次覆盖并给出买入评级，目标价较现价高 30%。", "重大"),
        ("公司公告收到交易所年报问询函。", "重大"),
        ("公司发布年度业绩快报，净利润同比增长 12%。", "一般"),
        ("行业月度销量数据略超市场预期。", "一般"),
        ("公司披露一份常规的董事会决议公告。", "一般"),
        ("某公众号转发旧闻，未给出任何信源。", "噪声"),
        ("股吧出现匿名帖称公司将重组，无任何公告佐证。", "噪声"),
        ("聊天群里流传一张无出处的截图。", "噪声"),
    ]

    sk: list[dict] = []
    A = sk.append

    # ── tool_call（10 条；实测 203 的 tool_call 首行 53/53 互异 ⇒ 我的措辞本来就新）
    A(dict(sid="sk_tc_mkt", type="tool_call", tpl="{code} 最近 {d} 个交易日的日线行情。",
           slots={"code": codes, "d": days},
           crit=lambda s: {"tool": "query_market_data", "args": {"symbol": s["code"], "days": s["d"]}}))
    A(dict(sid="sk_tc_ind", type="tool_call", tpl="{code} 属于哪个申万一级行业？",
           slots={"code": codes},
           crit=lambda s: {"tool": "get_stock_industry", "args": {"symbol": s["code"]}}))
    A(dict(sid="sk_tc_news", type="tool_call", tpl="帮我查『{kw}』相关的新闻。",
           slots={"kw": kws},
           crit=lambda s: {"tool": "search_news", "args": {"keyword": s["kw"]}}))
    # ⚠ `channel` 在 registry 里**没有显式 enum**（四个值只写在 description 里）⇒ 按 J2 的机械判据
    #   它**在域内** ⇒ ⛔ 不许复用 203 的值：203 用了 {report, announcement, investor}（tc32/33/34）
    #   ⇒ 取第 4 个 `news`（description 逐字列出）⇒ `enum_arg_reuse` 归 false。
    A(dict(sid="sk_tc_iwencai", type="tool_call", tpl="问财里搜一下『{q}』相关的资讯。",
           slots={"q": iq},
           crit=lambda s: {"tool": "search_iwencai", "args": {"query": s["q"], "channel": "news"}}))
    A(dict(sid="sk_tc_indstocks", type="tool_call", tpl="列出『{ind}』行业的全部成分股。",
           slots={"ind": inds},
           crit=lambda s: {"tool": "get_industry_stocks", "args": {"industry": s["ind"]}}))
    A(dict(sid="sk_tc_related", type="tool_call", tpl="跟 {code} 同属一个行业的股票有哪些？",
           slots={"code": codes},
           crit=lambda s: {"tool": "get_related_stocks", "args": {"symbol": s["code"]}}))
    A(dict(sid="sk_tc_index", type="tool_call", tpl="{idx} 指数最近一段时间的表现。",
           slots={"idx": idxs},
           crit=lambda s: {"tool": "query_index_data", "args": {"index_code": s["idx"]}}))
    A(dict(sid="sk_tc_news_cat", type="tool_call", tpl="给我看看最近 {cat} 这一类的新闻。",
           slots={"cat": cats},
           crit=lambda s: {"tool": "get_recent_news", "args": {"category": s["cat"]}}))
    A(dict(sid="sk_tc_policies", type="tool_call", tpl="把最近 {d} 天发布的政策列出来。",
           slots={"d": pol_days},
           crit=lambda s: {"tool": "get_latest_policies", "args": {"days": s["d"]}}))
    # ⚠ `get_industry_distribution` **无参数** ⇒ 本骨架**没有槽位**（`slots={}`）⇒ 恰好 1 条实例。
    #   ⛔ 不为了满足守卫去编一个假槽位（那会让「值不相交」这句变成假的）。轮转取到第 2 次时
    #   `build()` 会**响亮地**抛「槽位用尽」（⛔ 不是静默跳过）。
    A(dict(sid="sk_tc_dist", type="tool_call", tpl="每个申万一级行业各有多少只股票？",
           slots={},
           crit=lambda s: {"tool": "get_industry_distribution"}))

    # ── extract（8 条；**字段集全新** —— 203 用过的 45 个 key 集一个都不用）
    A(dict(sid="sk_ex_vol", type="extract",
           tpl="抽取 代码、年化波动率。\n\"{code} 的年化波动率为 {p}%。\"",
           slots={"code": codes, "p": nums},
           crit=lambda s: {"fields": {"symbol": s["code"], "volatility_pct": s["p"]}}))
    A(dict(sid="sk_ex_beta", type="extract",
           tpl="抽取 代码、贝塔系数。\n\"{code} 相对沪深300 的贝塔为 {p}。\"",
           slots={"code": codes, "p": nums},
           crit=lambda s: {"fields": {"symbol": s["code"], "beta": s["p"]}}))
    A(dict(sid="sk_ex_holder", type="extract",
           tpl="抽取 代码、股东户数。\n\"截至最新一期，{code} 的股东户数为 {n} 户。\"",
           slots={"code": codes, "n": ints},
           crit=lambda s: {"fields": {"symbol": s["code"], "holder_count": s["n"]}}))
    A(dict(sid="sk_ex_roe", type="extract",
           tpl="抽取 代码、净资产收益率。\n\"{code} 最新一期 ROE 为 {p}%。\"",
           slots={"code": codes, "p": nums},
           crit=lambda s: {"fields": {"symbol": s["code"], "roe_pct": s["p"]}}))
    A(dict(sid="sk_ex_ps", type="extract",
           tpl="抽取 代码、市销率(TTM)。\n\"{code} 当前 PS-TTM 为 {p} 倍。\"",
           slots={"code": codes, "p": nums},
           crit=lambda s: {"fields": {"symbol": s["code"], "ps_ttm": s["p"]}}))
    A(dict(sid="sk_ex_rd", type="extract",
           tpl="抽取 代码、研发费用(亿元)。\n\"{code} 上年度研发费用为 {p} 亿元。\"",
           slots={"code": codes, "p": nums},
           crit=lambda s: {"fields": {"symbol": s["code"], "rd_expense_yi": s["p"]}}))
    A(dict(sid="sk_ex_limitdown", type="extract",
           tpl="抽取 板块、跌停家数。\n\"{ind}板块今日有 {n} 只个股跌停。\"",
           slots={"ind": inds, "n": ints},
           crit=lambda s: {"fields": {"sector": s["ind"], "limit_down_count": s["n"]}}))
    A(dict(sid="sk_ex_bps", type="extract",
           tpl="抽取 代码、每股净资产(元)。\n\"{code} 最新每股净资产为 {p} 元。\"",
           slots={"code": codes, "p": nums},
           crit=lambda s: {"fields": {"symbol": s["code"], "bps": s["p"]}}))

    # ── classify（4 条；**标签集全新** —— 203 的 8 个契约行一个都不用）
    A(dict(sid="sk_cl_hold", type="classify",
           tpl="把这笔持仓变动归类为「增持 / 减持 / 不变」之一：\n\"{txt}\"（{src}）",
           slots={"txt": [x[0] for x in hold_evs], "src": srcs},
           crit=lambda s: _lab(["增持", "减持", "不变"], dict(hold_evs)[s["txt"]])))
    A(dict(sid="sk_cl_scope", type="classify",
           tpl="把这条消息的影响范围归类为「个股 / 行业 / 大盘 / 跨市场」之一：\n\"{txt}\"（{src}）",
           slots={"txt": [x[0] for x in scope_evs], "src": srcs},
           crit=lambda s: _lab(["个股", "行业", "大盘", "跨市场"], dict(scope_evs)[s["txt"]])))
    A(dict(sid="sk_cl_stance", type="classify",
           tpl="按以下规则归类为「进攻 / 中性 / 防守」之一：\n"
               "规则：20 日均线在 60 日均线上方且两条均线斜率均 > 0 ⇒ 「进攻」；"
               "20 日均线在 60 日均线下方且两条均线斜率均 < 0 ⇒ 「防守」；其余 ⇒ 「中性」。\n"
               "实测：20 日均线在 60 日线{cs}（{src}）。",
           slots={"cs": [x[0] for x in stance_cases], "src": srcs},
           crit=lambda s: _lab(["进攻", "中性", "防守"], dict(stance_cases)[s["cs"]])))
    A(dict(sid="sk_cl_noise", type="classify",
           tpl="把这条研报信号归类为「重大 / 一般 / 噪声」之一：\n\"{txt}\"（{src}）",
           slots={"txt": [x[0] for x in noise_sigs], "src": srcs},
           crit=lambda s: _lab(["重大", "一般", "噪声"], dict(noise_sigs)[s["txt"]])))

    # ── format（5 条；**schema 全新** —— 203 的 50 个 key 集一个都不用）
    A(dict(sid="sk_fm_tradept", type="format",
           tpl="输出买卖点对象：symbol(字符串) entry(数字) stop(数字) take(数字)。\n"
               "symbol={code}, entry=12.4, stop=11.6, take=14.1。",
           slots={"code": codes},
           crit=lambda s: {"schema": {"symbol": "string", "entry": "number",
                                      "stop": "number", "take": "number"}},
           vals=lambda s: {"symbol": s["code"], "entry": 12.4, "stop": 11.6, "take": 14.1}))
    A(dict(sid="sk_fm_decay", type="format",
           tpl="输出因子衰减对象：factor(字符串) half_life_days(数字) decayed(布尔)。\n"
               "factor={f}, half_life_days=7, decayed=true。",
           slots={"f": fcts},
           crit=lambda s: {"schema": {"factor": "string", "half_life_days": "number",
                                      "decayed": "boolean"}},
           vals=lambda s: {"factor": s["f"], "half_life_days": 7, "decayed": True}))
    A(dict(sid="sk_fm_bar", type="format",
           tpl="输出分钟线摘要：symbol(字符串) bar_time(字符串) close(数字) volume(数字)。\n"
               "symbol={code}, bar_time=14:55, close=9.87, volume=1203400。",
           slots={"code": codes},
           crit=lambda s: {"schema": {"symbol": "string", "bar_time": "string",
                                      "close": "number", "volume": "number"}},
           vals=lambda s: {"symbol": s["code"], "bar_time": "14:55", "close": 9.87, "volume": 1203400}))
    A(dict(sid="sk_fm_tier", type="format",
           tpl="输出分级路由：tier(字符串) provider(字符串) max_tokens(数字)。\n"
               "tier={t}, provider=local, max_tokens=1536。",
           slots={"t": tiers},
           crit=lambda s: {"schema": {"tier": "string", "provider": "string", "max_tokens": "number"}},
           vals=lambda s: {"tier": s["t"], "provider": "local", "max_tokens": 1536}))
    A(dict(sid="sk_fm_expo", type="format",
           tpl="输出风险暴露：symbol(字符串) asset(字符串) benchmark(字符串) beta(数字)。\n"
               "symbol={code}, asset=stock, benchmark=000300, beta=1.12。",
           slots={"code": codes},
           crit=lambda s: {"schema": {"symbol": "string", "asset": "string",
                                      "benchmark": "string", "beta": "number"}},
           vals=lambda s: {"symbol": s["code"], "asset": "stock", "benchmark": "000300", "beta": 1.12}))
    return sk


def _lab(labels: list, expect: str) -> dict:
    return {"labels": labels, "expect": expect}


# ══════════════════════════════════════════════════════════════ 造实例
def _combos(sk: dict, limit: int) -> list[dict]:
    """骨架的槽位笛卡尔积（截断到 limit 条，⛔ 确定性顺序）。"""
    import itertools
    names = list(sk["slots"])
    grids = [sk["slots"][n] for n in names]
    out = []
    for combo in itertools.product(*grids):
        out.append(dict(zip(names, combo)))
        if len(out) >= limit:
            break
    return out


def _sample(combos: list[dict], n: int) -> list[dict]:
    """从笛卡尔积里**等距**抽 n 条。

    ⚠ ⛔ 不能取前 n 条 —— 笛卡尔积是**第一个键主序**的，前 n 条会全落在同一个 code 上
      （只变第二个键）⇒ 覆盖面**看起来宽、实际窄**。
    """
    if n <= 0:
        return []
    if n >= len(combos):
        return combos[:n]
    step = len(combos) / n
    return [combos[int(i * step)] for i in range(n)]


def _allocate(caps: dict[str, int], want: int) -> dict[str, int]:
    """**注水式**均分（每骨架尽量均分，容量小的封顶，余量让给其它）—— ⛔ 不是按容量比例。

    ⚠ 为什么⛔ 不按容量比例：那会把 `want` 几乎全倒进容量最大的那条骨架
      （实测 `sk_tc_mkt` 容量 400/610 ⇒ 208 条里 136 条都来自它）⇒ 语料只剩一个模板。
    ⚠ 为什么⛔ 不用「轮转」：无参工具（`get_industry_distribution`）只有 1 条容量
      ⇒ 轮转必然把它逼到「槽位用尽」而抛**假警报**。注水式天然满足 `alloc[k] ≤ caps[k]`。
    """
    total = sum(caps.values())
    if total < want:
        raise SystemExit(f"⛔ 槽位总容量 {total} < 需要 {want} ⇒ 扩池"
                         f"（⚠ 现在扩，⛔ 不要等到训练时才红）")
    alloc = {k: 0 for k in caps}
    remaining = want
    order = sorted(caps, key=lambda k: caps[k])          # ⚠ 升序：小容量先定，余量留给大容量
    for i, k in enumerate(order):
        share = -(-remaining // (len(order) - i))        # ceil(remaining / 剩余骨架数)
        give = min(caps[k], share)
        alloc[k] = give
        remaining -= give
    if remaining != 0:
        raise SystemExit(f"⛔ 注水分配后仍剩 {remaining} 条未分（容量或算法有误）")
    return alloc


def build(per_type: dict[str, int]) -> list[dict]:
    """按类型造实例：先按**容量比例**分配，再在每条骨架的笛卡尔积上**等距抽样**。"""
    sk_all = _skeletons()
    # ⚠ 凡**声明了键**的骨架，每个键的池都必须非空 —— 空池 = 我给的候选值全撞了 203（准则 13）。
    #   ⚠ `slots={}`（无参工具，如 `get_industry_distribution`）**是合法的**，⛔ 不是空池：
    #   它恰好产出 1 条实例，⛔ 不会静默跳过（`_allocate` 会把它算进容量里）。
    for s in sk_all:
        empty = [k for k, v in s["slots"].items() if not v]
        if empty:
            raise SystemExit(f"⛔ 骨架 {s['sid']} 有空槽位池 {empty} ⇒ 扩池，⛔ 不许被静默跳过")
    out: list[dict] = []
    for typ, want in per_type.items():
        sks = [s for s in sk_all if s["type"] == typ]
        cand = {s["sid"]: _combos(s, 4096) for s in sks}
        caps = {sid: len(v) for sid, v in cand.items()}
        zero = [sid for sid, c in caps.items() if c == 0]
        if zero:
            raise SystemExit(f"⛔ {typ} 这些骨架一个实例都造不出：{zero}")
        alloc = _allocate(caps, want)
        got = 0
        for s in sks:
            for sv in _sample(cand[s["sid"]], alloc[s["sid"]]):
                inp = s["tpl"].format(**sv)
                rec = {"id": f"tr_{typ[:2]}_{got + 1:04d}", "type": typ,
                       "input": inp, "criteria": s["crit"](sv),
                       "skeleton_id": s["sid"], "slots": sv}
                if typ == "format":
                    rec["expect_values"] = s["vals"](sv)
                out.append(rec)
                got += 1
        if got != want:                       # ⚠ 双向夹逼：⛔ 不是只看「有没有造出东西」
            raise SystemExit(f"⛔ {typ} 只造出 {got} 条，需要 {want} 条")
    return out


def good_of(t: dict) -> dict:
    """复用 203 生成器的那一份（⛔ 不写第二份口径）。"""
    return _good_of_203(t)


# ══════════════════════════════════════════════════════════════ 判据
def verify_scorers(corpus: list[dict]) -> None:
    """已知好答案必绿（准则 10 的**绿半边**）。"""
    for t in corpus:
        ok, why = SCORERS[t["type"]](good_of(t), t["criteria"])
        if not ok:
            raise SystemExit(f"⛔ {t['id']} 的 y_hard 竟被判红：{why}")


def verify_quota(corpus: list[dict], quota: dict[str, int], ratio: bool) -> None:
    """配额**逐字相等**（两种模式都查）。

    ⚠ `ratio=True` 才查 H3 的反自然比例 —— ⛔ **只因它是为 N=512 那组配额定的**；
      把它套到 32 条探针上是**类别错误**（⚠ 我第一版就这么错了：探针 8/8/8/8 必然红）。
    """
    n = len(corpus)
    got = {k: sum(1 for t in corpus if t["type"] == k) for k in quota}
    if got != quota:
        raise SystemExit(f"⛔ 配额不符：实得 {got}，期望 {quota}")
    if n != sum(quota.values()):
        raise SystemExit(f"⛔ 总数 {n} != {sum(quota.values())}")
    if not ratio:
        return
    p = {k: v / n for k, v in got.items()}
    nat = {"tool_call": 53, "extract": 50, "classify": 50, "format": 50}
    np_ = {k: v / 203 for k, v in nat.items()}
    checks = [
        (p["tool_call"] >= 0.375, "tool_call 占比 < 0.375"),
        (p["classify"] >= 0.25, "classify 占比 < 0.25"),
        (p["tool_call"] + p["classify"] >= 0.70, "tool_call+classify < 0.70"),
        (p["format"] <= 0.12, "format 占比 > 0.12"),
        (p["extract"] <= 0.20, "extract 占比 > 0.20"),
        (max(abs(p[k] - np_[k]) for k in p) >= 0.14, "与 203 自然比例的最大偏离 < 0.14"),
    ]
    fails = [msg for ok, msg in checks if not ok]
    if fails:
        raise SystemExit(f"⛔ 配额反自然比例检查红：{fails}")


def verify_no_leak(corpus: list[dict]) -> dict:
    """H2：`I_train ∩ I_eval = ∅` **且** `F_train ∩ F_eval = ∅`。评测面 = 203 ∪ P3 ∪ shot bank。"""
    ev = load_tasks(TC203)
    if P3_TASKS.exists():
        ev = ev + load_tasks(P3_TASKS)
    ev_I = {input_fp(t) for t in ev}
    ev_F = {full_fp(t) for t in ev}
    shot_ids: set[str] = set()
    if SHOT_BANK.exists():
        shot_ids = {s["id"] for s in json.loads(SHOT_BANK.read_text(encoding="utf-8"))["shots"]}
    hitI = [t["id"] for t in corpus if input_fp(t) in ev_I]
    hitF = [t["id"] for t in corpus if full_fp(t) in ev_F]
    hitS = [t["id"] for t in corpus if t["id"] in shot_ids]
    if hitI:
        raise SystemExit(f"⛔ 同题面泄漏（input_fp 落进评测面）：{hitI[:5]}")
    if hitF:
        raise SystemExit(f"⛔ 全文泄漏（full_fp 落进评测面）：{hitF[:5]}")
    if hitS:
        raise SystemExit(f"⛔ 训练 id 撞 shot bank：{hitS[:5]}")
    seen: dict[str, str] = {}
    for t in corpus:
        k = input_fp(t)
        if k in seen:
            raise SystemExit(f"⛔ 语料内部同题面：{seen[k]} 与 {t['id']}")
        seen[k] = t["id"]
    return {"eval_tasks": len(ev), "shot_ids": len(shot_ids),
            "I_disjoint": True, "F_disjoint": True, "internal_unique": True}


def _enum_excluded_keys() -> tuple[list[dict], str]:
    """J2 的**机械**判据：只排除 registry schema 里带**显式 `enum`/`const`** 的 key。

    ⚠ 实测：本仓 13 个工具的 `schemas()` 里**没有任何 key 带 `enum`/`const`**
      ⇒ 排除表**为空** ⇒ `slot_value_disjoint` 的域 = **全部声明槽位**（⚠ 更严，不是更松）。
      ⛔ 我**不**用「凭感觉算不算枚举」—— 那就是定义性恒真的假判据（顾问 J2 点名）。
    """
    from src.agent.tools.registry import get_tool_registry
    arr = get_tool_registry().schemas()
    ex = []
    for s in arr:
        fn = (s or {}).get("function") or {}
        props = ((fn.get("parameters") or {}).get("properties") or {})
        for k, v in props.items():
            if isinstance(v, dict) and ("enum" in v or "const" in v):
                ex.append({"tool": fn.get("name"), "arg": k,
                           "values": v.get("enum") or [v.get("const")]})
    return ex, f"registry 共 {len(arr)} 个工具，带显式 enum/const 的 key = {len(ex)} 个 ⇒ 域 = 全部声明槽位"


def _enum_arg_reuse(corpus: list[dict]) -> dict:
    """J2 附加记录：新实例的**答案值**是否与 203 同工具同 arg 撞值（= 枚举值复用）。"""
    from collections import defaultdict
    used = defaultdict(set)
    for t in load_tasks(TC203):
        c = t.get("criteria") or {}
        if t["type"] == "tool_call" and c.get("tool"):
            for k, v in (c.get("args") or {}).items():
                if isinstance(v, str):
                    used[(c["tool"], k)].add(_cstr(v))
    hits = []
    for t in corpus:
        c = t["criteria"]
        if t["type"] != "tool_call":
            continue
        for k, v in (c.get("args") or {}).items():
            if isinstance(v, str) and _cstr(v) in used[(c["tool"], k)]:
                hits.append({"id": t["id"], "tool": c["tool"], "arg": k, "value": v})
    return {"any": bool(hits), "hits": hits}


def _all_skeleton_contracts() -> dict[str, str]:
    """**全部**骨架（⛔ 不是只被本轮取到的那些）各自的契约行。

    ⚠ 为什么必须全扫（准则 23：「判据要用在它该用的每一处」）：探针只造 8 条/类，
      而 tool_call 有 10 条骨架 ⇒ 轮转 `sks[got % len(sks)]` **取不到**最后两条
      ⇒ 只扫 corpus 会**漏检**那两条的碰撞 —— 而它们在 N=512 那批里会被大量用到。
    """
    out: dict[str, str] = {}
    for s in _skeletons():
        combos = _combos(s, 1)
        if not combos:
            raise SystemExit(f"⛔ 骨架 {s['sid']} 连 1 条实例都造不出")
        out[s["sid"]] = contract_of(s["tpl"].format(**combos[0]), s["type"])
    return out


def verify_skeleton_disclosure(corpus: list[dict]) -> dict:
    """J1：`S_train ∩ S_203 = ∅` **且** `S_train ∩ S_P3 = ∅` ⇒ C0/P3 才仍是能力门。"""
    # ⚠ 漂移检查**只对非 tool_call**：顾问 J1 定义 `tool_call` 的 `S(x)` = **整行题面**，
    #   而题面里含槽位值 ⇒ 同一骨架的不同实例 `S` **本来就不同**（⛔ 不是 bug，是定义使然）。
    #   对 extract/classify/format，`S` = 除末行（载荷）外的全部 ⇒ 必须**逐实例相同**
    #   （⚠ 占位符一旦漏进契约行，这里就会红 —— 那才是本检查要抓的东西）。
    per_sid: dict[str, set[str]] = {}
    for t in corpus:
        if t["type"] == "tool_call":
            continue
        per_sid.setdefault(t["skeleton_id"], set()).add(contract_of(t["input"], t["type"]))
    drifted = {k: v for k, v in per_sid.items() if len(v) != 1}
    if drifted:
        raise SystemExit(f"⛔ 这些骨架的契约行在实例间漂了（占位符漏进契约行？）：{list(drifted)}")
    # ⚠ S_train 取自**全部骨架**（⛔ 不是 corpus 里出现过的那些）—— 见 `_all_skeleton_contracts`。
    all_sk = _all_skeleton_contracts()
    for t in corpus:                      # 非 tool_call：实例契约行必须 **逐字等于**其骨架声明的
        if t["type"] == "tool_call":
            continue
        if contract_of(t["input"], t["type"]) != all_sk[t["skeleton_id"]]:
            raise SystemExit(f"⛔ {t['id']} 的契约行与其骨架 {t['skeleton_id']} 声明的不一致")
    # ⚠ tool_call 的 S 是**每实例一行** ⇒ S_train 必须把语料里每一条都并进来
    #   （⛔ 只取骨架代表行会漏掉 200 多条 tool_call 题面里可能存在的逐字碰撞）。
    S_train = set(all_sk.values()) | {contract_of(t["input"], t["type"]) for t in corpus}
    S_203 = {contract_of(t["input"], t["type"]) for t in load_tasks(TC203)}
    S_p3 = set()
    if P3_TASKS.exists():
        S_p3 = {contract_of(t["input"], t["type"]) for t in load_tasks(P3_TASKS)}
    hit203 = sorted(S_train & S_203)
    hitp3 = sorted(S_train & S_p3)
    if hit203:
        raise SystemExit(f"⛔ 骨架契约行与 203 逐字碰撞 {len(hit203)} 条 ⇒ "
                         f"这些模板的实例**不是 held-out**，会弄脏 C0：{hit203[:3]}")
    if hitp3:
        raise SystemExit(f"⛔ 骨架契约行与 P3 逐字碰撞：{hitp3[:3]}")
    bad = [t["id"] for t in corpus if any(_cstr(v) in _USED_203 for v in t["slots"].values())]
    if bad:
        raise SystemExit(f"⛔ 槽位值落进 203 实取值集：{bad[:5]}")
    excluded, reason = _enum_excluded_keys()
    return {"heldout_instance": True, "heldout_template": "unverified",
            "heldout_skeleton": "unverified",
            "exact_collision_203": len(hit203), "exact_collision_p3": len(hitp3),
            "skeleton_keys_train": len(S_train), "skeleton_keys_203": len(S_203),
            "skeleton_key_definition": "S(t)=归一化契约行（tool_call=整行题面 ⇒ **每实例一行**；"
                                       "其余=除末行外全部，⚠ classify 三行题含「规则：」行）",
            "S_train_intersect_S_203": "empty", "S_train_intersect_S_P3": "empty",
            "slot_value_disjoint_domain": "payload slots only; excludes schema enum/const",
            "slot_value_excluded_keys": excluded,
            "slot_value_excluded_reason": reason,
            "slot_value_disjoint": True,
            "shadow_kind": "派生代理（由 203 criteria/expect_values 的实取值集合构成，⛔ 非人工标注 slots）"}


# ══════════════════════════════════════════════════════════════ 落盘
def _write_jsonl(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def emit(corpus: list[dict], leak: dict, disc: dict, reuse: dict, quota: dict) -> Path:
    name = "mc4_corpus_v1" if len(corpus) > 64 else "mc4_probe_v1"
    out = FROZEN / name
    tp = out / "tasks.jsonl"
    _write_jsonl(tp, corpus)
    cp = out / "train_prompts.jsonl"
    # ⭐ 训练题面 = `build_prompt` **原样**（⛔ 不是 clean_prompt）。
    #   依据：顾问第二十三轮 G2（逐字「训练就用 build_prompt 原样」），
    #   理由 = 训练题面必须与**评测题面同分布**，否则涨分无法归因。
    #   ⚠ 这里**直接调评测面那个函数**（准则 32：量到的那一份 == 写下的那一份），
    #     ⛔ 不手抄一份「看起来一样」的渲染。
    _write_jsonl(cp, [{"id": t["id"], "prompt": build_prompt(t)} for t in corpus])
    (out / "skeleton_registry.json").write_text(json.dumps(
        {"note": "手写骨架登记簿（J1(a)：契约行与 203/P3 逐字碰撞 = 0）；"
                 "⚠ H1/J1：骨架级**语义**不相交**不可证**，仅登记不改判。",
         "skeletons": sorted({t["skeleton_id"] for t in corpus}),
         # ⚠ 存**模板**（⛔ 不是渲染后的某一条）—— tool_call 的 S 是每实例一行，取任一条会误导。
         "templates": {s["sid"]: s["tpl"] for s in _skeletons()
                       if s["sid"] in {t["skeleton_id"] for t in corpus}}},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "slot_pool_v1.json").write_text(json.dumps(
        {"note": "本批实际用到的槽位值（⛔ 非全集，仅本批）",
         "values": sorted({_cstr(v) for t in corpus for v in t["slots"].values()})},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _write_jsonl(out / "203_slots_shadow.jsonl",
                 [{"id": t["id"], "values": sorted({_cstr(v) for v in _walk(t["criteria"])})}
                  for t in load_tasks(TC203)])
    _write_jsonl(out / "y_hard.jsonl", [{"id": t["id"], "y_hard": good_of(t)} for t in corpus])
    man = {
        "name": name, "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "generator": "_gen_mc4_corpus_v1.py",
        "generator_sha256": _sha((HERE / "_gen_mc4_corpus_v1.py").read_text(encoding="utf-8")),
        "harness": "evals/run.py", "harness_sha256": _sha((HERE / "run.py").read_text(encoding="utf-8")),
        "counts": {"total": len(corpus), **{k: sum(1 for t in corpus if t["type"] == k) for k in quota}},
        "quota": quota, "leak": leak, "disclosure": disc,
        "enum_arg_reuse": reuse,
        "reused_known_instances": 0,
        "prompt_source": ("evals/run.py:build_prompt(task) 原样（含 `*` 图例与出口从句）"
                          " —— ⭐ 顾问第 23 轮 G2 裁决：训练题面必须与评测题面同分布；"
                          "⛔ `clean_prompt` 已作废"),
        "teacher_answer_source": "absent",
        "degradations": ["teacher_final_answer_not_available_for_new_instances",
                         "corpus_is_single_source_good_of_only"],
        "files": {p.name: _sha(p.read_text(encoding="utf-8"))
                  for p in (tp, cp, out / "y_hard.jsonl")},
        "judged_by": "全部照抄 evals/run.py 的 _score_*（⛔ 本集不另立判据）",
    }
    (out / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true", help="造 32 条探针（8/类），⛔ 不造 512")
    a = ap.parse_args()
    per = dict(QUOTA_512)
    quota = dict(QUOTA_512)
    if a.probe:
        per = {k: PROBE_PER_TYPE for k in QUOTA_512}
        quota = per
    print("=== 1/4 造实例 ===")
    corpus = build(per)
    print(f"  {len(corpus)} 条：", {k: sum(1 for t in corpus if t['type'] == k) for k in quota})
    print("=== 2/4 自证（y_hard 必绿）===")
    verify_scorers(corpus)
    print(f"  好答案 {len(corpus)} 条全绿 ✓")
    print("=== 3/4 判据（配额 / 泄漏 / 骨架 / 枚举）===")
    verify_quota(corpus, quota, ratio=not a.probe)
    print("  配额逐字相等 ✓" + ("" if a.probe else " + 反自然比例检查通过 ✓")
          + ("（⚠ 探针模式：反自然比例检查**不适用**，它是为 N=512 那组定的一条判据）" if a.probe else ""))
    leak = verify_no_leak(corpus)
    print(f"  input_fp/full_fp 与评测面不相交 ✓（评测面 {leak['eval_tasks']} 题 / shots {leak['shot_ids']}）")
    disc = verify_skeleton_disclosure(corpus)
    print(f"  骨架契约行碰撞：203 = {disc['exact_collision_203']} / P3 = {disc['exact_collision_p3']} "
          f"（S_train {disc['skeleton_keys_train']} 条 vs S_203 {disc['skeleton_keys_203']} 条）✓")
    print(f"  披露：heldout_instance=True · template/skeleton=unverified · slot_value_disjoint=True"
          f"（排除表 {len(disc['slot_value_excluded_keys'])} 键：{disc['slot_value_excluded_reason']}）")
    reuse = _enum_arg_reuse(corpus)
    print(f"  enum_arg_reuse = {reuse['any']}（{len(reuse['hits'])} 处）")
    print("=== 4/4 落盘 ===")
    out = emit(corpus, leak, disc, reuse, quota)
    print(f"  {out.relative_to(ROOT)}  （⚠ 未冻结：is_frozen 由人裁）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
