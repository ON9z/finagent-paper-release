# -*- coding: utf-8 -*-
"""v5 金标**独立复核**：只读 `input` 的文字，重新解析参数、重新算一遍，再与 `criteria` 对拍。

为什么必须有这一层（⛔ 不是为了好看）：
  生成器里的 assert 是**自洽**检查（用同一批变量算两次），它**看不见**
  「题面写的是 A、金标算的是 B」这一类错。v4 的 `S2` 就是这样烧掉的：
  题面问「母公司口径」而说明要求「一律按合并口径」，两侧各自都「算对了」。
  ⇒ 本文件的每一条都**从字符串重新解析**，与生成器的 Python 变量没有任何共享。

判据：每条都必须 `text 重算 == criteria`；任何一条不等 ⇒ rc=1 并打印原文对照。
用法：`python -X utf8 evals/exam_v5_verify.py [--show N]`
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

HERE = pathlib.Path(__file__).resolve().parent
EXAM = HERE / "frozen" / "mc4_exam_v5" / "tasks.jsonl"
C = Decimal("0.01")


def D(x) -> Decimal:
    return Decimal(str(x))


def q2(x) -> Decimal:
    return Decimal(x).quantize(C, rounding=ROUND_HALF_UP)


def s2(x) -> str:
    return str(q2(x))


def pre(text: str) -> str:
    """截到 [契约] 之前：只把**题面**给复核器，规则文字由复核器自己按同一套规则实现。"""
    for m in ("\n[契约]", "\n[说明]", "\n[输出契约]"):
        i = text.find(m)
        if i >= 0:
            text = text[:i]
    return text


# ─────────────────────────────────── 各族：从文字重算
def v_k01(t, crit):
    ev = [(D(p), k, int(s)) for p, k, s in
          re.findall(r"以 ([\d.]+) 元(买入|卖出) (\d+) 股", t)]
    assert ev, "K01 解析不到交易"
    cost, sh = D(0), 0
    for px, kind, n in ev:
        amt = q2(px * n)
        if kind == "买入":
            cost += amt + max(D(5), q2(amt * D("0.0003")))
            sh += n
        else:
            assert n <= sh, "K01 卖出超过持仓"
            cost -= q2(cost / sh * n)
            sh -= n
    assert sh > 0
    return {"answer": s2(cost / sh)}


def v_k02(t, crit):
    p0, d, a, b, c, pp = re.search(
        r"前收盘价 ([\d.]+) 元。分红方案：每股派息 ([\d.]+) 元、每股送股 ([\d.]+) 股、"
        r"每股转增 ([\d.]+) 股、每股配股 ([\d.]+) 股（配股价 ([\d.]+) 元/股）", t).groups()
    return {"answer": s2((D(p0) - D(d) + D(c) * D(pp)) / (1 + D(a) + D(b) + D(c)))}


def v_k03(t, crit):
    code, st, p0 = re.search(r"股票代码 (\d+)(（ST）)?，前收盘价 ([\d.]+) 元", t).groups()
    if st:
        lim = D("0.05")
    elif code.startswith(("300", "301", "688")):
        lim = D("0.20")
    elif code.startswith(("8", "4")):
        lim = D("0.30")
    else:
        lim = D("0.10")
    return {"up": s2(D(p0) * (1 + lim)), "down": s2(D(p0) * (1 - lim))}


def v_k04(t, crit):
    y, b1, s1, b2 = re.search(
        r"昨日结存 (\d+) 股。今日：① 买入 (\d+) 股；② 卖出 (\d+) 股；③ 买入 (\d+) 股", t).groups()
    assert int(s1) <= int(y)
    return {"answer": str(int(y) - int(s1))}


def _path(rs):
    nav = [D(1)]
    for r in rs:
        nav.append(nav[-1] * (1 + r / 100))
    return nav


def v_k05(t, crit):
    n = int(re.search(r"按 M1→M(\d+) 顺序", t).group(1))
    body = re.search(r"顺序）：(.+?)。", t).group(1)
    rs = [D(x) for x in body.split("、")]
    assert len(rs) == n
    nav = _path(rs)
    peak_i, peak_v, best, bi, bj = 0, nav[0], D(0), 0, 0
    for j in range(1, n + 1):
        if nav[j] > peak_v:
            peak_i, peak_v = j, nav[j]
        dd = (peak_v - nav[j]) / peak_v * 100
        if dd > best:
            best, bi, bj = dd, peak_i, j
    return {"drawdown": s2(best), "peak_month": str(bi), "trough_month": str(bj)}


def v_k06(t, crit):
    n, body, rf = re.search(
        r"最近 (\d+) 个交易日的日收益率（%）：(.+?)。无风险利率 ([\d.]+)%", t).groups()
    rs = [D(x) for x in body.split("、")]
    n = int(n)
    assert len(rs) == n
    m = sum(rs) / n
    sd = (sum((x - m) ** 2 for x in rs) / (n - 1)).sqrt()
    return {"answer": s2((m * 252 - D(rf)) / (sd * D(252).sqrt()))}


def v_k07(t, crit):
    n, end, dd = re.search(
        r"运行 (\d+) 个交易日，期初净值 1.0000、期末净值 ([\d.]+)；期间\*\*最大回撤为 ([\d.]+)%\*\*",
        t).groups()
    ann = (D(end) / D(1)) ** (D(252) / int(n)) - 1
    return {"annual": s2(ann * 100), "calmar": s2(ann / (D(dd) / 100))}


def v_k08(t, crit):
    rate, start, settle, clean = re.search(
        r"票面年利率 ([\d.]+)%。起息日 (\S+)，.*?结算日为 (\S+)，当日净价 ([\d.]+) 元", t).groups()
    d0 = dt.date.fromisoformat(start)
    d1 = dt.date.fromisoformat(settle)
    assert (d1 - d0).days > 0
    ai = q2(D(100) * D(rate) / 100 * (d1 - d0).days / 365)
    return {"accrued": s2(ai), "dirty": s2(D(clean) + ai)}


def v_k09(t, crit):
    m = re.search(r"原转股价 ([\d.]+) 元(?:；期间每股派息 ([\d.]+) 元、每股送股 ([\d.]+) 股)?。"
                  r"当前正股价 ([\d.]+) 元、转债价格 ([\d.]+) 元", t)
    cp, d, a, sp, bond = m.groups()
    d, a = (D(d or 0), D(a or 0))
    cp = q2((D(cp) - d) / (1 + a)) if (d or a) else D(cp)
    conv = D(100) / cp * D(sp)
    return {"value": s2(conv), "premium": s2((D(bond) / conv - 1) * 100)}


def v_k10(t, crit):
    amt, fr, nav, hold, nav2 = re.search(
        r"申购 (\d+) 元某基金，申购费率 ([\d.]+)%，申购当日净值 ([\d.]+)。持有 (\d+) 个自然日后赎回，"
        r"赎回当日净值 ([\d.]+)", t).groups()
    sh = q2(D(amt) / (1 + D(fr) / 100) / D(nav))
    hold = int(hold)
    rr = D("0.015") if hold < 7 else (D("0.005") if hold < 30 else
                                      (D("0.001") if hold < 365 else D(0)))
    return {"shares": s2(sh), "amount": s2(sh * D(nav2) * (1 - rr))}


def v_k11(t, crit):
    cash, m1, r1, m2, r2, fin, short = re.search(
        r"现金 ([\d.]+) 元；持有 A 股票市值 ([\d.]+) 元（折算率 ([\d.]+)%）、"
        r"B 股票市值 ([\d.]+) 元（折算率 ([\d.]+)%）；融资金额 ([\d.]+) 元、融券负债市值 ([\d.]+) 元",
        t).groups()
    coll = D(cash) + q2(D(m1) * D(r1) / 100) + q2(D(m2) * D(r2) / 100)
    debt = D(fin) + D(short)
    return {"ratio": s2(coll / debt * 100), "add_cash": s2(max(D(0), debt * D("1.5") - coll))}


def v_k12(t, crit):
    s, k1, desc = re.search(
        r"标的到期价 ([\d.]+) 元、行权价 ([\d.]+) 元。交易者(.+?)。", t).groups()
    s, k1 = D(s), D(k1)
    prem = [D(x) for x in re.findall(r"权利金 ([\d.]+)", desc)]
    # ⭐ 每腿张数直接读题面里各腿的「买入/卖出 N 张」——⛔ 不从题面尾巴的「共 N 张」倒推
    qty = [int(x) for x in re.findall(r"(?:买入|卖出) (\d+) 张", desc)]
    assert len(qty) == len(prem) and qty, ("腿数/张数解析不一致", qty, prem)
    if "同时卖出" in desc:
        k2 = D(re.search(r"卖出 \d+ 张行权价 ([\d.]+)", desc).group(1))
        legs = [(max(s - k1, D(0)) - prem[0], qty[0]),
                (-(max(s - k2, D(0)) - prem[1]), qty[1])]
    elif "同时买入" in desc:                      # 跨式
        legs = [(max(s - k1, D(0)) - prem[0], qty[0]),
                ((max(k1 - s, D(0)) - prem[1]), qty[1])]
    elif "看跌期权" in desc:
        legs = [(max(k1 - s, D(0)) - prem[0], qty[0])]
    else:
        legs = [(max(s - k1, D(0)) - prem[0], qty[0])]
    # ⭐ 题面自洽：尾巴【两个数】都要校 —— 「各 N 张」与「合计 M 张」，⛔ 只校一个等于半个修复
    m_each = re.search(r"两条腿各 (\d+) 张", t)
    if m_each:
        each = int(m_each.group(1))
        assert all(q == each for _, q in legs), \
            ("题面张数自相矛盾：尾部「各 %d 张」≠ 各腿张数 %s" % (each, [q for _, q in legs]))
    tail = int(re.search(r"合计 (\d+) 张", t).group(1)) if "合计" in t \
        else int(re.search(r"，共 (\d+) 张", t).group(1))
    assert tail == sum(q for _, q in legs), ("题面张数自相矛盾：尾部 %d ≠ 各腿和 %d" % (tail, sum(q for _, q in legs)))
    pnl = sum(v * q for v, q in legs)
    return {"answer": s2(pnl * 10000)}


def v_k13(t, crit):
    slot = re.search(r"\*\*(\d\d:\d\d)\*\* 这一时刻", t).group(1)
    h, m = map(int, slot.split(":"))
    x = h * 60 + m
    if 555 <= x < 560:
        sub, can = True, True
    elif 560 <= x < 565:
        sub, can = True, False
    elif 565 <= x < 570:
        sub, can = False, False
    elif (570 <= x < 690) or (780 <= x < 897):
        sub, can = True, True
    elif 897 <= x < 900:
        sub, can = True, False
    else:
        sub, can = False, False
    return {"submit_ok": "是" if sub else "否", "cancel_ok": "是" if can else "否"}


def v_k14(t, crit):
    total, cash = re.search(r"总资产 ([\d.]+) 元，其中现金 ([\d.]+) 元", t).groups()
    px = [D(a) for a in re.findall(r"现价 ([\d.]+) 元", t)]
    hold = [int(a) for a in re.findall(r"现持股 (\d+) 股", t)]
    seg = t.split("目标权重依次为")[1].split("（合计")[0]     # ⚠ 不切掉「（合计 100%）」会多匹配一个数
    w = [D(a) / 100 for a in re.findall(r"([\d.]+)%", seg)]
    n = len(px)
    assert n == len(hold) == len(w) and n >= 3
    tgt = [(D(total) * w[k] / px[k]) // 100 * 100 for k in range(n)]
    dl = [int(tgt[k]) - hold[k] for k in range(n)]
    out = {"d%d" % (k + 1): str(dl[k]) for k in range(n)}
    out["cash_after"] = s2(D(cash) - sum(D(dl[k]) * px[k] for k in range(n)))
    return out


V = {"K01_cost": v_k01, "K02_exdiv": v_k02, "K03_limit": v_k03, "K04_t1": v_k04,
     "K05_mdd": v_k05, "K06_sharpe": v_k06, "K07_calmar": v_k07, "K08_bond": v_k08,
     "K09_convert": v_k09, "K10_fund": v_k10, "K11_margin": v_k11, "K12_option": v_k12,
     "K13_session": v_k13, "K14_rebalance": v_k14}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args()
    rows = [json.loads(l) for l in EXAM.read_text(encoding="utf-8").splitlines() if l.strip()]
    bad, err, shown = [], [], 0
    for r in rows:
        got = V[r["sub_axis"]](pre(r["input"]), r["criteria"])
        want = r["criteria"]["fields"] if r["type"] == "extract" else {"label": r["criteria"]["expect"]}
        if got != want:
            bad.append((r["id"], want, got))
        if a.show and shown < a.show and r["id"] in {b[0] for b in bad}:
            print("─" * 70, "\n", pre(r["input"]), "\n  期望", want, "\n  重算", got)
            shown += 1
    print("复核 %d 条 · 不一致 %d 条 · 解析异常 %d 条" % (len(rows), len(bad), len(err)))
    for b in bad[:10]:
        print("  ⛔ %s 期望=%s 重算=%s" % b)
    if bad:
        print("⛔ 金标与题面不一致 ⇒ v5 不可用")
        return 1
    print("✓ 14 族 × 3 场 × 12：金标可由**题面文字**独立复算，逐字相等")
    return 0


if __name__ == "__main__":
    sys.exit(main())
