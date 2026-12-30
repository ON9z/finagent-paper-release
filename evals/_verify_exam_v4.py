# -*- coding: utf-8 -*-
"""MC-4 考试 v4 —— **独立解算器**：只读题面，把答案重算一遍，与金标对拍。

## 为什么非要这一层

`_probe_v4_selftest.py` 只证明「金标回复 = 判据」，⛔ **不证明「金标 = 题面的正确答案」**。
v4c 的四条倒序金标、两条银行家舍入金标，**全都通过了双向自检**（因为自检拿金标当输入构造
"好回复"，它当然过）。⇒ 这一类错只有**第二个解算器**能抓到。

## 独立性怎么保证

1. 解析的输入是 `input`（**模型看到的那段原文**），⛔ 不是生成器里的变量；
2. 公式按**题面写的那句话**实现，⛔ 不 import 生成器；
3. 舍入一律 `ROUND_HALF_UP`（题面契约写的「逢五进一」）；
4. S7 的工具/参数名对拍**真实 registry**，代码对拍 **`stocks` 表**（含退市检查）。

⛔ 只读；不写任何文件。rc=0 才算金标可信。
"""
from __future__ import annotations

import json
import pathlib
import re
import sqlite3
import sys
from decimal import Decimal, ROUND_HALF_UP

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
P = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    REPO / "evals" / "frozen" / "mc4_exam_v4" / "tasks.jsonl"
DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")


def _r(x, nd=2) -> str:
    q = Decimal(repr(round(float(x), 10))).quantize(Decimal("1." + "0" * nd), rounding=ROUND_HALF_UP)
    z = Decimal(0).quantize(q)
    return ("%." + str(nd) + "f") % (0.0 if q == z else q)


# ───────────────────────────────── S1
RE_S1_0 = re.compile(r"2024 年营业收入 ([\d.]+) 亿元。2025 年先发生主业变化，使收入\*\*在上一年基数上\*\*"
                     r"变动 (-?[\d.]+)%；随后发生并表，使收入\*\*在上一步结果的基础上\*\*再变动 (-?[\d.]+)%")
RE_S1_1 = re.compile(r"2024 年营业收入 ([\d.]+) 亿元，净利率 (-?[\d.]+)%。2025 年营业收入\*\*在上年基础上\*\*"
                     r"增长 (-?[\d.]+)%，净利率变为 (-?[\d.]+)%")
RE_S1_2 = re.compile(r"基期营业收入 ([\d.]+) 亿元，此后 \*\*(\d+) 年\*\*每年都按 ([\d.]+)%")
RE_S1_3 = re.compile(r"业务([A-C]) 收入 ([\d.]+) 亿元、增速 (-?[\d.]+)%")
RE_S1_4 = re.compile(r"营业收入 ([\d.]+) 亿元，毛利率 (-?[\d.]+)%，销售费用率 (-?[\d.]+)%，"
                     r"管理费用率 (-?[\d.]+)%，所得税率 ([\d.]+)%")
RE_S1_5 = re.compile(r"2025 年营业收入 ([\d.]+) 亿元，比上年增长 (-?[\d.]+)%。"
                     r"2024 年营业收入\*\*比上年\*\*增长 (-?[\d.]+)%")


def v_s1(t):
    if m := RE_S1_0.search(t):
        X, a, b = float(m[1]), float(m[2]), float(m[3])
        return _r(X * (1 + a / 100) * (1 + b / 100))
    if m := RE_S1_1.search(t):
        X, m0, g, m1 = float(m[1]), float(m[2]), float(m[3]), float(m[4])
        return _r(X * (1 + g / 100) * m1 / 100)
    if m := RE_S1_2.search(t):
        X, y, g = float(m[1]), int(m[2]), float(m[3])
        return _r(X * (1 + g / 100) ** y)
    segs = RE_S1_3.findall(t)
    if len(segs) == 3:
        old = sum(float(s[1]) for s in segs)
        new = sum(float(s[1]) * (1 + float(s[2]) / 100) for s in segs)
        return _r((new / old - 1) * 100)
    if m := RE_S1_4.search(t):
        X, gp, e1, e2, tx = map(float, m.groups())
        return _r(X * (gp - e1 - e2) / 100 * (1 - tx / 100))
    if m := RE_S1_5.search(t):
        X, a, b = map(float, m.groups())
        return _r(X / (1 + a / 100) / (1 + b / 100))
    raise ValueError("S1 无法解析")


# ───────────────────────────────── S2
RE_S2 = {
    "A": re.compile(r"2025 年公司实现营业收入 ([\d.]+) 亿元"),
    "A1": re.compile(r"其中主营业务收入 ([\d.]+) 亿元"),
    "A3": re.compile(r"境外收入 ([\d.]+) 亿元"),
    "G": re.compile(r"营业成本 ([\d.]+) 亿元"),
    "B": re.compile(r"实现归属于上市公司股东的净利润 ([\d.]+) 亿元"),
    "C": re.compile(r"扣除非经常性损益后归母净利润 ([\d.]+) 亿元"),
    "D": re.compile(r"经营活动产生的现金流量净额 ([\d.]+) 亿元"),
    "E1": re.compile(r"销售费用 ([\d.]+) 亿元"),
    "E2": re.compile(r"管理费用 ([\d.]+) 亿元"),
    "E3": re.compile(r"研发费用 ([\d.]+) 亿元"),
    "E4": re.compile(r"财务费用 (-?[\d.]+) 亿元"),
    "P": re.compile(r"母公司实现营业收入 ([\d.]+) 亿元"),
    "PB": re.compile(r"母公司实现营业收入 [\d.]+ 亿元，净利润 ([\d.]+) 亿元"),
}


def _q(t) -> str:
    """只取**问句本身**。⚠ 必须截断：
    `[说明]` 里逐字写着「『母公司』与『合并』是两个口径」，若把尾巴一起拿去匹配，
    那么**每一道**题都会被 `"母公司" in q` 命中 ⇒ 独立解算器自己判错 24 条（实测）。"""
    return t.split("请回答：")[1].split("\n[")[0]


def v_s2(t):
    v = {k: float(rx.search(t)[1]) for k, rx in RE_S2.items()}
    q = _q(t)
    if "毛利率" in q:
        return _r((v["A"] - v["G"]) / v["A"] * 100)
    if "扣非净利率" in q:
        return _r(v["C"] / v["A"] * 100)
    if "净利率" in q and "母公司" in q:
        return _r(v["PB"] / v["P"] * 100)
    if "净利率" in q:
        return _r(v["B"] / v["A"] * 100)
    if "研发费用率" in q:
        return _r(v["E3"] / v["A"] * 100)
    if "期间费用率" in q:
        return _r((v["E1"] + v["E2"] + v["E3"] + v["E4"]) / v["A"] * 100)
    if "现金流量净额是归母净利润" in q:
        return _r(v["D"] / v["B"])
    if "主营业务收入占营业收入" in q:
        return _r(v["A1"] / v["A"] * 100)
    if "扣非净利润占归母净利润" in q:
        return _r(v["C"] / v["B"] * 100)
    if "境外收入占" in q:
        return _r(v["A3"] / v["A1"] * 100)
    raise ValueError("S2 无法解析: " + q[:40])


# ───────────────────────────────── S3
RE_S3_ROW = re.compile(r"\| (\d{6}) \| ([-+][\d.]+) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \|")


def v_s3(t):
    rows = [(int(a), float(b), float(c), float(d), float(e)) for a, b, c, d, e in RE_S3_ROW.findall(t)]
    if len(rows) != 30:
        raise ValueError("S3 行数 %d" % len(rows))
    q = _q(t)
    by_amt = sorted(rows, key=lambda r: r[2])
    by_pct = sorted(rows, key=lambda r: r[1])
    if m := re.search(r"成交额最高的 10 只里，PE 低于 (\d+) 的有几只", q):
        return str(sum(1 for r in by_amt[-10:] if r[4] < float(m[1])))
    if m := re.search(r"换手率高于 ([\d.]+)% 且涨跌幅为正的股票有几只", q):
        return str(sum(1 for r in rows if r[3] > float(m[1]) and r[1] > 0))
    if "涨跌幅最高的 5 只，其成交额合计" in q:
        return _r(sum(r[2] for r in by_pct[-5:]))
    if "PE 最低的 8 只，其换手率的算术平均值" in q:
        return _r(sum(r[3] for r in sorted(rows, key=lambda r: r[4])[:8]) / 8)
    if "成交额最高的 8 只里，涨跌幅为负的代码" in q:
        # 题面写「按成交额从高到低」⇒ 金标必须是降序
        return " ".join("%06d" % r[0] for r in by_amt[-8:][::-1] if r[1] < 0)
    if "涨跌幅最高的 6 只，代码**按涨跌幅从高到低**" in q:
        return " ".join("%06d" % r[0] for r in by_pct[-6:][::-1])
    raise ValueError("S3 无法解析: " + q[:40])


# ───────────────────────────────── S4
RE_S4_ROW = re.compile(r"\| \d+ \| (\d{6}) \| (\d+) \| (\S+) \|")


def v_s4(t):
    rows = RE_S4_ROW.findall(t)
    w = [int(r[1]) for r in rows]
    ind = [r[2] for r in rows]
    if len(rows) != 10:
        raise ValueError("S4 行数 %d" % len(rows))
    q = t.split("\n\n")[-1]
    if m := re.search(r"选 3 只，市值之和不超过 (\d+) 万元", q):
        C = int(m[1])
        return str(sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                       if w[a] + w[b] + w[c] <= C))
    if m := re.search(r"选 3 只，市值之和不低于 (\d+) 万元", q):
        C = int(m[1])
        return str(sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                       if w[a] + w[b] + w[c] >= C))
    if "恰好 2 只属于「银行」" in q:
        return str(sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                       if sum(1 for k in (a, b, c) if ind[k] == "银行") == 2))
    if m := re.search(r"选 4 只，市值之和不超过 (\d+) 万元", q):
        C = int(m[1])
        return str(sum(1 for a in range(10) for b in range(a + 1, 10) for c in range(b + 1, 10)
                       for e in range(c + 1, 10) if w[a] + w[b] + w[c] + w[e] <= C))
    raise ValueError("S4 无法解析: " + q[:60])


# ───────────────────────────────── S5
RE_S5 = re.compile(r"按 M1→M(\d+) 顺序）：([^。]+)。")


def v_s5(t):
    m = RE_S5.search(t)
    rs = [float(x) for x in m[2].split("、")]
    if len(rs) != int(m[1]):
        raise ValueError("S5 月份数不符")
    nav = peak = 1.0
    mdd = 0.0
    up = 0
    for r in rs:
        nav *= 1 + r / 100
        peak = max(peak, nav)
        mdd = max(mdd, (peak - nav) / peak)
        up += 1 if r > 0 else 0
    q = _q(t)
    # ⚠ 顺序不能换：题干「卡玛比率是多少？（= 累计收益率 ÷ 最大回撤）」**同时含有**
    #   「累计收益率」与「最大回撤」⇒ 先判它们会把卡玛题算成累计收益率（实测 12 条假红）。
    if "卡玛" in q:
        return _r((nav - 1) / mdd)
    if "最大回撤" in q:
        return _r(mdd * 100)
    if "上涨月份" in q:
        return str(up)
    if "累计收益率" in q:
        return _r((nav - 1) * 100)
    raise ValueError("S5 无法解析")


# ───────────────────────────────── S6
RE_S6 = re.compile(r"以 ([\d.]+) 元(买入|卖出) (\d+) 股")


def v_s6(t):
    trades = [(float(a), b, int(c)) for a, b, c in RE_S6.findall(t)]
    if not trades:
        raise ValueError("S6 无成交")
    sh = cs = 0.0
    rz = 0.0
    for p, side, k in trades:
        amt = p * k
        com = max(5.0, amt * 0.0003)
        if side == "买入":
            cs += amt + com
            sh += k
        else:
            u = cs / sh
            rz += amt - com - amt * 0.001 - u * k
            cs -= u * k
            sh -= k
    if sh <= 0:
        raise ValueError("S6 卖空")
    q = _q(t)
    if "摊薄成本" in q:
        return _r(cs / sh)
    if "累计实现的盈亏" in q:
        return _r(rz)
    raise ValueError("S6 无法解析")


# ───────────────────────────────── S7
def v_s7(r, reg, con):
    c, t = r["criteria"], r["input"]
    tool, args = c["tool"], c["args"]
    if tool not in reg:
        return "工具 %r 不在 registry（模型无从得知）" % tool
    props = reg[tool]
    bad = [k for k in args if k not in props]
    if bad:
        return "参数名 %s 不在 %s 的 schema %s" % (bad, tool, sorted(props))
    for k in c.get("forbid_args") or []:
        if k in props:
            return "forbid_args %r 其实是合法参数（题目自相矛盾）" % k
    if "symbol" in args:
        sym = args["symbol"]
        if not re.fullmatch(r"\d{6}", str(sym)):
            return "symbol=%r 不是 6 位代码" % (sym,)
        row = con.execute("select name,delist_date from stocks where code=?", (sym,)).fetchone()
        if not row:
            return "symbol=%r 不在 stocks 表" % sym
        if row[1]:
            return "symbol=%r 已退市（%s）" % (sym, row[1])
        # ⚠ 只对**真的是股票名**的「…」做名字对拍：契约文本里也有「更方便」这种引号，
        #   直接取第一个「」会把契约当成股票名（实测 8 条假红）。
        for nm in re.findall(r"「([^」]+)」", t):
            if con.execute("select 1 from stocks where name=?", (nm,)).fetchone():
                if nm != row[0]:
                    return "题面写「%s」而 %s 是 %s" % (nm, sym, row[0])
    if "index_code" in args:
        ic = str(args["index_code"])
        if not re.fullmatch(r"\d{6}", ic):
            return "index_code 不是 6 位"
        if not con.execute("select 1 from index_daily where code=? limit 1", (ic,)).fetchone():
            return "index_code=%r 不在 index_daily" % ic
    elif "symbol" in args:
        # ⚠ 题面若**写出了** 6 位代码，金标的 symbol 必须就是它。
        #   没有这条时，把金标代码换成另一个**合法**代码照样全绿（实测 mutation 漏抓）。
        qpart = t.split("\n[契约补充]")[0]
        codes = set(re.findall(r"(?<!\d)(\d{6})(?!\d)", qpart))
        if len(codes) == 1 and str(args["symbol"]) not in codes:
            return "题面写的是 %s，金标 symbol=%r" % (codes.pop(), args["symbol"])
    # 时间换算：题面说了期限就必须与 `days` 一致
    if "days" in args:
        want = None
        if m := re.search(r"最近 (\d+) 个交易日", t):
            want = int(m[1])
        elif "最近一个月" in t:
            want = 20
        elif "近两周" in t:
            want = 10
        elif "近一个季度" in t:
            want = 60
        if want is not None and int(args["days"]) != want:
            return "days=%r 与题面期限不符（应为 %d）" % (args["days"], want)
    if tool == "query_iwencai_stocks":
        if "," in args["query"] or "，" in args["query"]:
            return "query 含逗号（契约要求空格分隔）"
        if not re.fullmatch(r"\S+ 市盈率小于\d+", args["query"]):
            return "query 形状不符：%r" % args["query"]
    if tool == "get_industry_stocks":
        hit = con.execute("select 1 from stocks where industry_sw_l1=? limit 1", (args["industry"],)).fetchone()
        if not hit:
            return "industry=%r 不是 industry_sw_l1 的真实取值" % args["industry"]
    return None


# ───────────────────────────────── S8
def v_s8(t):
    """独立实现：先把窗口内的交易日**枚举**成一个有序列表，再按序号取。
    ⛔ 与生成器的 `while` 递推不是同一种写法。"""
    import datetime as dt
    m = re.search(r"披露日为 (\d{4}-\d{2}-\d{2})，\S+为披露日([前后])第 (\d+) 个交易日", t)
    start, direction, k = m[1], m[2], int(m[3])
    hol = {dt.date(2026, 10, i) for i in range(1, 9)}
    s = dt.date.fromisoformat(start)
    days = []
    d = s - dt.timedelta(days=90) if direction == "前" else s
    end = s + dt.timedelta(days=90) if direction == "后" else s
    while d <= end:
        if d.weekday() < 5 and d not in hol:
            days.append(d)
        d += dt.timedelta(days=1)
    idx = days.index(s)
    return days[idx + k].isoformat() if direction == "后" else days[idx - k].isoformat()


# ─────────────────────────────────
def main() -> int:
    sys.path.insert(0, str(REPO))
    from src.agent.tools.registry import get_tool_registry
    reg = {s["function"]["name"]: set((s["function"].get("parameters") or {})
                                      .get("properties") or {})
           for s in get_tool_registry().schemas()}
    con = sqlite3.connect("file:%s?mode=ro" % DB.as_posix(), uri=True)
    rows = [json.loads(x) for x in P.read_text(encoding="utf-8").splitlines() if x.strip()]
    FN = {"S1_arith": v_s1, "S2_longdoc": v_s2, "S3_table": v_s3, "S4_count": v_s4,
          "S5_nav": v_s5, "S6_position": v_s6, "S8_calendar": v_s8}
    bad, err = [], []
    for r in rows:
        try:
            if r["sub_axis"] == "S7_tool":
                why = v_s7(r, reg, con)
                if why:
                    bad.append((r["id"], why))
                continue
            want = FN[r["sub_axis"]](r["input"])
            got = r["criteria"]["fields"]["answer"]
            if want != got:
                bad.append((r["id"], "重算 %r ≠ 金标 %r" % (want, got)))
        except Exception as e:                     # 解析失败 = 这条题我读不懂 ⇒ 单独列
            err.append((r["id"], "%s: %s" % (type(e).__name__, e)))
    print("n = %d" % len(rows))
    print("解析失败（= 题面与我的模板已经不一致）：%d" % len(err))
    for x in err[:10]:
        print("   ?", x)
    print("金标与独立重算不符：%d" % len(bad))
    for x in bad[:20]:
        print("   ✗", x)
    con.close()
    if bad or err:
        print("⛔ FAIL")
        return 1
    print("✅ 384 条金标全部可被【独立解算器】从题面重算出来")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
