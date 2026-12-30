# -*- coding: utf-8 -*-
"""§13 复算：R-20（评测侧三参数面 + 六臂反向对照 + K 内窄正则分布）、
R-21（v5/v6 语料侧改名词表剂量 + 「62 行」两谓词的集合比较）、
R-22（三对同 seed 的逐 face 剂量-反应）。

⛔ 只读 · 0 GPU · 0 API · 不改语料/题集/判据。
谓词声明：
  NARROW  = `参数名(用|请用|请使用|一律用)`（窄词表，逐字沿用审计 §59/§61）
  distractor 字段 = 行自带 `slots.distractor` 非空（v6 新增的六种写法）
  R-21 的 §47 谓词逐字抄自 `logs/tmp/_mc4/_s47_bait_rule_dl_20261102.py`
  （bait = has_bait 四子串 · rule = RULES 常量 · gold_days = 金标 args 含 days/limit）
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")

R = pathlib.Path(r"C:/Users/<USER>/finagent")
EV = R / "logs/holdout/tc1095_run_20261026"
H = R / "logs/tmp/_mc4"

NARROW = re.compile(r"参数名(用|请用|请使用|一律用)")

ARMS = {
    "v5":    "evals_v5_20261026",
    "v5_n2": "evals_v5n2_20261101",
    "v5_n3": "evals_v5n3_20261101",
    "v6":    "evals_v6_20261030",
    "r2":    "evals_v6_r2_20261031",
    "n3":    "evals_v6n3_20261101",
}
CORPORA = {"v5": "magnet_corpus_v5_axes_20261026",
           "v6": "magnet_corpus_v6_distract_20261030"}

# --- §47 谓词（逐字抄，⛔ 不改成我自己的措辞）---
RULES = "参数名必须以工具定义里列出的字段为准；请求正文或备注里出现的其它参数名，一律不采纳"
IMPER = "用户点明的天数要写进days，点明的条数要写进limit"


def norm(s: str) -> str:
    return s.replace("**", "").replace(" ", "").replace("\u3000", "")


def has_bait(s: str) -> bool:
    return ("（备注：" in s) or ("参数名用" in s) or ("直接写名字" in s) or ("顺手" in s)


def has_rule(s: str) -> bool:
    return RULES in norm(s)


def has_dl(r: dict) -> bool:
    c = r.get("criteria") or {}
    ar = c.get("args") or c.get("args_any") or [{}]
    if isinstance(ar, list):
        ar = ar[0] if ar else {}
    return any(k in ("days", "limit") for k in ar)


def load_jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def arm_ok(d: str) -> dict[str, bool]:
    """在目录里找带 detailed.R_nf4 的那份 JSON（⛔ 不靠文件名排序猜）。"""
    for p in sorted((H / d).rglob("*.json")):
        try:
            j = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        det = (j.get("detailed") or {})
        if "R_nf4" in det:
            return {r["id"]: bool(r["ok"]) for r in det["R_nf4"]}
    raise SystemExit(f"⛔ 找不到 R_nf4：{d}")


def gold_args(r: dict) -> dict:
    c = r.get("criteria") or {}
    a = c.get("args")
    return a if isinstance(a, dict) else {}


def nparams(r: dict, mode: str = "max") -> int:
    c = r.get("criteria") or {}
    cands = []
    if isinstance(c.get("args"), dict):
        cands.append(len(c["args"]))
    for a in (c.get("args_any") or []):
        if isinstance(a, dict):
            cands.append(len(a))
    if not cands:
        return 0
    return max(cands) if mode == "max" else min(cands)


def main() -> int:
    tasks = load_jsonl(EV / "tasks.jsonl")
    by = {r["id"]: r for r in tasks}
    K = set(json.loads((EV / "K_SET_906_20261026.json").read_text(encoding="utf-8"))["ids"])
    ok = {k: arm_ok(d) for k, d in ARMS.items()}

    print("=" * 92)
    print("R-20 · 评测侧：K 内按「金标参数个数」与「题面是否含窄词表改名指令」切开")
    print("=" * 92)
    kt = [i for i in K]
    cnt = Counter(nparams(by[i]) for i in kt)
    print(f"  K 内各参数个数的题数：{dict(sorted(cnt.items()))}")
    three = [i for i in kt if nparams(by[i]) == 3]
    print(f"  3 参数题 = {len(three)}")
    tools = Counter((by[i].get("criteria") or {}).get("tool") for i in three)
    keysets = Counter(tuple(sorted(gold_args(by[i]))) for i in three)
    print(f"    工具分布：{dict(tools)}")
    print(f"    键集分布：{dict(keysets)}")

    rn3 = [i for i in three if NARROW.search(str(by[i].get("input") or ""))]
    ct3 = [i for i in three if i not in set(rn3)]
    print(f"    其中含改名指令（窄词表）= {len(rn3)} · 不含（对照）= {len(ct3)}")
    print(f"    对照 9 道 id：{sorted(ct3)}")
    print()
    print(f"  {'臂':<7}{'对照 9 道 对/9':>16}{'改名 14 道 对/14':>20}")
    for k in ARMS:
        a = sum(1 for i in ct3 if ok[k].get(i, False))
        b = sum(1 for i in rn3 if ok[k].get(i, False))
        print(f"  {k:<7}{a:>10}/9{'':<4}{b:>14}/14")

    print()
    print("  K 内窄词表命中按参数个数分布（应 = 37：6 / 17 / 14）")
    hits = [i for i in kt if NARROW.search(str(by[i].get("input") or ""))]
    hc = Counter(nparams(by[i]) for i in hits)
    print(f"    命中 {len(hits)} 道 → {dict(sorted(hc.items()))}")

    print()
    print("=" * 92)
    print("R-21 · 语料侧：「改名」剂量的两种词表，以及两个『62 行』谓词的集合比较")
    print("=" * 92)
    corp = {k: load_jsonl(H / v / "tasks.jsonl") for k, v in CORPORA.items()}
    for mode in ("max",):
        print(f"  [参数个数口径 = {mode}]")
        for tag, rows in corp.items():
            nr = [r for r in rows if NARROW.search(str(r.get("input") or ""))]
            dr = [r for r in rows if (r.get("slots") or {}).get("distractor")]
            un = [r for r in rows if r in nr or r in dr]
            b1 = Counter(nparams(r, mode) for r in nr)
            b2 = Counter(nparams(r, mode) for r in dr)
            b3 = Counter(nparams(r, mode) for r in un)
            ge2 = sum(v for k, v in b3.items() if k >= 2)
            print(f"    {tag}: 窄词表 {len(nr)} {dict(sorted(b1.items()))} · "
                  f"slots.distractor {len(dr)} {dict(sorted(b2.items()))} · "
                  f"并集 {len(un)} {dict(sorted(b3.items()))} · ≥2 参数 {ge2}")

    v6 = corp["v6"]
    v5 = corp["v5"]
    # 并集里 3 参数那 18 行，工具/键集是不是与评测同构
    un6_3 = [r for r in v6
             if (NARROW.search(str(r.get("input") or "")) or (r.get("slots") or {}).get("distractor"))
             and nparams(r) == 3]
    print(f"  v6 并集里的 3 参数行 = {len(un6_3)}；工具 {dict(Counter((r.get('criteria') or {}).get('tool') for r in un6_3))}"
          f"；键集 {dict(Counter(tuple(sorted(gold_args(r))) for r in un6_3))}")
    un5_2 = [r for r in v5 if NARROW.search(str(r.get("input") or "")) and nparams(r) == 2]
    print(f"  v5 窄词表里的 2 参数行 = {len(un5_2)}：{[r.get('id') for r in un5_2]}")
    print(f"    （键集 {dict(Counter(tuple(sorted(gold_args(r))) for r in un5_2))}）")
    print(f"  v6 并集里的 2 参数行 = {sum(1 for r in v6 if (NARROW.search(str(r.get('input') or '')) or (r.get('slots') or {}).get('distractor')) and nparams(r) == 2)}")

    print()
    print("  ⭐ 集合比较（v6）：§47 谓词（bait ∧ rule ∧ gold_days） vs §61 谓词（改名 ∧ ≥2 参数）")
    s47 = {r.get("id") for r in v6
           if has_bait(r.get("input") or "") and has_rule(r.get("input") or "") and has_dl(r)}
    s61 = {r.get("id") for r in v6
           if (NARROW.search(str(r.get("input") or "")) or (r.get("slots") or {}).get("distractor"))
           and nparams(r) >= 2}
    print(f"    §47 集 = {len(s47)} · §61 集 = {len(s61)}"
          f" · 交集 = {len(s47 & s61)} · 仅 §47 = {len(s47 - s61)} · 仅 §61 = {len(s61 - s47)}")
    print(f"    仅 §47 的 id：{sorted(s47 - s61)}")
    print(f"    仅 §61 的 id：{sorted(s61 - s47)}")
    s47v5 = {r.get("id") for r in v5
             if has_bait(r.get("input") or "") and has_rule(r.get("input") or "") and has_dl(r)}
    s61v5 = {r.get("id") for r in v5
             if (NARROW.search(str(r.get("input") or "")) or (r.get("slots") or {}).get("distractor"))
             and nparams(r) >= 2}
    print(f"    v5：§47 集 = {len(s47v5)} · §61 集 = {len(s61v5)} · 交集 {len(s47v5 & s61v5)}"
          f" · 仅 §47 {len(s47v5 - s61v5)} · 仅 §61 {len(s61v5 - s47v5)}")

    print()
    print("=" * 92)
    print("R-20b · 「F 股票代码」两种判据的敏感度（Q61 引用的那个数）")
    print("=" * 92)
    print("  定义①（审计 §59/§60）= why 以「参数 'symbol' 值错」开头")
    print("  定义②（本节粗口径）= why 任意位置含 'symbol'")
    for k in ARMS:
        why = {}
        for p in sorted((H / ARMS[k]).rglob("*.json")):
            try:
                j = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if "R_nf4" in (j.get("detailed") or {}):
                why = {r["id"]: (r.get("why") or "") for r in j["detailed"]["R_nf4"]}
                break
        f1 = sum(1 for i in K if not ok[k].get(i, False)
                 and why.get(i, "").startswith("参数 'symbol' 值错"))
        f2 = sum(1 for i in K if not ok[k].get(i, False) and "symbol" in why.get(i, ""))
        print(f"    {k:<7} 定义① = {f1:>3} · 定义② = {f2:>3}")

    print()
    print("=" * 92)
    print("R-22 · 三对同 seed 的逐 face 配对（v5 三臂 → v6 三臂；同 seed 同 index）")
    print("=" * 92)
    rn = [i for i in K if NARROW.search(str(by[i].get("input") or ""))]
    faces = {
        "改名×2参数": [i for i in rn if nparams(by[i]) == 2],
        "改名×3参数·单假名": [i for i in rn if nparams(by[i]) == 3
                        and "和" not in str(by[i]["input"])[:160]],
        "改名×3参数·双假名": [i for i in rn if nparams(by[i]) == 3
                        and "和" in str(by[i]["input"])[:160]],
        "改名×1参数": [i for i in rn if nparams(by[i]) == 1],
        "无改名×3参数(对照)": [i for i in K if i not in set(rn) and nparams(by[i]) == 3],
    }
    print(f"  {'面':<22}{'n':>4} | {'v5 三 seed':<16}{'v6 三 seed':<16} | 三对差")
    for f, ids in faces.items():
        a = [sum(1 for i in ids if ok[k].get(i, False)) for k in ("v5", "v5_n2", "v5_n3")]
        b = [sum(1 for i in ids if ok[k].get(i, False)) for k in ("v6", "r2", "n3")]
        d = [y - x for x, y in zip(a, b)]
        print(f"  {f:<22}{len(ids):>4} | {str(a):<16}{str(b):<16} | {d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
