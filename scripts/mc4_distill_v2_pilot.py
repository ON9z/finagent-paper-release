# -*- coding: utf-8 -*-
"""MC-4 蒸馏 v2 —— **30 条 pilot 生成器 + 硬门 G1–G5**（2026-10-12 建）。

⭐ 形状**不是我拍的** —— 逐字取自冻结件 + 顾问第 32 轮：
    · 冻结件 `docs/mc4-distill-v2-frozen-20261010.md`（旁挂 `.sha256`；入口
      `scripts/mc4_distill_v2_precheck.py` 必须先 rc=0 —— 本脚本开跑前**调它**）。
    · 第 32 轮 `docs/audit-20261010/deepseek-mc4-round32-distill-v2-gen-20261010.md`：
      ⭐ `--scale-to N`（Q4 放大臂）= 保留已过门的 pilot 生成件、**只生成增量** `alloc(N)-alloc(30)`；
         `alloc` 由 Q3 的 `largest_remainder(N, w)` 算（⚠ 同一函数在 N=30 上必须逐字复现冻结点才许用）。
      Q1 老师只产**自然语言表层 + slots**，`canonical` 必须由确定性执行器 `E(rule_id, slots)` **重算**；
        老师自报的 canonical 只作**待核输入**，≠ E 即丢。
      Q2 硬门的牙齿 = `teacher_canonical == E(prompt)`（第一行才是牙齿）；
        负例必须 **schema 合法但语义错**，且仍被判 0；`format` 必须**另加值谓词**（因 `_score_format` 不校值）；
        `recomputable` 占比 = 100%；纯算术 rule_id ≤ 25%（≤7/30）；distinct rule_id ≥ 4。
      Q3 30 条分配 = {tool_call:7, classify:10, extract:7, format:6}（错误数 × 逆覆盖）。
      Q4 放大规则 `N_total = ceil(45/Delta_p_pp)`；`Delta_p_pp<=0` 或 `>300` ⇒ 停。

⛔ 纪律：不写生产库 · 不联网除 API · 只打 key 长度、⛔ 永不打印值 · 只写 logs/tmp/** 与
   `evals/frozen/mc4_distill_v2_pilot/`（**只产 train_fit**，⛔ 绝不碰 mine/local_test/尺子）。
   ⛔ 不改 `evals/run.py`（字节冻结）· 不改 registry · 不改任何 frozen 尺子。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "evals"))
sys.path.insert(0, str(ROOT / "scripts"))

from run import SYSTEM, build_prompt, SCORERS                        # noqa: E402
from _gen_mc4_corpus_v1 import canonical                             # noqa: E402

PRECHECK = ROOT / "scripts" / "mc4_distill_v2_precheck.py"
FROZEN_SIDECAR = ROOT / "docs" / "mc4-distill-v2-frozen-20261010.sha256"
# 放大臂的**预注册冻结件**（round-54 Q4「开跑前冻结 stop_when」）—— 同一官方入口读它的旁挂哈希
PREREG_SCALE = ROOT / "docs" / "mc4-distill-v2-scale71-prereg-20261012.md"
PREREG_SCALE_SIDECAR = ROOT / "docs" / "mc4-distill-v2-scale71-prereg-20261012.sha256"
SPLIT_DIR = ROOT / "logs" / "tmp" / "_mc4" / "split"
OUT_DIR = ROOT / "logs" / "tmp" / "_mc4" / "distill_v2_pilot"
ALLOC = {"tool_call": 7, "classify": 10, "extract": 7, "format": 6}   # 第 32 轮 Q3 冻结
PILOT_N = 30                                                           # 第 32 轮 Q3 的 pilot 规模
ARITH_RULE_CAP = 7                                                     # = arith_cap_for(30)
# ── 第 32 轮 Q3 的**分配权重**（E = 错误数 · R = 覆盖倍数 · w = E/R）—— 逐字取自该件 §Q3 公式块 ──
_ERR = {"tool_call": 10.8, "classify": 11.2, "extract": 4.6, "format": 2.0}
_COV = {"tool_call": 1.56, "classify": 1.27, "extract": 0.76, "format": 0.38}
_W = {k: _ERR[k] / _COV[k] for k in _ERR}


def alloc_for(n: int) -> dict:
    """第 32 轮 Q3 的 `largest_remainder(N, w)`（⛔ 不是我拍的）。
    ⚠ 判据（准则 02：转述必复算）：同一函数在 N=30 上必须**逐字**复现冻结点 {7,10,7,6}；
    复现不了 ⇒ 本函数作废，⛔ 不许拿它推任何别的 N。"""
    S = sum(_W.values())
    q = {k: n * v / S for k, v in _W.items()}
    fl = {k: int(q[k]) for k in q}
    for k in sorted(q, key=lambda k: (-(q[k] - fl[k]), k))[: n - sum(fl.values())]:
        fl[k] += 1
    assert sum(fl.values()) == n, (fl, n)
    if n == PILOT_N:
        assert fl == ALLOC, f"复算 {fl} ≠ 冻结点 {ALLOC} ⇒ ⛔ 禁用同一函数推其它 N"
    return fl


def arith_cap_for(n: int) -> int:
    """纯算术 rule_id 上限 = floor(N*0.25)（第 32 轮 Q2；N=30 ⇒ 7，与冻结值自洽）。"""
    return int(n * 0.25)


assert arith_cap_for(PILOT_N) == ARITH_RULE_CAP

# ══════════════════════════════════════════════════════════════════════════
# R = 冻结规则集。每条：type · slots 说明（给老师）· E(slots)→canonical · 负例生成
# ══════════════════════════════════════════════════════════════════════════
# slots 的**域**（任一取值 E 都有定义 ⇒ recomputable=True）


def _val(v, s):
    """槽位引用 "@k" ⇒ slots["k"]；否则字面量。"""
    return s[v[1:]] if isinstance(v, str) and v.startswith("@") else v


def _tc(tool, args, forbid=()):
    def E(s):
        return {"tool": tool, "args": {k: _val(v, s) for k, v in args.items()}}
    def neg(s):
        # 负例：同工具、某个 arg 值错（⛔ schema 仍合法）；无参工具 ⇒ 换成另一个工具
        a = {k: _val(v, s) for k, v in args.items()}
        if a:
            k0 = next(iter(a))
            a[k0] = "__WRONG__"
            return {"tool": tool, "args": a}
        return {"tool": "query_market_data", "args": {"symbol": "000001"}}
    return E, neg, {"tool": tool, "forbid_args": list(forbid)}


RULES: dict[str, dict] = {}


def _add(rid, typ, slot_hint, E, neg, extra_crit=None, arith=False):
    RULES[rid] = {"type": typ, "slot_hint": slot_hint, "E": E, "neg": neg,
                  "extra_crit": extra_crit or {}, "arith": arith}


# ── tool_call（E 直接给 criteria；slots 引用形如 "@q" 表示"取自 slots['q']"）──────
_add("v2_tc_iwencai_news", "tool_call", "q=一个问财检索短语（如 '高股息 破净 央企'）",
     *_tc("search_iwencai", {"query": "@q", "channel": "news"}, forbid=["size"]))
_add("v2_tc_iwencai_report", "tool_call", "q=一个问财检索短语",
     *_tc("search_iwencai", {"query": "@q", "channel": "report"}, forbid=["size"]))
_add("v2_tc_iwencai_announcement", "tool_call", "q=一个问财检索短语",
     *_tc("search_iwencai", {"query": "@q", "channel": "announcement"}, forbid=["size"]))
_add("v2_tc_iwencai_investor", "tool_call", "q=一个问财检索短语",
     *_tc("search_iwencai", {"query": "@q", "channel": "investor"}, forbid=["size"]))
_add("v2_tc_news_days", "tool_call", "kw=关键词短语, d=整数(2..120)",
     *_tc("search_news", {"keyword": "@kw", "days": "@d"}, forbid=["limit"]))
_add("v2_tc_news_cat", "tool_call", "cat=类别∈{market,policy,company,industry,macro}, n=整数条数",
     *_tc("get_recent_news", {"category": "@cat", "limit": "@n"}))
_add("v2_tc_policies", "tool_call", "d=整数(1..60)",
     *_tc("get_latest_policies", {"days": "@d"}, forbid=["limit"]))
_add("v2_tc_index", "tool_call", "ic=指数代码(6位), d=整数(1..250)",
     *_tc("query_index_data", {"index_code": "@ic", "days": "@d"}))
_add("v2_tc_mkt", "tool_call", "code=6位股票代码, d=整数(1..250)",
     *_tc("query_market_data", {"symbol": "@code", "days": "@d"}))
_add("v2_tc_pf_status", "tool_call", "无槽位（直接问持仓状态）",
     *_tc("get_portfolio_status", {}))
_add("v2_tc_pf_hist", "tool_call", "d=整数(1..120)",
     *_tc("get_portfolio_history", {"days": "@d"}))


def _no_tool_E(s):
    return {"tool": None}


def _no_tool_neg(s):
    return {"tool": "search_news", "args": {"keyword": "x"}}


_add("v2_tc_no_tool", "tool_call", "x=任意闲聊短语（不需要调用工具）",
     _no_tool_E, _no_tool_neg, {"no_tool": True})


# ── classify（E 给 criteria；canonical = {"label": expect}）───────────────────
def _clf(labels, expect_key):
    def E(s):
        return {"labels": list(labels), "expect": s[expect_key]}
    def neg(s):
        other = next(x for x in labels if x != s[expect_key])
        return {"label": other}
    return E, neg


def _clf_add(rid, labels, hint, arith=False):
    _add(rid, "classify", hint, *_clf(labels, "lab"), arith=arith)
    RULES[rid]["_labels"] = list(labels)

_clf_add("v2_cl_hold", ["增持", "减持", "不变"], "lab=该持仓变动的标签")
_clf_add("v2_cl_dir", ["看多", "看空", "中性"], "lab=该信号的方向标签")
_clf_add("v2_cl_factor", ["价量", "基本面", "资金面", "事件面"], "lab=该条信息的因子面")
_clf_add("v2_cl_gate", ["通过", "拒绝"], "lab=该风控检查的结论")
_clf_add("v2_cl_trend", ["上升", "下降", "震荡"], "lab=该均线形态")
_clf_add("v2_cl_stance", ["进攻", "防守", "中性"], "lab=该仓位立场")
_clf_add("v2_cl_scope", ["个股", "行业", "大盘", "跨市场"], "lab=该事件的影响范围")
_clf_add("v2_cl_noise", ["重大", "一般", "噪声"], "lab=该信号的可信级别")
# 纯算术规则（= 规则题面完整给出）—— 只允许 ≤7 条
_clf_add("v2_cl_tsign", ["看多", "看空", "中性"],
         "t=数字（t 统计量）· te=数字（超额收益）。规则：|t| < 1 ⇒ 中性；否则 te>0 ⇒ 看多，te<=0 ⇒ 看空",
         arith=True)


def _tsign_E(s):
    t, te = float(s["t"]), float(s["te"])
    lab = "中性" if abs(t) < 1 else ("看多" if te > 0 else "看空")
    return {"labels": ["看多", "看空", "中性"], "expect": lab}


def _tsign_neg(s):
    cur = _tsign_E(s)["expect"]
    return {"label": next(x for x in ["看多", "看空", "中性"] if x != cur)}


RULES["v2_cl_tsign"]["E"], RULES["v2_cl_tsign"]["neg"] = _tsign_E, _tsign_neg
# 它的 E 含数值运算 ⇒ 符号槽位上求值会抛（float('<t>')）⇒ 答案形状**显式声明**
RULES["v2_cl_tsign"]["shape"] = {"label": "<按槽位说明的规则算出的标签>"}


# ── extract（criteria={"fields":{...}}；canonical={"fields":{...}}）───────────
def _ex(fields_from_slots, hint, allow_extra=False):
    def E(s):
        return {"fields": {k: s[v] for k, v in fields_from_slots.items()}}
    def neg(s):
        f = {k: s[v] for k, v in fields_from_slots.items()}
        k0 = next(iter(f))
        f[k0] = "__WRONG__"
        return {"fields": f}
    return E, neg, {"allow_extra": allow_extra}


_add("v2_ex_vol", "extract", "code=6位代码, p=年化波动率(数字串)", *_ex({"symbol": "code", "volatility_pct": "p"}, ""))
_add("v2_ex_evt", "extract", "code=6位代码, ev=事件类型词", *_ex({"event_type": "ev", "symbol": "code"}, ""))
_add("v2_ex_dir", "extract", "code=6位代码, dir∈{涨,跌}", *_ex({"symbol": "code", "direction": "dir"}, ""))
_add("v2_ex_px", "extract", "code=6位代码, px=收盘价(数字串)", *_ex({"symbol": "code", "close": "px"}, ""))
_add("v2_ex_turn", "extract", "code=6位代码, tv=换手率(数字串,不带符号)", *_ex({"symbol": "code", "turnover_pct": "tv"}, ""))
_add("v2_ex_np", "extract", "code=6位代码, g=净利同比(数字串,带符号)", *_ex({"symbol": "code", "net_profit_yoy": "g"}, ""))
_add("v2_ex_ai", "extract", "code=6位代码, ind=申万一级行业名", *_ex({"symbol": "code", "industry": "ind"}, ""))
_add("v2_ex_amt", "extract", "code=6位代码, amt=成交额(数字串)", *_ex({"symbol": "code", "amount": "amt"}, ""))


# ── format（criteria={"schema":{k:type}}；canonical={k:value}；G5 另加值谓词）──
def _fm(schema_keys, hint, values_from_slots):
    def E(s):
        return {k: s[values_from_slots[k]] for k in schema_keys}
    def neg(s):
        d = {k: s[values_from_slots[k]] for k in schema_keys}
        k0 = schema_keys[0]
        d[k0] = ("__WRONG__" if isinstance(d[k0], str) else -999999)
        return d
    # ⚠ schema **不在这里手写**（⛔ 手写类型表会与 canonical 的值类型错位 —— 已实测）：
    #   由 criteria_of 从 canonical 的**实际值类型**派生。
    return E, neg, {}


_add("v2_fm_tradept", "format", "code=6位代码, en/st/tk=三个价位(数字,stop<entry<take)",
     *_fm(["symbol", "entry", "stop", "take"], "", {"symbol": "code", "entry": "en", "stop": "st", "take": "tk"}))
_add("v2_fm_order", "format", "code=6位代码, side∈{buy,sell}, sh=股数(整数), px=价格(数字)",
     *_fm(["symbol", "side", "shares", "price"], "", {"symbol": "code", "side": "side", "shares": "sh", "price": "px"}))
_add("v2_fm_riskpt", "format", "code=6位代码, lv∈{low,mid,high}, pct=仓位百分比(数字)",
     *_fm(["symbol", "level", "pct"], "", {"symbol": "code", "level": "lv", "pct": "pct"}))
_add("v2_fm_alert", "format", "code=6位代码, typ=提醒类型词, msg=一句话",
     *_fm(["symbol", "alert_type", "message"], "", {"symbol": "code", "alert_type": "typ", "message": "msg"}))
_add("v2_fm_factor", "format", "name=因子名, w=权重(数字), dir∈{long,short}",
     *_fm(["factor", "weight", "direction"], "", {"factor": "name", "weight": "w", "direction": "dir"}))
_add("v2_fm_route", "format", "dest=目标模块名, pri=优先级(整数), why=一句话",
     *_fm(["destination", "priority", "reason"], "", {"destination": "dest", "priority": "pri", "reason": "why"}))


# ══════════════════════════════════════════════════════════════════════════
# E 的解析：slots 里 "@k" 表示取自 slots["k"]；字面量原样
# ══════════════════════════════════════════════════════════════════════════
def resolve_slots(obj, s):
    if isinstance(obj, dict):
        return {k: resolve_slots(v, s) for k, v in obj.items()}
    if isinstance(obj, str) and obj.startswith("@"):
        return s[obj[1:]]
    return obj


def E(rid, slots):
    r = RULES[rid]
    return r["E"](slots)


def criteria_of(rid, slots):
    """从 canonical 编译 criteria（确定性）。== E(rid,slots) 的结构化封装。"""
    typ = RULES[rid]["type"]
    canon = E(rid, slots)
    if typ == "tool_call":
        c = {"tool": canon["tool"]} if canon.get("tool") is not None else {"no_tool": True}
        if canon.get("args"):
            c["args"] = canon["args"]
        c.update(RULES[rid]["extra_crit"])
        return c
    if typ == "classify":
        return canon                                   # {"labels":..,"expect":..}
    if typ == "extract":
        c = {"fields": canon["fields"]}
        if RULES[rid]["extra_crit"].get("allow_extra"):
            c["allow_extra"] = True
        return c
    # format：schema 由 canonical 的**实际值类型**派生（⛔ 不手写类型表）+ 值谓词（G5 用）
    def _t(v):
        if isinstance(v, bool):
            return "boolean"
        if isinstance(v, (int, float)):
            return "number"
        if isinstance(v, str):
            return "string"
        if isinstance(v, list):
            return "array"
        if isinstance(v, dict):
            return "object"
        return "string"
    return {"schema": {k: _t(v) for k, v in canon.items()}, "expect_values": canon}


def canonical_answer(rid, slots):
    typ = RULES[rid]["type"]
    c = E(rid, slots)
    if typ == "classify":
        return {"label": c["expect"]}
    return c


def negative_of(rid, slots):
    return RULES[rid]["neg"](slots)


def variants(rid, slots):
    """冻结 §2 的另两向：**允许变体必 1 · 禁止变体必 0**。
    ⚠ 单向断言对「放松」方向失明（准则 05）⇒ 必须两向都夹。
    · 允许变体 = 语义相同、criteria 明示许可者（本例：canonical 的等价写法）
    · 禁止变体 = criteria 明示拒绝者（classify 越界标签 / extract 多字段 /
      tool_call 禁参或错工具 / format 类型错）
    """
    typ = RULES[rid]["type"]
    canon = canonical_answer(rid, slots)
    if typ == "classify":
        return {"label": canon["label"]}, {"label": "__不在允许集__"}
    if typ == "extract":
        f = dict(canon["fields"])
        return {"fields": f}, {"fields": {**f, "__extra__": "x"}}
    if typ == "tool_call":
        if canon.get("tool") is None:
            return dict(canon), {"tool": "search_news", "args": {"keyword": "x"}}
        fa = RULES[rid]["extra_crit"].get("forbid_args") or []
        a = dict(canon.get("args") or {})
        if fa:
            a[fa[0]] = 1
        else:
            return dict(canon), {"tool": "__no_such_tool__", "args": a}
        return dict(canon), {"tool": canon["tool"], "args": a}
    # format：允许 = 同值；禁止 = 类型错
    k0 = next(iter(canon))
    bad = dict(canon); bad[k0] = {"__obj__"}
    return dict(canon), bad


def _allowed_ok(typ, rid, slots, crit) -> bool:
    a, _ = variants(rid, slots)
    s, _w = SCORERS[typ](a, crit)
    if typ == "format":
        return bool(s) and format_value_ok(rid, slots, a)
    return bool(s)


def _forbidden_rejected(typ, rid, slots, crit) -> bool:
    _, f = variants(rid, slots)
    s, _w = SCORERS[typ](f, crit)
    return not bool(s)          # 禁止变体必须**裸 scorer 判 0**（format 的禁例是类型错 ⇒ 也判 0）


# ── G5：format 的值谓词（因为 _score_format **不校值**）───────────────────────
def format_value_ok(rid, slots, ans) -> bool:
    exp = E(rid, slots)
    return canonical(ans) == canonical(exp)


def _neg_rejected(typ, rid, slots, neg, crit) -> bool:
    """负例是否**被拒**。非 format：裸 scorer 判 0。format：值谓词判否（裸 scorer 对它失明）。"""
    s, _ = SCORERS[typ](neg, crit)
    if typ == "format":
        return (not bool(s)) or (not format_value_ok(rid, slots, neg))
    return not bool(s)


def slot_schema_text(rid) -> str:
    return RULES[rid]["slot_hint"]


# ══════════════════════════════════════════════════════════════════════════
def _key() -> str:
    for ln in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if ln.startswith("DEEPSEEK_API_KEY"):
            k = ln.split("=", 1)[1].strip().strip('"').strip("'")
            print("DEEPSEEK_API_KEY len =", len(k))
            return k
    return ""


def ask(key, user, model, timeout=600):
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": model, "temperature": 0.7,
                         "messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": user}]}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8"))
    return (d["choices"][0]["message"].get("content") or "")


def parse_array(text) -> list:
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1] if "\n" in t else t
        t = t.rstrip()
        if t.endswith("```"):
            t = t[:-3]
    i, j = t.find("["), t.rfind("]")
    if i >= 0 and j > i:
        try:
            v = json.loads(t[i:j + 1])
            return v if isinstance(v, list) else []
        except Exception:
            return []
    return []


def rules_by_type(t) -> list[str]:
    return [rid for rid, r in RULES.items() if r["type"] == t]


def answer_shape(rid) -> dict:
    """该规则的**答案形状**（用 <槽位名> 占位）—— 由 E 在符号槽位上求值得到，⛔ 不手写。
    ⚠ 若 E 含数值运算（符号值会抛）⇒ 用规则自己声明的 `shape`。"""
    if RULES[rid].get("shape") is not None:
        return RULES[rid]["shape"]
    return canonical_answer(rid, {k: f"<{k}>" for k in DEMO})


def _rule_line(rid) -> str:
    r = RULES[rid]
    js = json.dumps(answer_shape(rid), ensure_ascii=False)
    extra = ""
    if r["type"] == "classify" and r.get("_labels"):
        extra = f"   ⚠ `label` 只能取 {r['_labels']} 之一，⛔ 不许自造标签"
    qc = "   ⚠ surface 必须出现「问财」二字" if rid.startswith("v2_tc_iwencai") else ""
    return f"  - {rid} | 槽位: {slot_schema_text(rid)} | 答案形状: {js}{extra}{qc}"


def teacher_prompt(typ: str, n: int) -> str:
    cat = "\n".join(_rule_line(rid) for rid in rules_by_type(typ))
    # ⚠ 每类型的 surface 结构**必须贴合真实语料** —— 实测 `build_prompt`：
    #   classify/extract/tool_call 的键集/标签集/工具表**由 criteria 渲染进 prompt**；
    #   但 **format 不渲染键名也不渲染类型**（契约是 `{{"<键>": <值>, ...}}` 占位）
    #   ⇒ format 的**键名与类型必须出现在 surface 文本里**，否则模型只能猜（真实语料正是这么写的）。
    note = ""
    if typ == "format":
        note = ("\n⚠ **format 的 surface 必须像真实语料那样先声明每个键及其类型**，格式逐字为：\n"
                "   `输出<用途>：<k1>(字符串) <k2>(数字) <k3>(布尔) …。` 换行再给 `<k1>=…, <k2>=…, <k3>=…。`\n"
                "   （类型只能是 字符串 / 数字 / 布尔，必须与你给的 slots 取值类型一致）。\n")
    elif typ == "tool_call":
        note = ("\n⚠ tool_call 的 surface 里，**用户显式给出的可选参数必须写进去**"
                "（如「最近 N 天」→ days=N、「给我 N 只」→ limit=N），⛔ 别写成模糊说法。\n")
    return f"""你在为一个本地小模型生成「机械任务」的训练实例。类型 = **{typ}**。
{note}

可选规则（每条规则决定【语义】，你⛔ 无权发明新规则/新取值；只能从下面挑，取值必须落在槽位说明允许的域内）：
{cat}

请生成 **{n}** 个实例，输出一个 JSON 数组，每个元素形如：
{{"rule_id": "<上面某条>", "slots": {{<该规则的槽位取值>}}, "surface": "<一句自然语言请求（中文，作为用户输入）>", "canonical": <按「答案形状」把槽位值代进去后的对象>}}

严格约束（错一条该元素作废）：
1. `canonical` = 把该规则的「答案形状」里的 `<槽位名>` **原样替换成你给的 slots 取值** ——
   ⛔ 不许改名、⛔ 不许自造取值、⛔ 不许掺入你自己的判断。若规则给了 `label` 的允许集，必须从里面选。
   若占位形如 `<按…算出的…>`（不是槽位名）⇒ 按该规则的槽位说明**算出**该值再填入。
2. `surface` 是**用户口吻**的中文自然语言请求（只说事，⛔ 不要写出答案）。
3. 槽位取值要**多样**、彼此不重复（关键词、代码、数字都要换）。
4. 只输出 JSON 数组，⛔ 不要解释、⛔ 不要 markdown 围栏。

⛔ 只输出这个数组。"""


def _precheck(frozen=None, sidecar=None, label="冻结件") -> int:
    """0) 官方入口闸门（⛔ 不许绕过）—— 冻结件旁挂哈希。
    ⚠ 放大臂必须**同时**过两道：v2 冻结件（无参默认）+ 放大臂预注册件（`frozen`/`sidecar`）。"""
    cmd = [sys.executable, "-X", "utf8", str(PRECHECK)]
    if frozen:
        cmd += ["--frozen", str(frozen), "--sidecar", str(sidecar)]
    rc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    print(rc.stdout.strip().splitlines()[-6:] if rc.stdout else "")
    if rc.returncode != 0:
        print(f"⛔ {label}闸门 rc={rc.returncode} ⇒ ⛔ 不许开跑")
        return rc.returncode
    print(f"✅ {label}闸门 rc=0")
    return 0


def _selfcheck() -> bool:
    """1) 自证：拿【已知坏样本】喂 G1/G2，证明会红（准则 10）
    ⚠ format 的形状特殊（round-32:60）：`_score_format` **只校键在+类型对、⛔ 不校值**
    ⇒ 值错负例在裸 scorer 下**必然得 1**（这正是 G5 存在的理由）⇒ 它的"判 0"由**值谓词**完成。"""
    ok = True
    for rid in list(RULES):
        typ = RULES[rid]["type"]
        demo = _demo_slots(rid)
        c, ans = criteria_of(rid, demo), canonical_answer(rid, demo)
        s_ok, why = SCORERS[typ](ans, c)
        neg = negative_of(rid, demo)
        s_neg, neg_why = SCORERS[typ](neg, c)
        bad = (not s_ok) or _neg_rejected(typ, rid, demo, neg, c) is False
        if typ == "format":
            # 负例必须【schema 合法（裸 scorer 看不见）】且【值谓词拒绝】
            bad = bad or (not bool(s_neg)) or format_value_ok(rid, demo, neg)
        # 冻结 §2 的另两向：允许变体必 1 · 禁止变体必 0（准则 05：单向断言对放松方向失明）
        allow_ok = _allowed_ok(typ, rid, demo, c)
        forbid_ok = _forbidden_rejected(typ, rid, demo, c)
        if bad or not allow_ok or not forbid_ok:
            ok = False
            print(f"⛔ 自证失败 {rid}: canon={s_ok}({why}) neg_scorer={s_neg}({neg_why}) "
                  f"allow={allow_ok} forbid={forbid_ok}")
    return ok


def _collect(key, model, alloc, exclude_keys=frozenset(), tag="") -> list:
    """2) 老师逐类型生成（⚠ 类型内先去重 ⇒ 每类**凑满**配额，而非事后全局塌掉）。
    `exclude_keys` = 已有生成件的 **(rule_id, canonical) 键集** ⇒ 放大臂 ⛔ 不与 pilot 那 30 条撞。
    ⚠ 2026-10-12 修正（顾问第 55 轮 Q1/Q4）：去重键**必须与落盘门 `_gate_and_write` 一致**
    （`(rule_id, canonical)`）。旧版只按 `canonical` 去重 ⇒ classify 的 `{"label":L}` 跨 rule_id
    被误杀（9 条规则并集仅 24 个 label），把生成容量压到贴顶 ⇒ 增量配额凑不满。⛔ 不是改设计。"""
    out_rows = []
    for typ, n in alloc.items():
        if n <= 0:
            continue
        got, seen_t, calls = [], set(exclude_keys), 0
        while len(got) < n and calls < 8:
            calls += 1
            arr = parse_array(ask(key, teacher_prompt(typ, n - len(got) + 3), model))
            for el in arr:
                row = _validate(el, typ)
                if row:
                    k = (row["rule_id"], canonical(canonical_answer(row["rule_id"], row["slots"])))
                    if k in seen_t:
                        continue
                    seen_t.add(k); got.append(row)
            print(f"  {tag}{typ}: 第 {calls} 次调用后累计有效 {len(got)}/{n}")
        out_rows.extend(got[:n])
    return out_rows


def _scale(a) -> int:
    """第 32 轮 Q4 的**放大臂**：保留已过门的 pilot 生成件，按冻结分配公式只生成**增量**，
    合成 N_total 条 ⇒ 供 `v3(800) + N_total` 的配对臂。
    ⛔ 不改冻结件 · ⛔ 不重生成 pilot · ⛔ 不缩配（配额没凑满 = 改设计 ⇒ 停）。"""
    N = a.scale_to
    print("=" * 74)
    print(f"MC-4 蒸馏 v2 **放大臂** —— N_total={N}（第 32 轮 Q4；pilot={PILOT_N}）")
    print("=" * 74)
    if _precheck() != 0:
        return 2
    if _precheck(PREREG_SCALE, PREREG_SCALE_SIDECAR, label="放大臂预注册") != 0:
        return 2
    if not _selfcheck():
        print("⛔ 规则集自证未过（canonical 必 1 · 负例必 0 · 允许变体必 1 · 禁止变体必 0） ⇒ 停")
        return 2
    print(f"✅ 规则集自证：{len(RULES)} 条規則 四向全过")

    # 分配：⛔ 由冻结公式算（alloc_for 已在 N=30 上逐字复现冻结点）
    a_full, a_pil = alloc_for(N), alloc_for(PILOT_N)
    inc = {k: a_full[k] - a_pil[k] for k in a_full}
    if any(v < 0 for v in inc.values()):
        print(f"⛔ N={N} 的分配不是 pilot 分配的逐类放大（{a_full} vs {a_pil}）⇒ 停"); return 2
    cap = arith_cap_for(N)
    print(f"分配（第 32 轮 Q3 公式，⛔ 非我拍）：N={N} ⇒ {a_full}")
    print(f"{' ' * 34}pilot {PILOT_N} ⇒ {a_pil}")
    print(f"{' ' * 34}增量 = {inc} = {sum(inc.values())} 条")
    print(f"纯算术 rule_id 上限 floor({N}*0.25) = {cap}")

    # 载入已过门的 pilot 生成件（⛔ 只读；不重生成）
    src = pathlib.Path(a.in_rows)
    pil = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
    if len(pil) != PILOT_N:
        print(f"⛔ {src} 有 {len(pil)} 行 ≠ {PILOT_N} ⇒ 不是 pilot 生成件"); return 2
    prefix = [(r["id"], r["prompt"], r["canonical"]) for r in pil]      # 跨轮漂移自证用
    ex = {(r["rule_id"], canonical(canonical_answer(r["rule_id"], r["slots"]))) for r in pil}
    pil_raw = [{"rule_id": r["rule_id"], "type": r["type"], "slots": r["slots"], "surface": r["input"]}
               for r in pil]

    if a.dry_run:
        print(f"✅ dry-run 结束（⛔ 未调用老师）—— 分配/自证已验；待生成增量 {inc}")
        return 0
    key = _key()
    if not key:
        print("⛔ 无 key"); return 3

    new = _collect(key, a.model, inc, exclude_keys=ex, tag="inc ")
    need = sum(inc.values())
    if len(new) != need:
        print(f"⛔ 增量只拿到 {len(new)}/{need} ⇒ 配额没凑满（⛔ 不缩配：那会改设计）⇒ 停手")
        return 4

    # ── 增量**自身**也要过门（round-54 Q3：⛔ 别让已过门的旧 30 条把它盖住）──
    inc_cap = arith_cap_for(need)
    inc_arith = sum(1 for r in new if RULES[r["rule_id"]]["arith"])
    inc_distinct = len({r["rule_id"] for r in new})
    print(f"\n增量自身门：纯算术 {inc_arith} ≤ {inc_cap} : {'✅' if inc_arith <= inc_cap else '⛔'}"
          f" · distinct rule_id {inc_distinct} ≥ 4 : {'✅' if inc_distinct >= 4 else '⛔'}")
    if inc_arith > inc_cap or inc_distinct < 4:
        print("⛔ 增量自身未过门 ⇒ 停手"); return 4

    # ── 评测集不得含生成件（round-54 Q4 评测侧）—— ⚠ 实测，⛔ 不假设为 0（准则 06：恒真的判据是假的）──
    rows = pil_raw + new
    our = {_sig(r["surface"]) for r in rows}
    ev_hit = {}
    for tag_, p in ([("cf5/6/7", ROOT / "logs" / "tmp" / "_mc4" / f"confirm_v{V}_eval_dir" / "tasks.jsonl")
                     for V in (5, 6, 7)]
                    + [("frozen203", ROOT / "evals" / "frozen" / "tool_contract_v1" / "tasks.jsonl")]):
        if not p.exists():
            print(f"  ⚠ {tag_}: {p} 不在 ⇒ 这条**没验**（⛔ 不当作通过）"); continue
        ev = {_sig(json.loads(l)["input"]) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}
        ev_hit[tag_] = len(ev & our)
        print(f"  评测集 {tag_}: n={len(ev)} 与生成件({len(our)}) 交集 = {ev_hit[tag_]} "
              f"{'✅' if ev_hit[tag_] == 0 else '⛔'}")
    if any(v for v in ev_hit.values()):
        print("⛔ 生成件撞进评测集 ⇒ 停手（会污染判决尺）"); return 4

    stem = a.stem or f"scale{N}"
    quotas = [(t, sum(1 for r in rows if r["type"] == t)) for t in a_full]
    return _gate_and_write(
        rows, quotas, a.out, arith_cap=cap, stem=stem, expect_prefix=prefix,
        extra={"N_total_target": N, "pilot_rows": PILOT_N,
               "increment_target": inc, "increment_got": len(new),
               "increment_gate": {"arith": inc_arith, "arith_cap": inc_cap,
                                  "distinct": inc_distinct},
               "eval_intersection": ev_hit,
               "in_rows": str(src),
               "q4_rule": "N_total = ceil(45/Delta_p_pp) · Delta_p_pp=+0.6366 ⇒ 71（新增 41）"})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek-v4-flash")
    ap.add_argument("--dry-run", action="store_true", help="⛔ 不调用老师，只验 E/criteria/负例自证")
    ap.add_argument("--red-team", action="store_true", help="准则 10：喂已知坏样本证明每道门会红")
    ap.add_argument("--out", default=str(OUT_DIR))
    ap.add_argument("--scale-to", type=int, default=0,
                    help="第 32 轮 Q4 放大：目标**总条数** N_total（⛔ 0 = 跑原 30 条 pilot 路径）")
    ap.add_argument("--in-rows", default=str(OUT_DIR / "pilot_train_fit.jsonl"),
                    help="放大臂要**保留**的已过门生成件（⛔ 只读，不重生成）")
    ap.add_argument("--stem", default="", help="落盘文件名前缀（默认 pilot / scale<N>）")
    a = ap.parse_args()

    if a.red_team:
        return _red_team(arith_cap=arith_cap_for(a.scale_to) if a.scale_to else ARITH_RULE_CAP)
    if a.scale_to:
        return _scale(a)

    print("=" * 74)
    print("MC-4 蒸馏 v2 pilot —— 生成 + 硬门 G1–G5")
    print("=" * 74)
    if _precheck() != 0:
        return 2
    if not _selfcheck():
        print("⛔ 规则集自证未过（canonical 必 1 · 负例必 0 · 允许变体必 1 · 禁止变体必 0） ⇒ 停")
        return 2
    print(f"✅ 规则集自证：{len(RULES)} 条規則 四向全过"
          "（canonical 必 1 · 负例必 0 · 允许变体必 1 · 禁止变体必 0；"
          "format 的负例由值谓词判，因其裸 scorer 对值错失明）")

    if a.dry_run:
        print("✅ dry-run 结束（⛔ 未调用老师）")
        return 0

    key = _key()
    if not key:
        print("⛔ 无 key"); return 3

    out_rows = _collect(key, a.model, ALLOC)
    quotas = [(typ, sum(1 for r in out_rows if r["type"] == typ)) for typ in ALLOC]
    return _gate_and_write(out_rows, quotas, a.out)


DEMO = {"q": "高股息 破净 央企", "kw": "固态电池 电解质", "d": 5, "cat": "industry", "n": 10,
        "ic": "000300", "code": "600519", "lab": "看多", "t": 0.5, "te": 1.2,
        "p": "1.37", "ev": "分红", "dir": "涨", "px": "12.40", "tv": "2.31", "g": "12.5",
        "ind": "食品饮料", "amt": "3500", "en": 12.4, "st": 11.6, "tk": 14.1,
        "side": "buy", "sh": 100, "lv": "mid", "pct": 20, "typ": "突破", "msg": "上穿年线",
        "name": "mom_20", "w": 0.15, "dest": "risk", "pri": 2, "why": "超限", "x": "你好"}


def _demo_slots(rid) -> dict:
    """自证用的确定性槽位（超集：E 只读它自己需要的键）。
    ⚠ classify 的 `lab` 必须取自**该规则自己的标签集**（⛔ 用一个全局 'lab' 会越界）。"""
    s = dict(DEMO)
    r = RULES[rid]
    if r["type"] == "classify" and r.get("_labels"):
        s["lab"] = r["_labels"][0]
    return s


def _validate(el, typ):
    """把一个老师元素过成一条 pilot 行（⛔ 不求老师自报 canonical 作准，只作待核）。"""
    try:
        rid = el["rule_id"]
    except Exception:
        return None
    if rid not in RULES or RULES[rid]["type"] != typ:
        return None
    slots = el.get("slots") or {}
    try:
        canon = E(rid, slots)
    except Exception:
        return None
    # G1 牙齿：老师自报 canonical == E(rule,slots)
    tcanon = el.get("canonical")
    if canonical(tcanon) != canonical(canonical_answer(rid, slots)):
        return None
    surface = (el.get("surface") or "").strip()
    if not surface or len(surface) < 6:
        return None
    if rid.startswith("v2_tc_iwencai") and "问财" not in surface:
        return None
    # format 的键名+类型**必须出现在 surface 里**（否则 build_prompt 不渲染它们 ⇒ 模型只能猜）
    if typ == "format":
        tw = {"string": "字符串", "number": "数字", "boolean": "布尔", "array": "数组", "object": "对象"}
        canon = canonical_answer(rid, slots)
        if not all(f"{k}({tw.get(_pytype(v), '?')})" in surface for k, v in canon.items()):
            return None
    return {"rule_id": rid, "type": typ, "slots": slots, "surface": surface}


def _pytype(v):
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return "string"


def _gate_and_write(rows, quotas, outdir_, arith_cap=ARITH_RULE_CAP, stem="pilot",
                    extra=None, expect_prefix=None):
    """pilot 路径用默认参数；放大臂传 `arith_cap`/`stem`/`extra`/`expect_prefix`。
    ⚠ ⛔ 不声称"逐字节不变" —— manifest 多了一个 `arith_cap` 键（加键，⛔ 不改已有键的值）。
    ⚠ 已落盘的 pilot 生成件**不被本脚本重写**（放大臂是别的 `stem`/目录）。"""
    outdir = pathlib.Path(outdir_); outdir.mkdir(parents=True, exist_ok=True)
    # 去重：同 (rule_id, canonical) 只留一条
    seen, uniq = set(), []
    for r in rows:
        k = (r["rule_id"], canonical(canonical_answer(r["rule_id"], r["slots"])))
        if k in seen:
            continue
        seen.add(k); uniq.append(r)

    recs, g1 = [], 0
    for i, r in enumerate(uniq):
        rid = r["rule_id"]; typ = r["type"]
        crit = criteria_of(rid, r["slots"])
        ans = canonical_answer(rid, r["slots"])
        neg = negative_of(rid, r["slots"])
        task = {"id": f"v2p_{i:04d}", "type": typ, "input": r["surface"], "criteria": crit}
        prompt = build_prompt(task)
        sc_ok, why = SCORERS[typ](ans, crit)
        neg_s, neg_why = SCORERS[typ](neg, crit)
        rejected = _neg_rejected(typ, rid, r["slots"], neg, crit)
        # format 的"判 0"由值谓词完成；并要求负例 schema 合法（证明它是"语义错"而非"结构错"）
        neg_ok = rejected and (bool(neg_s) if typ == "format" else True)
        g5 = format_value_ok(rid, r["slots"], ans) if typ == "format" else True
        allow_ok = _allowed_ok(typ, rid, r["slots"], crit)
        forbid_ok = _forbidden_rejected(typ, rid, r["slots"], crit)
        recs.append({"id": task["id"], "split": "train_fit", "type": typ, "prompt": prompt,
                     "input": r["surface"],       # ⭐ 存原始题面 ⇒ 下游可原样重建 task 并重算 build_prompt(task)==prompt
                     "canonical": ans, "criteria": crit, "skeleton_id": "sk_" + rid,
                     "signature": hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16],
                     "source": "teacher_gen", "synthetic": True, "generator": "mc4_distill_v2_pilot",
                     "validation": {"canonical_score": int(bool(sc_ok)), "neg_score": int(bool(neg_s)),
                                    "neg_rejected": int(bool(rejected)),
                                    "neg_schema_valid": int(bool(neg_s)),
                                    "allowed_ok": int(bool(allow_ok)),
                                    "forbidden_ok": int(bool(forbid_ok)),
                                    "neg_why": neg_why, "g5_value_ok": bool(g5)},
                     "rule_id": rid, "slots": r["slots"]})
        if sc_ok:
            g1 += 1

    # ⭐ 合并臂的**跨轮漂移自证**（准则 32：量到的那份 == 上轮盘上那份）——
    #    前 len(expect_prefix) 条必须与上一轮已过门的生成件**逐字段**相等（⛔ 不是"看起来一样"）。
    if expect_prefix:
        k = len(expect_prefix)
        assert len(uniq) >= k, f"合并后 {len(uniq)} < 已有 {k}"
        for i, (eid, eprompt, ecanon) in enumerate(expect_prefix):
            if (recs[i]["id"], recs[i]["prompt"], recs[i]["canonical"]) != (eid, eprompt, ecanon):
                print(f"⛔ 漂移：第 {i} 条 ≠ 上轮盘上那份（{recs[i]['id']} vs {eid}）"); return 4
        print(f"✅ 跨轮漂移自证：前 {k} 条与上轮生成件逐字段相等（id/prompt/canonical）")

    # ── 硬门判定 ──
    gates = _evaluate(recs, _load_units(SPLIT_DIR), arith_cap=arith_cap)
    n = gates["n"]
    print("\n" + "=" * 74)
    print(f"生成 {n} 条（配额 {quotas}）· 去重后唯一 {len(uniq)}")
    print(f"  G1 canonical_score==1        : {'✅' if gates['G1'] else '⛔'}  ({gates['g1']}/{n})")
    print(f"  G2 每条负例被拒（format 走值谓词）: {'✅' if gates['G2'] else '⛔'}")
    print(f"  G2b 允许变体必1 · 禁止变体必0  : {'✅' if gates['G2b'] else '⛔'}  (冻结§2 双向夹逼)")
    print(f"  G3 criteria 自证 100%        : {'✅' if gates['G3'] else '⛔'}")
    print(f"  G4 新单元 ∩(mine,local_test)=0: {'✅' if gates['G4'] else '⛔'}  (撞 {gates['collide']})")
    print(f"  G5 format 值谓词 pass        : {'✅' if gates['G5'] else '⛔'}")
    print(f"  [附加] 纯算术规则 {gates['arith']} ≤ {arith_cap} : {'✅' if gates['arith'] <= arith_cap else '⛔'}")
    print(f"  [附加] distinct rule_id {gates['distinct']} ≥ 4 : {'✅' if gates['distinct'] >= 4 else '⛔'}")
    passed = gates["passed"]
    print(f"  ⇒ {n} 条 {('pilot' if stem == 'pilot' else stem)} 硬门 : "
          f"{'✅ 全过' if passed else '⛔ 未过 ⇒ 停手，⛔ 不花剩下的调用'}")

    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / f"{stem}_train_fit.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n", encoding="utf-8", newline="\n")
    man = {
        "frozen_sidecar": FROZEN_SIDECAR.read_text(encoding="utf-8").strip(),
        "alloc": alloc_for(n) if n != PILOT_N else ALLOC, "arith_cap": arith_cap,
        "n": n, "quotas": quotas,
        "gates": {k: gates[k] for k in ("G1", "G2", "G2b", "G3", "G4", "G5")} |
                 {"arith": gates["arith"], "distinct_rule": gates["distinct"], "passed": passed},
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    if extra:
        man.update(extra)
    (outdir / f"{stem}_manifest.json").write_text(
        json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✅ 落盘 {outdir}/{stem}_train_fit.jsonl + {stem}_manifest.json")
    return 0 if passed else 4


def _evaluate(recs, mine_units, arith_cap: int = ARITH_RULE_CAP) -> dict:
    """纯判定（⛔ 不落盘）—— 供 _gate_and_write 与 _red_team 共用（准则 32：量到的那份 = 判定的那份）。
    ⚠ `arith_cap` 必须随 N 缩放（= floor(N*0.25)），⛔ 不写死 —— 写死会把大门在放大臂上悄悄放宽。"""
    n = len(recs)
    g1 = sum(1 for r in recs if r["validation"]["canonical_score"] == 1)
    G1 = g1 == n and n > 0
    G2 = all(r["validation"]["neg_rejected"] == 1 and
             (r["validation"]["neg_schema_valid"] == 1 if r["type"] == "format" else True)
             for r in recs)
    G3 = all(r["validation"]["canonical_score"] == 1 for r in recs)
    G5 = all(r["validation"]["g5_value_ok"] for r in recs)
    # G2b：冻结 §2 的另两向 —— 允许变体必 1 · 禁止变体必 0（准则 05 双向夹逼）
    G2b = all(r["validation"]["allowed_ok"] == 1 and r["validation"]["forbidden_ok"] == 1
              for r in recs)
    new_units = {(r["skeleton_id"], r["signature"]) for r in recs}
    collide = len(new_units & mine_units)
    G4 = collide == 0 and len(new_units) > 0
    arith = sum(1 for r in recs if RULES[r["rule_id"]]["arith"])
    distinct = len({r["rule_id"] for r in recs})
    return {"G1": G1, "G2": G2, "G2b": G2b, "G3": G3, "G4": G4, "G5": G5, "arith": arith,
            "distinct": distinct, "n": n, "g1": g1, "collide": collide,
            "passed": G1 and G2 and G2b and G3 and G4 and G5 and arith <= arith_cap and distinct >= 4}


def _red_team(arith_cap: int = ARITH_RULE_CAP) -> int:
    """准则 10：拿【已知坏样本】逐门喂一遍，证明每道门**真的会红**（⛔ 不是只绿一次）。
    ⚠ 附加门（纯算术 > 上限）的喂靶条数必须 = `arith_cap + 1`，⛔ 不写死 8
    —— 写死时若 cap≥8，这道门**永远绿**（闸变哑而它自己不知道）。"""
    def good_rec(rid, sig):
        return {"type": RULES[rid]["type"], "rule_id": rid, "skeleton_id": "sk_" + rid, "signature": sig,
                "validation": {"canonical_score": 1, "neg_rejected": 1, "neg_schema_valid": 1,
                               "allowed_ok": 1, "forbidden_ok": 1, "g5_value_ok": True}}
    base_rules = ["v2_ex_vol", "v2_ex_evt", "v2_ex_dir", "v2_ex_px"]
    base = [good_rec(r, f"s{i}") for i, r in enumerate(base_rules)]
    print("=" * 74)
    print("⛔ 红队（准则 10）：每道门喂【已知坏样本】，证明它会红")
    print("=" * 74)
    g = _evaluate(base, set(), arith_cap=arith_cap)
    print(f"  基线（全好）: passed={g['passed']}  （期望 True）")
    ok = bool(g["passed"])

    def flip(name, mutate, want_key, mine=()):
        r = [dict(x, validation=dict(x["validation"])) for x in base]
        mutate(r)
        gg = _evaluate(r, set(mine), arith_cap=arith_cap)
        red = (gg[want_key] is False) and (gg["passed"] is False)
        print(f"  {name}: {want_key}={'红' if gg[want_key] is False else '绿'} passed={gg['passed']}  {'✅' if red else '⛔ 没红!'}")
        return red

    def m_g1(r):
        r[0]["validation"]["canonical_score"] = 0
    def m_g2(r):
        r[0]["validation"]["neg_rejected"] = 0
    def m_g4(r):
        r[0]["signature"] = "COLLIDE"
    def m_g5(r):
        r[0]["validation"]["g5_value_ok"] = False
    def m_g2b_allow(r):
        r[0]["validation"]["allowed_ok"] = 0
    def m_g2b_forbid(r):
        r[0]["validation"]["forbidden_ok"] = 0
    def m_distinct(r):
        r[:] = [good_rec("v2_ex_vol", f"d{i}") for i in range(4)]

    ok &= flip("G1（canonical 判 0）      ", m_g1, "G1")
    ok &= flip("G2（负例未被拒）          ", m_g2, "G2")
    ok &= flip("G2b（允许变体被误拒）     ", m_g2b_allow, "G2b")
    ok &= flip("G2b（禁止变体漏过）       ", m_g2b_forbid, "G2b")
    ok &= flip("G4（单元撞 mine）        ", m_g4, "G4", mine=[("sk_v2_ex_vol", "COLLIDE")])
    ok &= flip("G5（format 值谓词否）     ", m_g5, "G5")
    ok &= flip("附加（distinct < 4）      ", m_distinct, "passed")

    # 附加：纯算术 > 上限 —— 需 >cap 条算术规则才可能红（临时注入 cap+1 条假算术 rule）
    nfake = arith_cap + 1
    fake = {f"rt_arith_{i}": {"type": "classify", "arith": True} for i in range(nfake)}
    RULES.update(fake)
    try:
        r8 = [good_rec("v2_ex_vol", f"a{i}") for i in range(nfake)]
        for i, x in enumerate(r8):
            x["rule_id"] = f"rt_arith_{i}"; x["skeleton_id"] = f"sk_rt_arith_{i}"
        gg = _evaluate(r8, set(), arith_cap=arith_cap)
        red = (gg["arith"] > arith_cap) and (gg["passed"] is False)
        print(f"  附加（纯算术 > 上限）     : arith={gg['arith']} > {arith_cap} passed={gg['passed']}  "
              f"{'✅' if red else '⛔ 没红!'}")
        ok &= red
    finally:
        for k in fake:
            RULES.pop(k, None)

    print(f"  ⇒ 红队 : {'✅ 六门(G1/G2/G2b×2/G4/G5)+两附加都能变红' if ok else '⛔ 有门恒绿（哑闸）'}")
    return 0 if ok else 5



def _load_units(split_dir: pathlib.Path) -> set:
    """读 mine/local_test 的 (skeleton_id, 签名) 单元（并查集近似：直接用对）。"""
    units = set()
    if not split_dir.exists():
        return units
    for nm in ("mine", "local_test"):
        p = split_dir / f"{nm}.jsonl"
        if not p.exists():
            continue
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                units.add((r.get("skeleton_id"), _sig(r.get("input", ""))))
    return units


def _sig(text) -> str:
    return hashlib.sha1(re.sub(r"\s+", " ", (text or "")).strip().encode("utf-8")).hexdigest()[:16]


if __name__ == "__main__":
    raise SystemExit(main())
