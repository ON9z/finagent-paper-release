# -*- coding: utf-8 -*-
"""quote-first 的共享口径：提示渲染 / 算子执行 / 判分（训练与评测同一份代码）。

算子（输出 JSON 的 op 字段）：
  read                      直接读出所选证据行的值
  compare_max:<field>       在所选行中比较 field，答代码
  ratio:<A>,<B>             A/B（精度从题面「保留N位」读，默认 2）
  rel_change                ((1+profit_growth/100)/(1+revenue_growth/100)-1)*100
  diff                      roe - net_margin（百分点）
  abstain                   证据不足
"""
from __future__ import annotations

import json
import re

SYSTEM = (
    "你是金融证据选择器。给定问题和候选证据行（cid|表|代码|期间|字段|单位|值），"
    "选出回答所需的最小证据集，并选择一个算子。只输出 JSON："
    "{\"spans\":[cid...],\"op\":\"算子\"}，不要计算、不要解释。"
    "算子：read；compare_max:字段（比较谁更大，答代码）；ratio:A,B（A/B）；"
    "rel_change（净利率相对变化，用 profit_growth 与 revenue_growth）；"
    "diff（两字段之差，用 roe 与 net_margin）。证据不足时输出 "
    "{\"spans\":[],\"op\":\"abstain\"}。"
)


def render_cands(item: dict) -> str:
    lines = []
    for c in item["cands"]:
        lines.append(f"{c['cid']}|{c['table']}|{c['code']}|{c.get('date','')}|"
                     f"{c['field']}|{c.get('unit','')}|{c['value']}")
    return "\n".join(lines)


INSTRUCTION = (
    "你是金融证据选择器。给定问题和候选证据行，选出回答所需的最小证据集，"
    "并选择一个算子；不要计算。算子：read（直接读数）；compare_max:字段（比较谁更大，答代码）；"
    "ratio:A,B（A/B）；rel_change（用 profit_growth 与 revenue_growth）；"
    "diff（用 roe 与 net_margin）；ret20（用两行 close 算区间涨跌幅）；"
    "vol（用该股票全部 close 行算年化波动率）；pe_premium（用 pe_ttm 与 pe_ttm_median）；"
    "peg（pe_ttm ÷ profit_growth）；dupont_turn（用 roe、net_margin、debt_to_asset）。"
    "证据不足时 spans 为空、op 为 abstain。"
)


def render_user(item: dict) -> str:
    return (f"{INSTRUCTION}\n\n问题：{item['question']}\n"
            f"候选（cid|表|代码|期间|字段|单位|值）：\n{render_cands(item)}")


def precision_of(question: str) -> int:
    m = re.search(r"保留(\d)位", question or "")
    return int(m.group(1)) if m else 2


def _rows_by_field(spans, cands):
    out = {}
    for cid in spans:
        if isinstance(cid, int) or (isinstance(cid, str) and cid.isdigit()):
            cid = int(cid)
            if 0 <= cid < len(cands):
                c = cands[cid]
                out.setdefault(c["field"], []).append(c)
    return out


def compute(item: dict, spans, op: str, abstain=False):
    """返回 (ok, value)。ok=False 表示无法按该 op 计算。"""
    if abstain or op == "abstain":
        return (spans == [] or spans is None), None
    if not isinstance(spans, list):
        return False, None
    cands = item["cands"]
    byf = _rows_by_field(spans, cands)
    try:
        if op == "read":
            if len(spans) != 1:
                return False, None
            c = cands[int(spans[0])]
            return True, c["value"]
        if op.startswith("compare_max:"):
            f = op.split(":", 1)[1]
            rows = byf.get(f) or []
            if len(rows) < 2:
                return False, None
            mx = max(rows, key=lambda r: float(r["value"]))
            return True, mx["code"]
        if op.startswith("ratio:"):
            a, b = [x.strip() for x in op.split(":", 1)[1].split(",")]
            ra = (byf.get(a) or [None])[0]
            rb = (byf.get(b) or [None])[0]
            if ra is None or rb is None or float(rb["value"]) == 0:
                return False, None
            return True, round(float(ra["value"]) / float(rb["value"]), precision_of(item["question"]))
        if op == "rel_change":
            npg = (byf.get("profit_growth") or [None])[0]
            rev = (byf.get("revenue_growth") or [None])[0]
            if npg is None or rev is None:
                return False, None
            v = ((1 + float(npg["value"]) / 100) / (1 + float(rev["value"]) / 100) - 1) * 100
            return True, round(v, 2)
        if op == "diff":
            roe = (byf.get("roe") or [None])[0]
            nm = (byf.get("net_margin") or [None])[0]
            if roe is None or nm is None:
                return False, None
            return True, round(float(roe["value"]) - float(nm["value"]), 2)
        if op == "ret20":
            rows = sorted([cands[int(i)] for i in spans
                           if 0 <= int(i) < len(cands) and cands[int(i)]["field"] == "close"],
                          key=lambda r: str(r.get("date", "")))
            if len(rows) < 2:
                return False, None
            return True, round((float(rows[-1]["value"]) / float(rows[0]["value"]) - 1) * 100, 2)
        if op in ("vol", "vol20"):
            import math
            # ⭐ 2026-12-13：模型只负责「定实体」（选该股票任意一行），
            #   代码按 code 取**全部** close 行算波动率（DANA 式分工）。
            if not spans:
                return False, None
            try:
                subj = cands[int(spans[0])]["code"]
            except Exception:
                return False, None
            rows = sorted([c for c in cands
                           if c["field"] == "close" and c["code"] == subj
                           and isinstance(c.get("value"), (int, float))],
                          key=lambda r: str(r.get("date", "")))
            if len(rows) < 3:
                return False, None
            ps = [float(r["value"]) for r in rows]
            rets = [ps[i] / ps[i - 1] - 1 for i in range(1, len(ps))]
            mu = sum(rets) / len(rets)
            sd = math.sqrt(sum((x - mu) ** 2 for x in rets) / (len(rets) - 1))
            return True, round(sd * math.sqrt(252) * 100, 2)
        if op == "pe_premium":
            pe = (byf.get("pe_ttm") or [None])[0]
            med = (byf.get("pe_ttm_median") or [None])[0]
            if pe is None or med is None or float(med["value"]) == 0:
                return False, None
            return True, round((float(pe["value"]) / float(med["value"]) - 1) * 100, 2)
        if op == "peg":
            pe = (byf.get("pe_ttm") or [None])[0]
            npg = (byf.get("profit_growth") or [None])[0]
            if pe is None or npg is None or float(npg["value"]) == 0:
                return False, None
            return True, round(float(pe["value"]) / float(npg["value"]), 2)
        if op == "dupont_turn":
            roe = (byf.get("roe") or [None])[0]
            nm = (byf.get("net_margin") or [None])[0]
            dta = (byf.get("debt_to_asset") or [None])[0]
            if roe is None or nm is None or dta is None or float(nm["value"]) == 0:
                return False, None
            return True, round((float(roe["value"]) / float(nm["value"]))
                               * (1 - float(dta["value"]) / 100), 2)
    except Exception:
        return False, None
    return False, None


def match_value(pred, gold) -> tuple[bool, bool]:
    """(ok 0.5%, ok_strict)。字符串金标用子串。"""
    if pred is None or gold is None:
        return False, False
    if isinstance(gold, str):
        hit = str(gold) in str(pred)
        return hit, hit
    try:
        g = float(gold)
        p = float(pred)
    except Exception:
        return False, False
    return (abs(p - g) <= max(0.005, 0.005 * abs(g)),
            abs(p - g) <= max(5e-3, 5e-4 * abs(g)))


def parse_json_out(text: str):
    """从模型输出里取第一个 JSON 对象（容忍前后杂字）。"""
    if not text:
        return None
    m = re.search(r"\{.*?\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


INSTRUCTION_V4 = (
    "你是金融算子路由器。读问题，只输出 JSON：{\"subject\":\"<6位股票代码>\",\"op\":\"<算子\"}。"
    "subject 必须从问题中照抄；op 取：read:字段（读数）/ compare_max:字段（比较两代码谁大，答代码）/ "
    "ratio:A,B（A/B）/ rel_change / diff / ret20 / vol / pe_premium / peg / dupont_turn / "
    "rv_ratio / prem_peg / ret_minus_vol / ret_diff；证据不足时 subject 为空、op 为 abstain。不要计算。"
)


def render_user_v4(item: dict) -> str:
    return (f"{INSTRUCTION_V4}\n\n问题：{item['question']}\n"
            f"候选（cid|表|代码|期间|字段|单位|值）：\n{render_cands(item)}")


def compute_subject(item: dict, subject, op: str):
    """按股票代码取全窗/全字段，再用算子计算。返回 (ok, value)。"""
    if op in ("rv_ratio", "prem_peg", "ret_minus_vol", "ret_diff"):
        return compute_subject_v7(item, subject, op)
    # ---- 30 面算子（code schema by subject）----
    import re as _re
    q = item.get("question", "")
    mprec = _re.search(r"保留\s*(\d)\s*位", q)
    prec = int(mprec.group(1)) if mprec else 2
    mdate = _re.search(r"(\d{4}-\d{2}-\d{2})", q)
    qdate = mdate.group(1) if mdate else None
    def _subj_rows(field):
        rs = [c for c in item["cands"] if str(c.get("code")) == subject and c.get("field") == field]
        if qdate and field in ("close", "pe_ttm", "pb"):
            pick = [c for c in rs if str(c.get("date", "")) == qdate]
            if pick:
                return pick
        return rs
    if op.startswith("read:"):
        f = op.split(":", 1)[1]
        r = _subj_rows(f)
        return (True, r[0]["value"]) if r else (False, None)
    if op.startswith("compare_max:"):
        f = op.split(":", 1)[1]
        codes = [c for c in _re.findall(r"\b(\d{6})\b", q)]
        rows = [c for c in item["cands"] if c.get("field") == f and str(c.get("code")) in codes]
        if len({str(c["code"]) for c in rows}) < 2:
            return False, None
        mx = max(rows, key=lambda c: float(c["value"]))
        return True, str(mx["code"])
    if op.startswith("ratio:"):
        a, b = [x.strip() for x in op.split(":", 1)[1].split(",")]
        ra = _subj_rows(a); rb = _subj_rows(b)
        if not ra or not rb or float(rb[0]["value"]) == 0:
            return False, None
        return True, round(float(ra[0]["value"]) / float(rb[0]["value"]), prec)
    if op == "rel_change":
        g = _subj_rows("profit_growth"); r = _subj_rows("revenue_growth")
        if not g or not r:
            return False, None
        return True, round(((1 + float(g[0]["value"]) / 100) / (1 + float(r[0]["value"]) / 100) - 1) * 100, 2)
    if op == "diff":
        a = _subj_rows("roe"); b = _subj_rows("net_margin")
        if not a or not b:
            return False, None
        return True, round(float(a[0]["value"]) - float(b[0]["value"]), 2)
    subject = str(subject or "").strip()
    if not subject:
        return False, None
    rows = [c for c in item["cands"] if str(c.get("code")) == subject]
    if not rows:
        return False, None
    import math
    try:
        if op == "ret20":
            cs = sorted([c for c in rows if c["field"] == "close"], key=lambda r: str(r.get("date", "")))
            if len(cs) < 2:
                return False, None
            return True, round((float(cs[-1]["value"]) / float(cs[0]["value"]) - 1) * 100, 2)
        if op == "vol":
            cs = sorted([c for c in rows if c["field"] == "close"], key=lambda r: str(r.get("date", "")))
            if len(cs) < 3:
                return False, None
            ps = [float(r["value"]) for r in cs]
            rets = [ps[i] / ps[i - 1] - 1 for i in range(1, len(ps))]
            mu = sum(rets) / len(rets)
            sd = math.sqrt(sum((x - mu) ** 2 for x in rets) / (len(rets) - 1))
            return True, round(sd * math.sqrt(252) * 100, 2)
        if op == "pe_premium":
            import re as _re
            pe = next((c["value"] for c in rows if c["field"] == "pe_ttm"), None)
            m = _re.search(r"所属行业（(.+?)）", item.get("question", ""))
            ind = m.group(1) if m else None
            medrow = next((c for c in item["cands"] if c["field"] == "pe_ttm_median"
                           and (ind is None or c.get("code") == ind)), None)
            if medrow is None:
                medrow = next((c for c in item["cands"] if c["field"] == "pe_ttm_median"), None)
            med = None if medrow is None else medrow["value"]
            if pe is None or med in (None, 0):
                return False, None
            return True, round((float(pe) / float(med) - 1) * 100, 2)
        if op == "peg":
            pe = next((c["value"] for c in rows if c["field"] == "pe_ttm"), None)
            g = next((c["value"] for c in rows if c["field"] == "profit_growth"), None)
            if pe is None or g in (None, 0):
                return False, None
            return True, round(float(pe) / float(g), 2)
        if op == "dupont_turn":
            roe = next((c["value"] for c in rows if c["field"] == "roe"), None)
            nm = next((c["value"] for c in rows if c["field"] == "net_margin"), None)
            dta = next((c["value"] for c in rows if c["field"] == "debt_to_asset"), None)
            if None in (roe, nm, dta) or float(nm) == 0:
                return False, None
            return True, round((float(roe) / float(nm)) * (1 - float(dta) / 100), 2)
    except Exception:
        return False, None
    return False, None


def _closes(item, code):
    seen = {}
    for c in item["cands"]:
        if c["field"] == "close" and str(c["code"]) == str(code):
            seen[str(c.get("date", ""))] = c          # 同 (code,date) 去重
    return sorted(seen.values(), key=lambda r: str(r.get("date", "")))


def _vol_of(rows):
    import math
    ps = [float(r["value"]) for r in rows]
    if len(ps) < 3: return None
    rets = [ps[i] / ps[i - 1] - 1 for i in range(1, len(ps))]
    mu = sum(rets) / len(rets)
    sd = math.sqrt(sum((x - mu) ** 2 for x in rets) / (len(rets) - 1))
    return sd * math.sqrt(252) * 100


def compute_subject_v7(item, subject, op):
    """复合算子：rv_ratio / prem_peg / ret_minus_vol / ret_diff（全精度内部，最后按题面位数）。"""
    import re
    subject = str(subject or "").strip()
    rows = _closes(item, subject)
    if not rows and op != "prem_peg":
        return False, None
    try:
        if op in ("rv_ratio", "ret_minus_vol"):
            if len(rows) < 3: return False, None
            ret = (float(rows[-1]["value"]) / float(rows[0]["value"]) - 1) * 100
            vol = _vol_of(rows[-20:])   # 最近 20 根（与题面一致）
            if vol in (None, 0): return False, None
            return True, (round(ret / vol, 2) if op == "rv_ratio" else round(ret - vol, 2))
        if op == "prem_peg":
            pe = next((c["value"] for c in item["cands"] if c["field"] == "pe_ttm"
                       and str(c["code"]) == subject), None)
            m = re.search(r"所属行业（(.+?)）", item.get("question", ""))
            ind = m.group(1) if m else None
            med = next((c["value"] for c in item["cands"] if c["field"] == "pe_ttm_median"
                        and (ind is None or c.get("code") == ind)), None)
            g = next((c["value"] for c in item["cands"] if c["field"] == "profit_growth"
                      and str(c["code"]) == subject), None)
            if None in (pe, med, g) or float(g) == 0 or float(med) == 0: return False, None
            prem = (float(pe) / float(med) - 1) * 100
            return True, round(prem / (float(pe) / float(g)), 4)
        if op == "ret_diff":
            codes = re.findall(r"\b(\d{6})\b", item.get("question", ""))
            other = next((c for c in codes if c != subject), None)
            if other is None: return False, None
            a = _closes(item, subject); b = _closes(item, other)
            if len(a) < 2 or len(b) < 2: return False, None
            ra = (float(a[-1]["value"]) / float(a[0]["value"]) - 1) * 100
            rb = (float(b[-1]["value"]) / float(b[0]["value"]) - 1) * 100
            return True, round(ra - rb, 2)
    except Exception:
        return False, None
    return False, None
