# -*- coding: utf-8 -*-
"""判决台账：**逐题**记「泄漏没有 / 判不判得了」，⛔ 不给一个汇总分。

## 为什么要有这一件（2026-10-23 顾问 Q3 的落地）
一晚的教训反复是同一个形状：把「**没量到**」写成「**没有**」。
两道具体的口子：
  ① 尺子上的题可能**逐字出现在训练语料里**（v5 × AN 实测 10 题）—— 逐字泄漏的题**不能进主判决**；
  ② 两臂**都对/都错**的题对判决没有任何信息（`n_d = b + c` 才是分母），
     而 `n_d` 小的判决会被读成「无差」。
⇒ 本件把这两件事做成**逐题字段**，判决侧只许读 `estimable=1` 的行。

## 判据（⛔ 不是我的发明，是 2026-10-23 顾问 Q1 给的判决式）
```
b = #{老师错 & 学生对}   c = #{老师对 & 学生错}   n_d = b + c
单侧精确 McNemar  p = Σ_{k=b}^{n_d} C(n_d,k) · 0.5^{n_d}
```
- `n_d ≥ 5` 且 `p ≤ 0.05` 且 `b > c` ⇒ `STUDENT_WINS`
- `n_d ≥ 5` 且 `p > 0.05`      ⇒ `NO_DETECT`
- `n_d < 5`                    ⇒ `UNDECIDABLE`   ⛔ 不许写「无差」

## 它不做什么
⛔ 不改尺 / 语料 / adapter；⛔ 不判「该不该重跑」；⛔ 不挑口径 ——
每行都带 `caliber` 字段（`ok` / `ok3` / `ok4` …），**读数用的是哪一列会写在行里**。

用法：
  python -X utf8 scripts/_decision_ledger.py --selftest
  python -X utf8 scripts/_decision_ledger.py \
      --ruler logs/tmp/_mc4/hard_ruler_v5 --corpus logs/tmp/_mc4/alias_ladder_corpus/AN \
      --arm "teacher=logs/tmp/_mc4/_teacher_live_20261023_v5_b1024.json" \
      --pair teacher vs_arm --out logs/tmp/_mc4/_ledger_v5.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _sibling(name, file):
    """复用 `_ruler_leak_census.py` 的解析（准则 32：同一件事只有一份实现）。"""
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


_census = _sibling("_census_dl", "_ruler_leak_census.py")


# ────────────────────────── 读臂（⛔ 判不了就说判不了） ──────────────────────────
def load_arm(path: pathlib.Path, field: str | None = None) -> tuple[dict, dict, str, str]:
    """→ ({id: bool}, {id: 该题通过票数}, caliber_field, note)。⛔ 猜格式。

    支持已知的三种产物形状；都认不出 ⇒ 返回空 dict + `UNKNOWN…`，调用方必须当**判不了**处理。
    `field` 由 `name=path#ok3` 指定；⛔ 不指定时按 `ok4 > ok3 > ok` 取，
    ⚠ 因为同一份产物里 `ok3`(宽) 与 `ok4`(严) 是**两个口径**，混用会把口径差读成臂差。
    """
    empty = ({}, {}, "-")
    if not path.exists():
        return (*empty, "UNKNOWN: 文件不存在")
    # ⚠ 解析失败必须走 UNKNOWN，⛔ 不许抛 —— 抛栈会让「路径打错了」看起来像工具坏了，
    #    而本件的契约是「判不了就说判不了」（实测：传一个 CSV 进来直接 JSONDecodeError 崩掉）。
    try:
        j = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        return (*empty, "UNKNOWN: 读不出 JSON（%s: %s）" % (type(e).__name__, str(e)[:60]))
    if field is not None and field not in ("ok", "ok3", "ok4"):
        return (*empty, "UNKNOWN: --arm 指定的口径 %r 不在已知口径表里" % field)

    def pick(row):
        if field is not None:
            return (field, bool(row[field])) if field in row else (None, None)
        for k in ("ok4", "ok3", "ok"):
            if k in row:
                return k, bool(row[k])
        return None, None

    if isinstance(j, dict) and isinstance(j.get("rows"), list):
        kind, raws = "rows", [r for r in j["rows"] if isinstance(r, dict)]
    elif isinstance(j, dict) and isinstance(j.get("recs"), list):
        kind, raws = "recs", [r for r in j["recs"] if isinstance(r, dict)]
    elif isinstance(j, dict) and isinstance(j.get("items"), dict):
        kind = "items"
        raws = [dict(r, id=r.get("id", i)) for i, r in j["items"].items() if isinstance(r, dict)]
    elif isinstance(j, dict) and isinstance(j.get("items"), list):
        kind, raws = "items[]", [r for r in j["items"] if isinstance(r, dict)]
    elif isinstance(j, dict) and isinstance(j.get("tasks"), dict) and isinstance(j["tasks"].get("items"), list):
        # 网页抓取件（`_derived_web_*`）把结果嵌在 `tasks.items[]` 里；⛔ 不做无边的递归搜索 ——
        # 那会把「随便找到的第一批带 id 的行」当成这个臂的读数
        kind, raws = "tasks.items[]", [r for r in j["tasks"]["items"] if isinstance(r, dict)]
    elif isinstance(j, dict) and isinstance(j.get("detailed"), dict):
        return (*empty, "UNKNOWN: detailed 多臂件 ⇒ 本件不按臂拆分（未实现）")
    else:
        return (*empty, "UNKNOWN: 认不出产物形状（键=%s）" % list(j)[:8])

    out, votes, cal = {}, {}, None
    for r in raws:
        if "id" not in r:
            continue
        k, v = pick(r)
        if k is None:
            continue
        cal = cal or k
        out[r["id"]] = v
        # ⚠ 票数列在仓里有**两种命名**：`votes_ok3`（teacher_live 件）与 `ok_votes`（teacher 件）
        #    ⇒ 两个都认；⛔ 只认一个会把「没读到票数」静默读成「没有票数」
        for vk in ("votes_" + k, k + "_votes"):
            if isinstance(r.get(vk), list):
                votes[r["id"]] = sum(1 for x in r[vk] if x)
                break
    if not out:
        return (*empty, "UNKNOWN: %s 件里 0 行带可用口径（键=%s）" % (kind, list(j)[:8]))
    return out, votes, cal, kind


# ────────────────────────── 统计 ──────────────────────────
def binom_one_sided(b: int, n: int) -> float:
    """P(X ≥ b | n, 0.5)。⚠ 是这一条单一实现，判决与自测都走它。"""
    if n <= 0:
        return 1.0
    return sum(math.comb(n, k) for k in range(b, n + 1)) / (2.0 ** n)


def mcnemar(b: int, c: int) -> dict:
    """精确 McNemar。⚠ 同时给**单侧**与**双侧** —— ⛔ 只给一个会逼下游自己乘 2（两套实现）。

    单侧 `p` = P(X ≥ b | n=b+c, 0.5)（学生赢的方向）。
    双侧 `p_two` = min(1, 2·单侧) —— 与 `docs/analysis-arm-prereg-20261022.md` §4 用的口径同名。
    ⚠ 判决用哪一侧必须由**预注册**决定，⛔ 不许读完数再挑（事后挑口径 = 造开关）。
    """
    n = b + c
    p = binom_one_sided(b, n)
    p_two = min(1.0, 2.0 * p)
    if n < 5:
        verdict = "UNDECIDABLE"
    elif p <= 0.05 and b > c:
        verdict = "STUDENT_WINS"
    else:
        verdict = "NO_DETECT"
    # ⚠ p 不四舍五入 —— 舍入会与断言/复核的精确值对不上（实测：round(…,6) 让 638/1024 的断言假红）
    return {"b": b, "c": c, "n_d": n, "p": p, "p_two": p_two, "verdict": verdict}


def rate_bounds(ok: int, n: int, alpha: float = 0.025) -> tuple[float, float]:
    """Clopper-Pearson 95%（双侧）两界。全对 ⇒ 下界 = alpha**(1/n)。

    ⚠ 用二分求精确 beta 分位太贵；这里全对/全错时给闭式，其余给 Wilson 近似并**标明**。
    """
    if n == 0:
        return 0.0, 1.0
    if ok == 0:
        return 0.0, 1.0 - alpha ** (1.0 / n)
    if ok == n:
        return alpha ** (1.0 / n), 1.0
    z = 1.959963985
    p = ok / n
    d = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, ctr - half), min(1.0, ctr + half)


def estimable(p_t: float, p_s: float, n_d: int) -> bool:
    """顾问 Q3 的门控：`n_d≥5` 且 两臂都不在两端。"""
    return n_d >= 5 and 0.1 <= p_t <= 0.9 and 0.1 <= p_s <= 0.9


# ────────────────────────── 自测 ──────────────────────────
def selftest() -> int:
    bad = 0
    seen = []  # ⚠ 项数**数出来**，⛔ 手写常量（手写的那个数改完就不会跟着变）

    def chk(name, cond, extra=""):
        nonlocal bad
        seen.append(name)
        print(("  ✓ " if cond else "  ✗ ") + name + ("  " + str(extra) if extra else ""))
        if not cond:
            bad += 1

    # ① McNemar 阈值可复算
    chk("① n_d=5 全偏向学生 ⇒ p=0.03125 且判 STUDENT_WINS",
        abs(mcnemar(5, 0)["p"] - 0.03125) < 1e-9 and mcnemar(5, 0)["verdict"] == "STUDENT_WINS")
    chk("① n_d=4 全偏向学生 ⇒ p=0.0625 但**判不了**（⛔ 不许写成赢了）",
        abs(mcnemar(4, 0)["p"] - 0.0625) < 1e-9 and mcnemar(4, 0)["verdict"] == "UNDECIDABLE")
    chk("① 5:5 ⇒ n_d=10、单侧 p=638/1024=0.623（⚠ 不是 1.0 —— 单侧式不对称）、NO_DETECT",
        abs(mcnemar(5, 5)["p"] - 638 / 1024) < 1e-9 and mcnemar(5, 5)["verdict"] == "NO_DETECT")
    # ⚠ 双侧 = min(1, 2×单侧)：b=5,c=0 双侧 = 0.0625（>0.05！）—— 单侧过 0.05、双侧不过
    _m = mcnemar(5, 0)
    chk("① 双侧 p_two = 2×单侧 = 0.0625 ⇒ **同一份数据，换侧就翻档**",
        abs(_m["p_two"] - 0.0625) < 1e-9, "单侧 %.5f / 双侧 %.5f" % (_m["p"], _m["p_two"]))
    chk("① p_two 恒 ≤ 1（b=c=5 时 min(1, 1.246) = 1.0，⛔ 不是 1.246）",
        abs(mcnemar(5, 5)["p_two"] - 1.0) < 1e-12)

    # ② CP 下界：全对时 = 0.025**(1/n)
    lo, hi = rate_bounds(4, 4)
    chk("② 4/4 全对 ⇒ 下界 0.398（与顾问给的数逐个比）", abs(lo - 0.025 ** 0.25) < 1e-12, round(lo, 3))
    chk("② 12/12 全对 ⇒ 下界 0.735", abs(rate_bounds(12, 12)[0] - 0.735) < 5e-3)
    chk("② 两端都封住（0/4 的上界 <1）", rate_bounds(0, 4)[1] < 1.0)

    # ③ estimable 门控双向
    chk("③ n_d=4 ⇒ 不可估（哪怕两臂都在中段）", not estimable(0.5, 0.5, 4))
    chk("③ n_d=5 但老师 1.0 ⇒ 不可估（饱和端）", not estimable(1.0, 0.5, 5))
    chk("③ n_d=5 且两臂 0.5 ⇒ 可估", estimable(0.5, 0.5, 5))

    # ④ 读臂：三种形状都认；认不出 ⇒ UNKNOWN（⛔ 不许静默当全对/全错）
    with tempfile.TemporaryDirectory() as td:
        T = pathlib.Path(td)
        (T / "a.json").write_text(json.dumps({"rows": [
            {"id": "x", "ok3": True, "ok4": False, "votes_ok3": [True, True, False], "votes_ok4": [False, False, False]}]}),
            encoding="utf-8")
        (T / "b.json").write_text(json.dumps({"recs": [{"id": "x", "ok": True, "ok_votes": [True, False, True]}]}),
                                  encoding="utf-8")
        (T / "c.json").write_text(json.dumps({"items": {"x": {"ok": False}}}), encoding="utf-8")
        (T / "d.json").write_text(json.dumps({"weird": 1}), encoding="utf-8")
        m, votes, cal, how = load_arm(T / "a.json")
        chk("④ rows 件优先取 ok4（strict 口径）", m == {"x": False} and cal == "ok4", (m, cal))
        chk("④ 票数跟着**同一个口径**取（ok4 ⇒ votes_ok4=0）", votes == {"x": 0}, votes)
        chk("④ 指定 #ok3 ⇒ 读数与票数都换到宽口径",
            load_arm(T / "a.json", "ok3")[0] == {"x": True} and load_arm(T / "a.json", "ok3")[1] == {"x": 2})
        chk("④ 未知口径 ⇒ UNKNOWN（⛔ 不静默退回默认口径）", load_arm(T / "a.json", "ok9")[3].startswith("UNKNOWN"))
        chk("④ recs 件取 ok", load_arm(T / "b.json")[0] == {"x": True})
        chk("④ 票数也认 `ok_votes` 这种命名（仓里两种都有）", load_arm(T / "b.json")[1] == {"x": 2})
        chk("④ items 件取 ok", load_arm(T / "c.json")[0] == {"x": False})
        chk("④ 认不出 ⇒ UNKNOWN 且空 dict",
            load_arm(T / "d.json")[0] == {} and load_arm(T / "d.json")[3].startswith("UNKNOWN"))
        chk("④ 文件不存在 ⇒ UNKNOWN",
            load_arm(T / "nope.json")[0] == {} and load_arm(T / "nope.json")[3].startswith("UNKNOWN"))

    print("\n自测 %d 项 · 失败 %d" % (len(seen), bad))
    assert len(seen) >= 18, "自测项数塌了（少了一项 ⇒ 有人删了检查而没发现）"
    return 0 if bad == 0 else 1


# ────────────────────────── 主入口 ──────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ruler")
    ap.add_argument("--corpus")
    ap.add_argument("--key", choices=("auto", "question", "alias_pair"), default="auto",
                    help="留出键，决定 clean_ids 按什么算。auto = 读尺子 MANIFEST 的 holdout_key；"
                         "缺声明 ⇒ **不产出** clean_ids（⛔ 不猜）")
    ap.add_argument("--arm", action="append", default=[], help='name=path')
    ap.add_argument("--pair", help="两个臂名，形如 `A B`（A=老师侧, B=学生侧）")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.ruler:
        ap.error("要 --ruler（或 --selftest）")
    if a.pair and len(a.arm) < 2:
        ap.error("--pair 至少要两个 --arm")

    ruler = pathlib.Path(a.ruler)
    if not ruler.is_absolute():
        ruler = ROOT / ruler
    tasks = [json.loads(l) for l in (ruler / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    # 语料侧（可缺 ⇒ 泄漏列写 UNCHECKED，⛔ 不许写 0）
    in_an, tmatch, corpus_ok = {}, {}, False
    pt_map = {}      # 题 → 该(口语名,正式行业)对是否被教过（1/0/-1）
    crows = []
    # 留出键：⛔ 不替尺子猜（同 `_ruler_leak_census --key auto` 的口径）
    if a.key == "auto":
        key, knote = _census.declared_key(ruler)
        print("留出键: %s  ← %s" % (key or "⚠ 判不了", knote))
    else:
        key = a.key
        print("留出键: %s（--key 强制）" % key)
    if a.corpus:
        cpath = pathlib.Path(a.corpus)
        if not cpath.is_absolute():
            cpath = ROOT / cpath
        by_q, notes = _census.load_corpus(cpath)
        corpus_ok = bool(by_q)
        crows, _ = _census.load_corpus_rows(cpath)
        for n in notes:
            print("  " + n)

    arms = {}
    for spec in a.arm:
        name, _, p = spec.partition("=")
        field = None
        if "#" in p:
            p, _, field = p.partition("#")
        m, votes, cal, how = load_arm(pathlib.Path(p), field)
        arms[name] = (m, votes, cal, how)
        print("  臂 %-10s %-8s %s（%d 题）" % (name, cal, how, len(m)))
        if how.startswith("UNKNOWN"):
            print("     ⛔ 这一臂**判不了** —— 它缺的题一律按【无读数】处理（⛔ 不按错处理）")

    rows = []
    for t in tasks:
        iid = t.get("id")
        sl = t.get("slots") or {}
        q = _census.question_of(t.get("input"))
        # ⚠ v1/v2 的 control 题 **本来就没有目标行业**（`slots={"expect": …}`）⇒ 那是「不适用」，
        #    ⛔ 不是「缺失」。写成 `None<-None` 会让下游把它当成一个簇，也会把「同目标」读成 0。
        has_sw = bool(sl.get("sw"))
        # 别名级留出（与 `census_alias` **同一个实现**，准则 32）。没有 sw 的 control 题 = 不适用
        pt = (_census.pair_taught(sl.get("sw"), sl.get("industry"), crows)
              if (corpus_ok and has_sw and sl.get("industry")) else -1)
        pt_map[iid] = pt
        if corpus_ok:
            hit = by_q.get(q)
            in_an[iid] = 1 if hit is not None else 0
            # 泄漏等级用普查件的**同一套词**：L2 = 逐字且同目标 · L1 = 逐字但目标不同/无目标 · L0 = 不重合
            if in_an[iid] == 0:
                leak, tmatch[iid] = "L0", (0 if has_sw else "")
            elif has_sw and sl.get("sw") in hit:
                leak, tmatch[iid] = "L2", 1
            else:
                leak, tmatch[iid] = "L1", (0 if has_sw else "")
        else:
            in_an[iid] = -1
            tmatch[iid] = ""
            leak = "UNCHECKED"
        rec = {
            "ruler": ruler.name, "task_id": iid,
            "cluster": ("%s<-%s" % (sl.get("sw"), sl.get("industry"))) if has_sw else "CONTROL(no_sw)",
            "pair": t.get("pair"), "sub_axis": t.get("sub_axis"), "target_industry": sl.get("sw"),
            # ⚠ 与 `in_AN` **同一把归一化**（`_census.question_of`），⛔ 另写一套 NFKC/正则 ——
            #    两套归一化 = 两个「同一题」的定义，迟早对不上（准则 32）
            "q_sha": hashlib.sha256(q.encode("utf-8")).hexdigest()[:16],
            "in_AN": in_an[iid], "target_match": tmatch[iid], "leak": leak,
            # 1 = 该(口语名,正式行业)对**被教过** · 0 = 没教过 · -1 = 不适用/判不了
            "pair_taught": ("" if pt < 0 else pt),
        }
        for name, (m, votes, cal, how) in arms.items():
            v = m.get(iid)
            rec[name] = "" if v is None else int(bool(v))
            rec[name + "_votes"] = votes.get(iid, "")
            rec[name + "_caliber"] = cal
        rows.append(rec)

    # 配对统计（只在**双侧都有读数**的题上算，⛔ 不把缺当错）
    # ⚠ p_t / p_s 必须与 b/c **同一个题集**算（⛔ 拿全卷率去给子集判 estimable —— 那是两把尺）
    summary = []
    if a.pair:
        A, B = a.pair.split()
        ma, mb = arms[A][0], arms[B][0]
        # ⚠ 两个划分**都列**：`in_AN` 是逐字键，`pair_taught` 是别名键。
        #    只列前者 = 让读者以为逐字集就是留出集（v5 上 230 vs 150，差 80 题）。
        for scope, keep in (("all", lambda i: True),
                            ("clean(in_AN=0)", lambda i: in_an.get(i, -1) == 0),
                            ("leaked(in_AN=1)", lambda i: in_an.get(i, -1) == 1),
                            ("untaught(pair=0)", lambda i: pt_map.get(i, -1) == 0),
                            ("taught(pair=1)", lambda i: pt_map.get(i, -1) == 1)):
            # ⚠ 语料侧判不了时 clean/leaked 两个 scope **不该被算出来**（否则 -1 的题两边都不算 ⇒ 看着像 0 题判决）
            if not corpus_ok and scope != "all":
                summary.append({"scope": scope, "n_paired": 0, "b": 0, "c": 0, "n_d": 0,
                                "p": 1.0, "p_two": 1.0,
                                "verdict": "NOT_COMPUTED", "p_t": None, "p_s": None, "estimable": False,
                                "report": "判不了（语料侧 UNCHECKED）"})
                continue
            b = c = n = ok_t = ok_s = 0
            for t in tasks:
                iid = t.get("id")
                if iid not in ma or iid not in mb or not keep(iid):
                    continue
                n += 1
                x, y = bool(ma[iid]), bool(mb[iid])
                ok_t += x
                ok_s += y
                b += (not x) and y
                c += x and (not y)
            # ⭐ `b_cap` = 老师错了几题 = **学生能赢的上界**。
            #    ⚠ 参照方在天花板上时（实测 v3/v4 老师 240/240、v5 237/240），
            #    `b ≤ b_cap < 5` ⇒ 这个检验**结构性地**恒判不了，⛔ 不是「测过没差」。
            b_cap = n - ok_t
            s = mcnemar(b, c)
            # ⚠ n=0 时写 None（⛔ 不写 nan：`json.dumps` 会吐非法 JSON 的 `NaN`，
            #    而 `json.loads` 读得回来、`json_valid()` 判非法 —— 两个验证器打架）
            p_t = ok_t / n if n else None
            p_s = ok_s / n if n else None
            est = bool(n) and estimable(p_t, p_s, s["n_d"])
            if not n:
                why = "n=0（两臂没有共同的题）"
            elif b_cap < 5:
                why = "⛔ 参照方天花板：老师只错 %d 题 ⇒ b ≤ %d < 5，**结构性**判不了" % (b_cap, b_cap)
            elif s["n_d"] < 5:
                why = "n_d=%d < 5（不一致太少）" % s["n_d"]
            elif not est:
                why = "p_t=%.3f / p_s=%.3f 不在 [0.1,0.9]（有天花板/地板）" % (p_t, p_s)
            else:
                why = ""
            s.update({"scope": scope, "n_paired": n, "b_cap": b_cap, "why": why,
                      "p_t": None if p_t is None else round(p_t, 4),
                      "p_s": None if p_s is None else round(p_s, 4),
                      "estimable": est,
                      # ⭐ **下游只许读这一格**：不可估时它把 verdict 降级成判不了，
                      #    否则「老师 100% ⇒ NO_DETECT」会被读成「测过了，没差」（实际是天花板，没量到）
                      "report": s["verdict"] if est else "UNDECIDABLE"})
            summary.append(s)

    print("\n%-18s %5s %4s %4s %4s %9s %9s %-11s %6s %6s %-5s %s"
          % ("scope", "n配对", "b", "c", "n_d", "p单侧", "p双侧", "verdict", "p_t", "p_s", "可估", "⭑report"))
    for s in summary:
        print("%-18s %5d %4d %4d %4d %9.5f %9.5f %-11s %6s %6s %-5s %s"
              % (s["scope"], s["n_paired"], s["b"], s["c"], s["n_d"], s["p"], s["p_two"], s["verdict"],
                 "  nan" if s["p_t"] is None else "%.3f" % s["p_t"],
                 "  nan" if s["p_s"] is None else "%.3f" % s["p_s"],
                 s["estimable"], s["report"]))
    # ⚠ `UNDECIDABLE` 的**原因**必须与结果同屏 —— 否则「天花板」会被读成「测过没差」
    for s in summary:
        if s.get("why"):
            print("  ⚠ %-18s %s" % (s["scope"], s["why"]))
    if not corpus_ok:
        print("⛔ 语料侧判不了 ⇒ `in_AN` 全 = -1，`clean/leaked` 两个 scope **不可信、⛔ 不许引用**")

    # ── 逐簇判决表（顾问点名的粒度：「每卷每簇的 b,c,n_d,p 与 estimable」）──
    by_cluster = []
    if a.pair:
        A, B = a.pair.split()
        ma, mb = arms[A][0], arms[B][0]
        buckets: dict = {}
        for t in tasks:
            iid = t.get("id")
            if iid not in ma or iid not in mb:
                continue
            ck = (t.get("slots") or {}).get("sw")
            buckets.setdefault(ck, []).append(iid)
        for ck in sorted(buckets):
            ids = buckets[ck]
            b = c = ok_t = ok_s = 0
            for iid in ids:
                x, y = bool(ma[iid]), bool(mb[iid])
                ok_t += x
                ok_s += y
                b += (not x) and y
                c += x and (not y)
            n = len(ids)
            s = mcnemar(b, c)
            p_t, p_s = ok_t / n, ok_s / n
            est = bool(n) and estimable(p_t, p_s, s["n_d"])
            by_cluster.append({
                "ruler": ruler.name, "cluster": ck, "n": n,
                "leaked_items": sum(1 for iid in ids if in_an.get(iid, -1) == 1),
                "p_t": round(p_t, 4) if n else None, "p_s": round(p_s, 4) if n else None,
                "b": b, "c": c, "n_d": s["n_d"], "p": s["p"], "p_two": s["p_two"],
                "verdict": s["verdict"],
                "estimable": est, "report": s["verdict"] if est else "UNDECIDABLE",
            })

    if a.out:
        out = pathlib.Path(a.out)
        if not out.is_absolute():
            out = ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print("\n落盘:", out, "· %d 行（逐题）" % len(rows))
        if summary:
            sp = out.with_suffix(".summary.json")
            sp.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
            print("落盘:", sp)
        if by_cluster:
            cp = out.with_suffix(".by_cluster.csv")
            with cp.open("w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(by_cluster[0]))
                w.writeheader()
                w.writerows(by_cluster)
            print("落盘:", cp, "· %d 簇" % len(by_cluster))
        # 白名单：⛔ 语料侧判不了时**不产出**（空名单会被下游读成「无泄漏」）
        if not corpus_ok:
            print("⛔ 语料侧判不了 ⇒ **不产出** clean_ids（空名单会被下游读成「无泄漏」）")
        elif key is None:
            # ⚠ 尺子没声明留出键、调用方也没指定 ⇒ 「哪些题算干净」**判不了**
            print("⛔ 留出键判不了（尺子未声明 holdout_key）⇒ **不产出** clean_ids；"
                  "显式给 --key question|alias_pair 才产出")
        else:
            if key == "alias_pair":
                rule = ("pair_taught=0（该(口语名,正式行业)对**没被教过**）；"
                        "⚠ 比逐字口径严 9×：v5×AN 实测逐字 10 题 / 别名 90 题，簇划分相同")
                keep = lambda r: r["in_AN"] == 0 and r["pair_taught"] == 0  # noqa: E731
                leakd = lambda r: r["in_AN"] == 1 or r["pair_taught"] == 1  # noqa: E731
            else:
                rule = "in_AN=0（题面逐字不在语料里）；⚠ target_match 单列，⛔ 不替你判要不要再剔"
                keep = lambda r: r["in_AN"] == 0                          # noqa: E731
                leakd = lambda r: r["in_AN"] == 1                         # noqa: E731
            clean = {"ruler": ruler.name, "corpus": str(a.corpus), "key": key, "rule": rule,
                     "clean_ids": [r["task_id"] for r in rows if keep(r)],
                     "leaked_ids": [r["task_id"] for r in rows if leakd(r)],
                     "clean_same_target_ids": [r["task_id"] for r in rows
                                               if r["in_AN"] == 1 and r["target_match"] == 1]}
            lp = out.with_suffix(".clean_ids.json")
            lp.write_text(json.dumps(clean, ensure_ascii=False, indent=1), encoding="utf-8")
            print("落盘:", lp, "· key=%s · clean %d / leaked %d（其中逐字同目标 %d）"
                  % (key, len(clean["clean_ids"]), len(clean["leaked_ids"]),
                     len(clean["clean_same_target_ids"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
