# -*- coding: utf-8 -*-
"""(乙)-b 结构化蓝图轨迹语料生成器 —— round-68 Q7 裁：(b) 取代 (a)。

⭐ 与 (a) 的区别：
   (a) = 散文短句（≤14 汉字「为什么」）—— 已被 round-68 降为【零成本负对照】。
   (b) = **结构化蓝图** = 按 `;` 分隔的决策步（`门:|t|<1?⇒…; 符:te⇒…; 结:…`），
        让权重自己学会【两步规则】(门 → 符号)。对应 round-68 Q1 裁「训练侧结构化推理轨迹」。

⭐ 契约（已实测 · 见 docs/audit-20261013/mc4-yi-trace-contract-feasibility-20261013.md）：
   `evals/run.py` 四类冻结 scorer 只读各自必填键，**顶层多余键被忽略** ⇒ 顶层 `_trace` 契约安全。
   零改训练器：`mc4_qlora_train.py:encode()` 只做 `json.dumps(row["answer"])`。
⚠ 轨迹内容 **⛔ 不得含花括号/换行**（解析器取首花括号）· **短**（eval `MAX_NEW=256` 会截断）。
⛔ 不打印凭据 · ⛔ 不写生产库 · ⛔ 不碰冻结件 · ⛔ 全离线（⛔ 不调老师）。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = ROOT / "logs" / "tmp" / "_mc4" / "distill_v2_corpus_mix71"
OUT = ROOT / "logs" / "tmp" / "_mc4" / "distill_v2_corpus_yi_b"

TRACE = "_trace"   # ⚠ 轨迹字段名 ⛔ 不得与任何 y_hard 的【作答字段】同名（census 871：作答字段含 reason×1）

# —— 规则解析正则（与 _diag_binding_check.py 同源规则）——
TSIGN_RE = re.compile(r"te_ex\s*=\s*([-+]?[\d.]+)\s*[，、,]\s*t\s*=\s*([-+]?[\d.]+)")
MA_RE = re.compile(r"在\s*60\s*日线(上|下)方，两线斜率分别为\s*([-+]?[\d.]+)\s*与\s*([-+]?[\d.]+)")
ACT_RE = re.compile(r"原持仓\s*([-+]?\d+)\s*股.*?收盘持仓\s*([-+]?\d+)\s*股")
MAXLEN = 64   # 蓝图字符上限（短 ⇒ 预算安全）


def _g(x: float) -> str:
    """紧凑数字（去多余 .0）。"""
    return f"{x:g}"


def _bp_tsign(inp: str):
    """cl_tsign 真规则：|t|<1 ⇒ 中性；否则 sign(te_ex) ⇒ 看多/看空（两步 · 门先行）。"""
    m = TSIGN_RE.search(inp)
    if not m:
        return None
    te, tv = float(m.group(1)), float(m.group(2))
    if abs(tv) < 1:                                   # 第 1 步：门命中 ⇒ 短路，⛔ 不看符号
        return f"门:|t|={_g(tv)}<1⇒中性; 结:中性"
    sgn = "看多" if te > 0 else "看空"                 # 第 2 步：门未中 ⇒ 看符号
    op = ">0" if te > 0 else "<0"
    return f"门:|t|={_g(tv)}≥1⇒过门; 符:te={_g(te)}{op}⇒{sgn}; 结:{sgn}"


def _bp_ma(inp: str, expect: str):
    """cl_ma 真规则：上+两斜率皆正⇒上升；下+两斜率皆负⇒下降；其余⇒震荡。"""
    m = MA_RE.search(inp)
    if not m:
        return None
    pos, s1, s2 = m.group(1), float(m.group(2)), float(m.group(3))
    both_pos = s1 > 0 and s2 > 0
    both_neg = s1 < 0 and s2 < 0
    return f"位:60日线{pos}方; 斜:{_g(s1)},{_g(s2)}; 结:{expect}"


def _bp_action(inp: str, expect: str):
    """cl_action：原持仓 0 ⇒ 开仓；收盘 0 ⇒ 清仓；收盘>原 ⇒ 加仓；否则 ⇒ 减仓。"""
    m = ACT_RE.search(inp)
    if not m:
        return None
    old, new = int(m.group(1)), int(m.group(2))
    lab = ("开仓" if old == 0 else "清仓" if new == 0 else "加仓" if new > old else "减仓")
    flag = "" if lab == expect else f"⚠期望{expect}"   # 双向夹逼：我算的标签 == gold？
    return f"据:原持仓{old}→收盘{new}⇒{lab}{flag}; 结:{lab}"


def _blueprint(t: dict, y: dict) -> str:
    ty, c, sk = t["type"], t.get("criteria", {}), t.get("skeleton_id")
    inp, exp = t.get("input", ""), c.get("expect", "")
    if sk == "sk2_cl_tsign":
        s = _bp_tsign(inp)
        if s:
            return s
    if sk == "sk2_cl_ma":
        s = _bp_ma(inp, exp)
        if s:
            return s
    if sk == "sk2_cl_action":
        s = _bp_action(inp, exp)
        if s:
            return s
    # —— 语义类（无确定规则 ⇒ 给「域 → 判」两步，⛔ 不假装有规则）——
    if ty == "tool_call":
        if c.get("no_tool"):
            return "意:无需外部数据; 结:不调用工具"
        tool = c.get("tool") or "?"
        ak = ",".join(sorted((c.get("args") or {}).keys()))
        return f"意:题干意图; 工:{tool}" + (f"; 参:{ak}" if ak else "; 参:无")
    if ty == "classify":
        labels = "/".join(c.get("labels", [])[:4])
        return f"域:{labels}; 析:题干线索; 判:{exp}"
    if ty == "extract":
        fk = ",".join(list((c.get("fields") or {}).keys())[:4])
        return f"抽:题面字段; 键:{fk}"
    if ty == "format":
        fk = ",".join(list((c.get("schema") or {}).keys())[:4])
        return f"据:schema; 键:{fk}"
    return "依:题干; 结:按契约作答"


def _clean(s: str) -> str:
    s = re.sub(r"[{}]", "", str(s or "")).replace("\n", " ").replace("\r", " ").strip()
    return s[:MAXLEN]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(BASE))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()

    bdir, odir = pathlib.Path(a.base), pathlib.Path(a.out)
    tasks = [json.loads(l) for l in (bdir / "tasks.jsonl").read_text(encoding="utf-8").splitlines()]
    ymap = {y["id"]: y["y_hard"] for y in
            (json.loads(l) for l in (bdir / "y_hard.jsonl").read_text(encoding="utf-8").splitlines())}
    print(f"tasks={len(tasks)} y={len(ymap)} base={bdir}")

    bp = {t["id"]: _clean(_blueprint(t, ymap[t["id"]])) for t in tasks}

    # —— 自证（离线）——
    bad_brace = [i for i, s in bp.items() if "{" in s or "}" in s]
    bad_nl = [i for i, s in bp.items() if "\n" in s or "\r" in s]
    empty = [i for i, s in bp.items() if not s]
    over = [i for i, s in bp.items() if len(s) > MAXLEN]
    # 规则族覆盖：应有非空蓝图
    fam = {}
    for t in tasks:
        if t.get("skeleton_id") in ("sk2_cl_tsign", "sk2_cl_ma", "sk2_cl_action"):
            fam.setdefault(t["skeleton_id"], 0)
            fam[t["skeleton_id"]] += 1
    print(f"  花括号条数={len(bad_brace)}(须0) 含换行={len(bad_nl)}(须0) 空={len(empty)}(须0) 超{MAXLEN}字={len(over)}(须0)")
    print(f"  规则族条数={fam}")
    for sk in ("sk2_cl_tsign", "sk2_cl_ma", "sk2_cl_action"):
        ex = next((t["id"] for t in tasks if t.get("skeleton_id") == sk), None)
        if ex:
            print(f"    [{sk}] {ex} → {bp[ex]}")

    if bad_brace or bad_nl or empty or over:
        print("⛔ 自证不过 ⇒ 不落盘")
        return 2

    odir.mkdir(parents=True, exist_ok=True)
    (odir / "tasks.jsonl").write_text((bdir / "tasks.jsonl").read_text(encoding="utf-8"),
                                      encoding="utf-8", newline="\n")
    (odir / "train_prompts.jsonl").write_text((bdir / "train_prompts.jsonl").read_text(encoding="utf-8"),
                                              encoding="utf-8", newline="\n")
    with open(odir / "y_hard.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for t in tasks:
            y = dict(ymap[t["id"]])
            assert TRACE not in y, (t["id"], "trace key collides")
            y[TRACE] = bp[t["id"]]
            f.write(json.dumps({"id": t["id"], "y_hard": y}, ensure_ascii=False) + "\n")

    # —— scorer 形状自证（⛔ 只读 evals/run.py）——
    sys.path.insert(0, str(ROOT / "evals"))
    from run import parse_json_reply  # noqa: E402
    n_parse = sum(1 for t in tasks
                  if parse_json_reply(json.dumps({**ymap[t["id"]], TRACE: bp[t["id"]]}, ensure_ascii=False)) is not None)
    print(f"out={odir}\n  抽样 json.dumps→parse_json_reply 成功 = {n_parse}/{len(tasks)}")
    return 0 if n_parse == len(tasks) else 3


if __name__ == "__main__":
    raise SystemExit(main())
