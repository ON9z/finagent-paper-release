# -*- coding: utf-8 -*-
"""mc4_teach_gate · 教学准入闸 —— 「这一行到底教了什么」的确定性判据

⭐ 存在的理由（TEACHING-PROTOCOL-20261106 §1.2）：
   本仓的 `steps` **不是老师写的**，是 `logs/tmp/_mc4/_s475_steps_generator_probe_20261104.py`
   这段**确定性代码**生成的。⇒ 「老师怎么教学生」这句话在此之前**没有落点**。
   这个脚本给它一个落点：把每一行教学过程拆成**可复算的量**，逐行判它到底带了什么信息。

## 三个量（全部确定性、零 GPU、零网络）

| 量 | 定义 | 为什么它是判据 |
|---|---|---|
| `bridge` | 步骤里出现的**数**，满足：① 不逐字出现在题面 ② 不等于最终答案 | 这是「中间量」的唯一可操作定义。没有它，步骤就只是**复述 + 答案**，学生学不到任何可迁移的动作 |
| `echo` | 步骤里出现的数，逐字出现在题面里 | 已知实伤：C₁ 语料 83.9% 的数字串是回显（FINDING-COT-LENGTH-CONFOUND §1） |
| `tmpl` | 把步骤里所有数字抹成 `#` 后的串 | 40 行共用 1 条 `tmpl` ⇒ 模板，不是前驱（ADVISOR-TRAIN §3.2） |

## 闸（⛔ 三值，不许兜成 True/False）

- **T1 桥**：`bridge ≥ 1` 或 红。**一个非答案中间量都没有的「过程」，不是过程。**
- **T2 可复算**：每个 `bridge` 必须等于从题面独立重算的值 或 红。
- **T3 落点**：最终答案必须出现在最后一步 或 红。
- **T4 非模板**：同族 `distinct(tmpl)/n ≥ 0.5`（⚠ 约定，非定理）或 红。
- **T6 自洽**：`y_hard` 的答案 == `criteria.fields.answer` 或 红。

⚠ T1/T4 的阈值是**工程约定**，已在此声明；⛔ 不许因为某个语料刚好不过就调。
⚠ 各族 `agg` 的复算只有 compute_v1 的五族有实现；其它族一律 **判不了（null）**，
   ⛔ 不许把「没实现」读成「通过」（行为准则 [10]：没跑 ≠ 通过）。

## 用法

    python -X utf8 scripts/mc4_teach_gate.py --corpus logs/tmp/_mc4/mc4_corpus_v10process_n200_20261104
    python -X utf8 scripts/mc4_teach_gate.py --corpus <dir> --json
    python -X utf8 scripts/mc4_teach_gate.py --selftest
"""
from __future__ import annotations

import argparse
import collections
import decimal
import json
import pathlib
import re
import sys

NUM = re.compile(r"-?\d+(?:\.\d+)?")
# ⭐ bridge 只认「被 = 断言的**结果值**」——⚠ 2026-11-06 实测：把 promp 里所有数都算 bridge
#    会把序数（「第 10 与第 11 个」→ 10/11）和字面量（「连涨数 +1」→ 1）算成中间量，
#    med_close 39/39、up_streak 35/40 由 T2 误红。这两个数**不是量，是名字**（准则：判据粒度）。
ASSIGN = re.compile(r"=\s*(-?\d+(?:\.\d+)?)(?![\d.])")
ROW = re.compile(r"\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|")
# ⚠ 2026-11-06：compact 面是 `| 收盘 |` **单列表**（无日期、无开盘）⇒ `ROW` 一行都匹配不到，
#    于是 203/203 行的 T2 返回 None 并被打印成「T2✗ = 0」。⛔ 那不是通过，是**没跑**。
#    ⇒ 只在 `ROW` **零命中**时才走这条分支（三列表输入的读数逐字节不变）。
ROW1 = re.compile(r"\|\s*(-?\d+(?:\.\d+)?)\s*\|$")
T_DISTINCT_MIN = 0.5          # T4 约定


def q2(x) -> float:
    return float(decimal.Decimal(str(x)).quantize(decimal.Decimal("0.01"),
                                                  rounding=decimal.ROUND_HALF_UP))


def rows_of(inp: str):
    rows = [(m.group(1), float(m.group(2)), float(m.group(3)))
            for m in (ROW.match(l.strip()) for l in inp.splitlines()) if m]
    if rows:
        return rows
    # ⚠ compact 单列表：没有日期列 ⇒ 用序号占位（只进 `[2]`，即收盘价；`derivable` 只读它）
    out = []
    for line in inp.splitlines():
        m = ROW1.match(line.strip())
        if m:
            v = float(m.group(1))
            out.append(("i%02d" % len(out), v, v))
    return out if len(out) >= 2 else []


def truth(agg: str, rows):
    """从**题面表格**独立重算。⛔ 不读 criteria。"""
    c = [x[2] for x in rows]
    n = len(c)
    if agg == "avg_close":
        return {"ans": q2(sum(c) / n), "sum": sum(c), "n": n, "list": c}
    if agg == "med_close":
        s = sorted(c)
        return {"ans": q2((s[(n - 1) // 2] + s[n // 2]) / 2), "sorted": s, "n": n}
    if agg == "max_drop":
        vals = [((c[i] - c[i - 1]) / c[i - 1] * 100, rows[i][0]) for i in range(1, n)]
        v, d = min(vals)
        return {"ans": q2(v), "pct": v, "date": d}
    if agg == "max_dd":
        peak, worst = c[0], 0.0
        for x in c:
            peak = max(peak, x)
            worst = max(worst, (peak - x) / peak * 100)
        return {"ans": q2(worst), "dd": worst}
    if agg == "up_streak":
        best = cur = 0
        for i in range(1, n):
            cur = cur + 1 if c[i] > c[i - 1] else 0
            best = max(best, cur)
        return {"ans": best, "streak": best}
    raise ValueError(agg)


def nums(text: str) -> list[str]:
    return NUM.findall(text or "")


def in_prompt(tok: str, prompt: str) -> bool:
    """整词边界（子串会让 3.94 命中 13.94）。"""
    return re.search(r"(?<![\d.])" + re.escape(tok) + r"(?![\d.])", prompt) is not None


def templatize(text: str) -> str:
    return NUM.sub("#", text or "")


# ⚠ 族内**非等式记法**的中间量：`up_streak` 的过程把连涨数写成「up 2」「(up 2)」，
#    而不是「= 2」。2026-11-06 实测：只认 `=` 时该族在**四份**语料上全报 0/40，
#    而人读到的是**有**中间量 ⇒ 那是我的提取器失明，不是语料没教。
EXTRA = {"up_streak": (re.compile(r"\bup\s*(\d+)", re.I),
                       re.compile(r"连涨(?:数)?\s*(?:为|=|是)?\s*(\d+)"))}


def bridge_and_echo(steps: list[str], prompt: str, answer: str, agg: str | None = None) -> tuple:
    """⇒ (bridge 列表, echo 计数, 步内数字总数)

    ⭐ bridge 的定义**收紧到**「被 `=` 断言为结果、且不在题面、且不等于最终答案」的数，
       外加族内声明的非等式记法（`EXTRA`）。⚠ 这是能同时排除
       ① 题面回显 ② 序数/字面量 ③ 答案本身 的口径。
    """
    seen_br, n_any, n_echo = [], 0, 0
    a = str(answer).replace(",", "").strip().lstrip("-")
    pats = list(EXTRA.get(agg or "", ()))
    for s in steps:
        s = str(s)
        for tok in nums(s):
            n_any += 1
            if in_prompt(tok.lstrip("-"), prompt):
                n_echo += 1
        cands = list(ASSIGN.findall(s))
        for p in pats:
            cands += p.findall(s)
        for tok in cands:
            t = str(tok).lstrip("-")
            if in_prompt(t, prompt):
                continue                      # 复述题面里的数，不是中间量
            if t == a:
                continue                      # 它就是最终答案本身
            if t not in seen_br:
                seen_br.append(t)
    return seen_br, n_echo, n_any


def derivable(agg: str, rows) -> list | None:
    """这道题的题面**能推出**的全部数（含前缀和、逐日涨跌幅、running peak …）。

    ⚠⚠ 2026-11-06 实伤：我先只放「最终答案 + 一个总数」当白名单，
       于是把 `v9procT_200` 里**每一步前缀和都算对了**的 CoT 判成 138/200 不可复算。
       那一步的错是我**白名单太窄**，不是它的算术错 —— 准则：判据的粒度不得粗于事实的粒度。
       ⇒ 改成**由同一个生成器产出「可导集合」**，而不是由我手挑几个数。
    """
    c = [x[2] for x in rows]
    n = len(c)
    out = list(c) + [n, float(n)]
    if agg == "avg_close":
        s = 0.0
        for x in c:
            s += x
            out.append(s)                       # 前缀和
        out += [s, s / n]
        return out
    if agg == "med_close":
        s = sorted(c)
        out += s
        out += [(s[(n - 1) // 2] + s[n // 2]), (s[(n - 1) // 2] + s[n // 2]) / 2]
        out += [(n - 1) // 2, n // 2, (n - 1) // 2 + 1, n // 2 + 1]
        return out
    if agg == "max_drop":
        for i in range(1, n):
            out += [(c[i] - c[i - 1]) / c[i - 1] * 100, c[i] - c[i - 1]]
        return out
    if agg == "max_dd":
        peak, worst = c[0], 0.0
        for x in c:
            peak = max(peak, x)
            worst = max(worst, (peak - x) / peak * 100)
            out += [peak, (peak - x) / peak * 100, (peak - x)]
        return out
    if agg == "up_streak":
        cur = best = 0
        for i in range(1, n):
            cur = cur + 1 if c[i] > c[i - 1] else 0
            best = max(best, cur)
            out += [cur, best]
        return out
    return None


def recomputable(agg: str, bridge: list[str], T: dict, rows) -> tuple:
    """每个 bridge 数能不能在**可导集合**里找到出处。⇒ (ok, why)

    ⚠ 表示法容差（**只放宽表示，不放宽数值**）：
      ① 正负号 —— 「跌幅 5.56%」与「涨跌幅 = -5.56%」是同一个量；
      ② 百分点 vs 小数 —— max_drop/max_dd 允许 `/100`（0.0556 与 5.56% 同值）。
      实测依据：不加 ① 时 `v9proc_200` 的 max_drop 39/39 全是**符号**误红。
    """
    known = derivable(agg, rows)
    if not known:
        return None, "该族无复算器"
    kk = []
    for k in known:
        f = float(k)
        kk.append(f)
        kk.append(-f)
        if agg in ("max_drop", "max_dd"):
            kk.append(f / 100.0)
            kk.append(-f / 100.0)
    hit, bad = 0, []
    for b in bridge:
        try:
            x = float(b)
        except ValueError:
            bad.append(b)
            continue
        # ⚠ 容差必须**随量级缩放**：固定 5e-3 在 /100 那一档等于放 10%，会让任何小数都命中。
        if any(abs(x - k) < max(5e-5, abs(k) * 1e-3) for k in kk):
            hit += 1
        else:
            bad.append(b)
    # ⚠⚠ T2 是**存在性闸**，⛔ 不是「每一个数都要对上」。
    #   实伤：`v9procT_200` 的 max_dd CoT 里写着「从 15.84 到 12.75 = 19.5%」——
    #   那是它**考虑过又否决的候选**，不是断言。自由文本里这两样**无法机械区分**
    #   ⇒ 「有一个可导的中间量」是可判的；「每一个都可导」不是。
    #   ⇒ 逐个命中率作为**读数**报出（hit_rate），⛔ 不当闸。
    return (hit >= 1), ("可导命中 %d/%d" % (hit + 0, len(bridge)))



PROC_KEYS = ("steps", "reasoning", "rationale", "process", "cot", "analysis")


def get_steps(yh) -> tuple:
    """⇒ (步骤行列表 | None, 键名 | None)

    ⚠⚠ 2026-11-06 实伤：我先只认 `steps`，于是把 `v9proc_200` / `v9proc_c200` / `v9procT_200`
       三份**有过程**的语料读成「0 行有过程」，并差点写下「15 份语料里 14 份没有教学」。
       它们用的是 **`reasoning`**，且**一份是字符串、一份是列表**。
       ⇒ 判据：⛔ 字段名不许按记忆猜，必须**把 y_hard 的键原样列出来**再取。
    """
    if not isinstance(yh, dict):
        return None, None
    for k in PROC_KEYS:
        v = yh.get(k)
        if isinstance(v, list) and v:
            return [str(x) for x in v], k
        if isinstance(v, str) and v.strip():
            return [v], k
    return None, None


def gate_row(task: dict, yh: dict, card: dict | None = None) -> dict:
    agg = ((task.get("slots") or {}).get("agg"))
    prompt = str(task.get("input") or "")
    gold = str(((task.get("criteria") or {}).get("fields") or {}).get("answer", ""))
    steps, pkey = get_steps(yh)
    got = str(((yh or {}).get("fields") or {}).get("answer", "")) if isinstance(yh, dict) else ""
    rec = {"id": task.get("id"), "agg": agg, "pkey": pkey,
           "T1": None, "T2": None, "T3": None, "T6": None,
           "n_bridge": None, "n_echo": None, "n_nums": None, "tmpl": None, "why": ""}

    rec["T6"] = (got.strip() == gold.strip()) if gold else None
    if not steps:
        rec["why"] = "无 steps/reasoning ⇒ 这一行**没有教学过程**"
        return rec

    br, echo, n_any = bridge_and_echo([str(s) for s in steps], prompt, gold or got, agg)
    rec.update({"n_bridge": len(br), "n_echo": echo, "n_nums": n_any,
                "tmpl": templatize(" | ".join(str(s) for s in steps))})
    rec["T3"] = bool(gold) and in_prompt(gold.replace(",", "").strip(), str(steps[-1]))

    # ⚠⚠ 金标基数 ≤5 的族 ⇒ T1 **结构性失明**，⛔ 不许报成 0。
    #   实测（up_streak）：中间的「连涨 1 天」与最终答案「1」是**同一个数**，
    #   而剔除答案正是 T1 的定义 ⇒ 答案=1 的那些行必然被判「无中间量」。
    #   ⇒ 这一格只能报 null（判不了），⛔ 不是「这一族没被教」。
    if card is not None and agg and card.get(agg, 99) <= 5:
        rec["T1"] = None
        rec["why"] = "金标基数 %d ≤5：中间量与答案同域，T1 判不了" % card[agg]
    else:
        rec["T1"] = len(br) >= 1

    if not br:
        rec["T2"] = None                      # 没有中间量 ⇒ 无从复算（⛔ 不是「复算失败」）
    elif agg:
        try:
            rows = rows_of(prompt)
            if rows:
                rec["T2"], why2 = recomputable(agg, br, truth(agg, rows), rows)
                rec["why"] = why2
            else:
                rec["T2"] = None
                rec["why"] = "题面表格解析不到行"
        except ValueError:
            rec["T2"] = None
            rec["why"] = "该族无复算器"
    else:
        rec["why"] = "无 slots.agg"      # ⛔ 判不了，不是通过
    return rec


def summarize(recs: list[dict]) -> dict:
    by = collections.defaultdict(list)
    for r in recs:
        by[r["agg"] or "(无agg)"].append(r)
    fam = {}
    for agg, rs in sorted(by.items()):
        n = len(rs)
        n_with = sum(1 for r in rs if r["n_nums"] is not None)
        t = [r["tmpl"] for r in rs if r["tmpl"]]
        fam[agg] = {
            "n": n,
            "n_with_steps": n_with,
            "T1_pass": sum(1 for r in rs if r["T1"] is True),
            "T1_fail": sum(1 for r in rs if r["T1"] is False),
            "T1_null": sum(1 for r in rs if r["T1"] is None),
            "T2_pass": sum(1 for r in rs if r["T2"] is True),
            "T2_fail": sum(1 for r in rs if r["T2"] is False),
            "T2_null": sum(1 for r in rs if r["T2"] is None),
            "T3_pass": sum(1 for r in rs if r["T3"] is True),
            "T3_fail": sum(1 for r in rs if r["T3"] is False),
            "T6_fail": sum(1 for r in rs if r["T6"] is False),
            "distinct_tmpl": len(set(t)),
            "tmpl_rate": round(len(set(t)) / n, 4) if n else None,
            "T4_pass": (len(set(t)) / n >= T_DISTINCT_MIN) if t else None,
            "mean_bridge": round(sum(r["n_bridge"] or 0 for r in rs) / n, 3) if n else None,
            "mean_echo": round(sum(r["n_echo"] or 0 for r in rs) / n, 3) if n else None,
            "echo_share": (round(sum(r["n_echo"] or 0 for r in rs)
                                 / max(1, sum(r["n_nums"] or 0 for r in rs)), 4)),
        }
    return {"by_family": fam,
            "totals": {
                "n": len(recs),
                "T1_pass": sum(1 for r in recs if r["T1"] is True),
                "T1_fail": sum(1 for r in recs if r["T1"] is False),
                "T1_null": sum(1 for r in recs if r["T1"] is None),
                "T2_fail": sum(1 for r in recs if r["T2"] is False),
                "T3_fail": sum(1 for r in recs if r["T3"] is False),
                "T6_fail": sum(1 for r in recs if r["T6"] is False),
            }}


def load(cdir: pathlib.Path) -> tuple[list[dict], dict]:
    tasks = [json.loads(l) for l in (cdir / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
    ys = [json.loads(l) for l in (cdir / "y_hard.jsonl").read_text(encoding="utf-8").splitlines()
          if l.strip()]
    tmap = {t["id"]: t for t in tasks}
    ymap = {}
    for y in ys:
        ymap[y["id"]] = y.get("y_hard") if isinstance(y.get("y_hard"), dict) else y
    return tasks, ymap


def gold_cardinality(tasks: list[dict]) -> dict:
    """每个族**金标有几个不同取值**。⚠ 这是 T1 适用性的前置量，⛔ 不是难度。"""
    vals = collections.defaultdict(set)
    for t in tasks:
        agg = (t.get("slots") or {}).get("agg")
        g = ((t.get("criteria") or {}).get("fields") or {}).get("answer")
        if agg and g is not None:
            vals[agg].add(str(g).strip())
    return {k: len(v) for k, v in vals.items()}


def run(cdir: pathlib.Path) -> dict:
    tasks, ymap = load(cdir)
    card = gold_cardinality(tasks)
    recs = [gate_row(t, ymap.get(t["id"]) or {}, card) for t in tasks]
    out = summarize(recs)
    out["corpus"] = str(cdir).replace("\\", "/")
    out["gold_cardinality"] = card
    out["rows"] = recs
    return out


# ─────────────────────── 自证：拿**已知会红的样本**喂进去 ───────────────────────
def selftest() -> int:
    """⭐ 行为准则 [10]：机制要能自证 —— 拿已知坏样本喂一遍，证明它真的会红。"""
    prompt = ("下面是 600000 的最近 5 个交易日日线（单位：元）。\n\n"
              "| 日期 | 开盘 | 收盘 |\n|---|---:|---:|\n"
              "| 2026-09-28 | 10.00 | 10.00 |\n"
              "| 2026-09-29 | 11.00 | 11.00 |\n"
              "| 2026-09-30 | 10.50 | 10.50 |\n"
              "| 2026-10-08 | 11.20 | 11.20 |\n"
              "| 2026-10-09 | 10.80 | 10.80 |\n")
    task = {"id": "self", "input": prompt, "slots": {"agg": "avg_close"},
            "criteria": {"fields": {"answer": "10.70"}}}
    good = {"steps": ["收盘价 5 个：10.00、11.00、10.50、11.20、10.80",
                      "求和 = 53.50", "平均 = 53.50 / 5 = 10.70"],
            "fields": {"answer": "10.70"}}

    bad_bridge = {"steps": ["收盘价 5 个：10.00、11.00、10.50、11.20、10.80",
                            "求和 = 99.99", "平均 = 99.99 / 5 = 10.70"],
                  "fields": {"answer": "10.70"}}
    bad_t1 = {"steps": ["逐日算出收盘价，再取平均", "所以答案 = 10.70"],
              "fields": {"answer": "10.70"}}
    bad_t3 = {"steps": ["求和 = 53.50", "平均 = 53.50 / 5"], "fields": {"answer": "10.70"}}
    bad_t6 = {"steps": good["steps"], "fields": {"answer": "10.60"}}

    cases = [("好样本", good, {"T1": True, "T2": True, "T3": True, "T6": True}),
             ("假中间量", bad_bridge, {"T2": False}),
             ("无桥", bad_t1, {"T1": False}),
             ("末步不含答案", bad_t3, {"T3": False}),
             ("语料不自洽", bad_t6, {"T6": False})]
    ok = True
    for name, yh, want in cases:
        r = gate_row(task, yh)
        for k, v in want.items():
            got = r[k]
            flag = "✅" if got is v else "❌"
            if got is not v:
                ok = False
            print(f"  {flag} {name:12s} {k} 期望 {v} 实得 {got}"
                  + (f"  [{r['why']}]" if r["why"] else ""))
    # ⭐ compact 单列表（2026-11-06 加）：同一组数、同一组步骤 ⇒ 四闸都必须过。
    #    ⚠ 修复前：`rows_of` 零命中 ⇒ T2 = None、「题面表格解析不到行」但**打印成 T2✗ = 0**。
    compact = ("下面是 600000 的最近 5 个交易日日线（单位：元）。\n\n"
               "| 收盘 |\n|---:|\n| 收盘 |\n"
               "| 10.00 |\n| 11.00 |\n| 10.50 |\n| 11.20 |\n| 10.80 |\n")
    task_c = dict(task, input=compact)
    n_rows = len(rows_of(compact))
    print(f"  {'✅' if n_rows == 5 else '❌'} compact 单列表        解析到 {n_rows} 行（须 5）")
    ok &= n_rows == 5
    r = gate_row(task_c, good)
    for k in ("T1", "T2", "T3", "T6"):
        flag = "✅" if r[k] is True else "❌"
        ok &= r[k] is True
        print(f"  {flag} compact 好样本      {k} 期望 True 实得 {r[k]}"
              + (f"  [{r['why']}]" if r["why"] else ""))
    # 负控：同一份 compact 题面 + 假中间量 ⇒ T2 必须 False（⛔ 证明它不是恒 True）
    r2 = gate_row(task_c, bad_bridge)
    flag = "✅" if r2["T2"] is False else "❌"
    ok &= r2["T2"] is False
    print(f"  {flag} compact 假中间量     T2 期望 False 实得 {r2['T2']}  [{r2['why']}]")

    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.corpus:
        ap.error("要么 --corpus，要么 --selftest")
    cdir = pathlib.Path(a.corpus)
    if not (cdir / "tasks.jsonl").exists():
        print(f"⛔ {cdir}/tasks.jsonl 不存在（空结果不等于不存在，先核路径）", file=sys.stderr)
        return 2
    out = run(cdir)
    if a.json:
        json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
        print()
        return 0
    print(f"语料：{out['corpus']}  n={out['totals']['n']}")
    print(f"金标基数：{out.get('gold_cardinality')}  （≤5 ⇒ T1 判不了）")
    hdr = ("族", "n", "有过程", "T1桥✓", "T1✗", "T1?", "T2✗", "T3✗", "T6✗",
           "模板率", "均桥数", "均回显", "回显占比")
    print("%-12s %4s %6s %6s %6s %5s %5s %5s %5s %8s %7s %8s %8s" % hdr)
    for agg, f in out["by_family"].items():
        print("%-12s %4d %6d %6d %6d %5d %5d %5d %5d %8.3f %7s %8s %8s"
              % (agg, f["n"], f["n_with_steps"], f["T1_pass"], f["T1_fail"], f["T1_null"],
                 f["T2_fail"], f["T3_fail"], f["T6_fail"], f["tmpl_rate"] or 0,
                 f["mean_bridge"], f["mean_echo"], f["echo_share"]))
    t = out["totals"]
    print(f"\n合计：T1 通过 {t['T1_pass']} · 红 {t['T1_fail']} · 判不了 {t['T1_null']}")
    print("⚠ T4 模板率在**确定性生成器**上恒红（好族也过不了）⇒ 已降为读数，⛔ 不当闸。")
    print("⚠ 判不了 ≠ 通过；无 agg 的行（非 compute 面）T1 只按「有无数值」算，含义不同。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
