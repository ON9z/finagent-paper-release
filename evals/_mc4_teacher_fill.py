# -*- coding: utf-8 -*-
"""MC-4 语料 · 老师（deepseek-flash）答案接入 —— 顾问第 21 轮 **H4** + 第 22 轮 **D+A+B 订正**。

⛔ 形状不是我拍的 —— 逐字出处：`docs/audit-20261008/deepseek-mc4-round21-corpus-shape-20261008.md`
   「## H4. 老师答案接入形状」（原文行 229-256）。要点逐条：
   ① 先冻结 `good_of(task)` 生成 `y_hard`（本脚本**只读**它，⛔ 不改）；
   ② 对新实例跑老师，**保存原始输出，但原始输出不进入训练**；
   ③ `score = _score_*(task, teacher_final)`；`eq = canonical(teacher_final) == canonical(good_of(task))`；
   ④ **只有** `teacher_final 非空 and score == 1 and eq == True` 才写 `teacher_answer = teacher_final`，否则 `null`；
   ⑤ 训练目标**仍**是 `y_hard = good_of(task)`（⛔ 老师答案只作通过验证/风格参考）；
   ⑥ 已知失败形状（`tc34` 所属 KEEP5）老师不等价 ⇒ 直接丢；
   ⑦ **设红检查**：任何一行 `teacher_final != good_of` 却进了训练目标 ⇒ 直接 fail；
      某类型采纳率 < 0.70 ⇒ **该类型整体不接入，全部写 `null`**。

⭐⭐ **2026-10-09 第 22 轮订正（`docs/audit-20261009/deepseek-mc4-teacher-gate-20261009.md`）** ——
   ⚠ 因为 `tool_call` 在探针上实测 **采纳 0/8**（`score_ok 8` 而 `eq 仅 5`）⇒ 整类被清零。
   逐字判决：**「选 D + A + B。C 默认不选」**。三条各自落在哪：
   · **D —— `tool_call` 不用老师答案当标签**：训练目标 = `good_of(task)` 的**规范最小集**（确定性、永远可得）；
     老师**只负责验题**（这道题从 prompt 可解吗）。逐字：「老师 raw 不进入 corpus」。
   · **A —— 准入判据从「整个 args 逐字相等」改成【策略等价】**：
     工具对 ∧ criteria 的每个键值都对 ∧ **多给的键必须是注册表声明的【可选】且不在 `forbid_args` 里**。
     逐字：「A 不是让 eq 和 score 必然同一条判据 —— 若 `good.args` 里有键不是 registry required，
     则 A 仍比 score 强」。
   · **B —— 采样 R 次取多数票**（治「单次采样把噪声读成难度」）。逐字：「只治噪声，不治 scope 错位」。
   · **C —— 默认拒绝**（把 `good_of` 从 criteria 函数变成 criteria+注册表函数，新增版本耦合面）。
   ⭐ **Q2 逐字**：n=8 上「<0.70 整类清零」**不成立** —— 真值 0.75 的一类被误杀概率 **≈32.1%**
     ⇒ ⭐ **门只在 n ≥ 128/类 上生效**（本文件 `FLOOR_MIN_N`）；探针 n=8 **只诊断，不清零**。
   ⭐ **Q3 逐字**：老师非确定性「要写，但写进 **manifest / 元数据**，不要写进 SFT 输入或目标」。
     ⇒ 本文件逐行记 `R / 两种票数 / 一致性 / 失败原因`。

⚠ `canonical` 的等价判定用生成器自己的 `canon_answer()`（按类型归形：NFC/折叠空白/键排序）后再 sha，
  ⛔ 不另立第二套口径（准则 32：量到的那一份必须就是写下的那一份）。

⛔ 不写生产库 · ⛔ 不联网除 API · ⛔ 只打 key 长度、⛔ 永不打印值 · 输出只落本脚本自己的文件。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from run import SYSTEM, build_prompt, parse_json_reply, SCORERS          # noqa: E402
from _gen_mc4_corpus_v1 import canon_answer, canonical, good_of          # noqa: E402
from _quiet_hours import gate                                            # noqa: E402

ADOPT_FLOOR = 0.70          # H4⑦：某类型采纳率低于它 ⇒ 该类型整体不接入
FLOOR_MIN_N = 128           # ⭐ 第 22 轮 Q2：门只在 n ≥ 128/类 上生效（n=8 误杀率 32.1%）
TYPES = ("tool_call", "classify", "extract", "format")
DEFAULT_R = 5               # ⭐ 第 22 轮 B：采样次数
RULE_TARGET_TYPES = ("tool_call",)   # ⭐ 第 22 轮 D：这些类的目标是 good_of，老师只验题

_OPT_CACHE: dict[str, set[str]] | None = None


def optional_params() -> dict[str, set[str]]:
    """`{工具名: {注册表声明的可选参数名}}` —— 取自注册表，⛔ 不手写（准则 24：先列名字）。"""
    global _OPT_CACHE
    if _OPT_CACHE is not None:
        return _OPT_CACHE
    from src.agent.tools.registry import get_tool_registry      # noqa: E402
    out: dict[str, set[str]] = {}
    for s in get_tool_registry().schemas():
        fn = (s or {}).get("function") or {}
        name = fn.get("name")
        if not name:
            continue
        p = fn.get("parameters") or {}
        req = set(p.get("required") or [])
        out[name] = {k for k in (p.get("properties") or {}) if k not in req}
    _OPT_CACHE = out
    return out


def _key() -> str:
    env = ROOT / ".env"
    for ln in env.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if ln.startswith("DEEPSEEK_API_KEY"):
            k = ln.split("=", 1)[1].strip().strip('"').strip("'")
            print("DEEPSEEK_API_KEY len =", len(k))       # ⛔ 只打长度
            return k
    return ""


def ask(key: str, prompt: str, model: str, timeout: int = 120) -> str:
    """一次调用。⛔ 不重试（重试会把「偶发」混进「会不会」）。"""
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": model, "temperature": 0,
                         "messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": prompt}]}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = json.loads(r.read().decode("utf-8"))
    ch = body["choices"][0]["message"]
    return ch.get("content") or ""


def judge(t: dict, resp: dict | None, opt: dict[str, set[str]]) -> tuple[bool, str, str]:
    """一次采样的准入判决 ⇒ `(pass, why, fail_class)`。⚠ `fail_class` 只用于元数据统计。

    · `tool_call` ⇒ 第 22 轮 **A** 的「策略等价」（⛔ 不是整个 args 逐字相等）。
    · 其余三类 ⇒ 保持 H4 原双条件（`score==1` ∨ `canonical 等价`）。
    """
    if resp is None:
        return False, "非 JSON", "not_json"
    c = t["criteria"]
    typ = t["type"]

    if typ == "tool_call":
        # ── A：策略等价 ──────────────────────────────────────────────
        if c.get("no_tool"):
            if resp.get("tool") is None:
                return True, "未调用工具（符合 no_tool 期望）", ""   # ⚠ 通过时 fail_class 必须为空
            return False, f"期望不调用工具，实得 tool={resp.get('tool')!r}", "tool_mismatch"
        g = good_of(t)
        if resp.get("tool") != g.get("tool"):
            return False, f"tool 不等: 期望 {g.get('tool')!r} 实得 {resp.get('tool')!r}", "tool_mismatch"
        args = resp.get("args") or {}
        if not isinstance(args, dict):
            return False, f"args 不是对象（实为 {type(args).__name__}）", "args_not_object"
        for k, v in (g.get("args") or {}).items():
            if k not in args:
                return False, f"缺 criteria 键 {k!r}", "missing_criteria_key"
            if canonical(args[k]) != canonical(v):
                return False, f"criteria 键 {k!r} 值不等: 期望 {v!r} 实得 {args[k]!r}", "value_mismatch"
        allowed = opt.get(g.get("tool") or "", set())
        forbidden = set(c.get("forbid_args") or [])
        for k in args:
            if k in (g.get("args") or {}):
                continue
            if k in forbidden:
                return False, f"多给禁止参数 {k!r}", "forbidden_arg"
            if k not in allowed:
                return False, f"多给注册表未声明的参数 {k!r}", "undeclared_extra"
        return True, "策略等价（criteria 全对，多给的均为已声明可选）", ""

    # ── 其余三类：H4 原双条件 ────────────────────────────────────────
    score_ok, why = SCORERS[typ](resp, c)
    eq = canonical(canon_answer(t, resp)) == canonical(canon_answer(t, good_of(t)))
    return bool(score_ok and eq), why, ("" if score_ok and eq else
                                        ("score_fail" if not score_ok else "not_equivalent"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="evals/frozen/mc4_probe_v1")
    ap.add_argument("--out", default=None, help="默认 <corpus>/teacher_fill.jsonl")
    ap.add_argument("--manifest", default=None, help="默认 <corpus>/teacher_fill.manifest.json")
    ap.add_argument("--model", default="deepseek-v4-flash")
    ap.add_argument("--samples", type=int, default=DEFAULT_R, help=f"每题采样次数（默认 {DEFAULT_R}）")
    ap.add_argument("--dry-run", action="store_true", help="只算题面与调用数，⛔ 不花钱")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 条（0=全部）")
    ap.add_argument("--types", default="", help="只跑这些类型（逗号分隔，空=全部）")
    ap.add_argument("--allow-peak", action="store_true",
                    help="确需在峰时跑时放行（2026-10-23 加，见 evals/_quiet_hours.py）")
    a = ap.parse_args()
    R = max(1, a.samples)

    cdir = (ROOT / a.corpus).resolve() if not pathlib.Path(a.corpus).is_absolute() \
        else pathlib.Path(a.corpus)
    tasks = {t["id"]: t for t in
             (json.loads(l) for l in (cdir / "tasks.jsonl").read_text(encoding="utf-8").splitlines())}
    yhard = {y["id"]: y["y_hard"] for y in
             (json.loads(l) for l in (cdir / "y_hard.jsonl").read_text(encoding="utf-8").splitlines())}
    assert set(tasks) == set(yhard), "tasks/y_hard 的 id 集合不一致"

    ids = [t["id"] for t in tasks.values()]
    if a.types:
        keep = {x.strip() for x in a.types.split(",") if x.strip()}
        ids = [i for i in ids if tasks[i]["type"] in keep]
    if a.limit:
        ids = ids[:a.limit]
    print(f"corpus = {cdir}")
    print(f"任务 {len(ids)} × R={R} = **{len(ids) * R} 次调用**（模型 {a.model}；⚠ 花钱）")
    if not a.dry_run:                       # --dry-run ⛔ 不花钱 ⇒ 不受静默时段约束
        rc = gate(a.allow_peak, len(ids) * R, who="_mc4_teacher_fill(%s)" % a.corpus)
        if rc is not None:
            return rc

    # ⑤ 先证明 y_hard == good_of（本脚本的前提，⛔ 不假设）
    bad = [i for i in ids if canonical(canon_answer(tasks[i], yhard[i]))
           != canonical(canon_answer(tasks[i], good_of(tasks[i])))]
    if bad:
        print("⛔ y_hard 与 good_of(task) 不等价 ⇒ 前提不成立，停：", bad[:5])
        return 2

    if a.dry_run:
        tot = sum(len(build_prompt(tasks[i])) for i in ids) * R
        print(f"✅ dry-run：题面共 {tot} 字符（含 ×{R} 次采样），"
              f"单次最长 {max(len(build_prompt(tasks[i])) for i in ids)} ⇒ 未调用，⛔ 未花钱")
        return 0

    key = _key()
    if not key:
        print("⛔ 无 DEEPSEEK_API_KEY")
        return 3

    opt = optional_params()
    need = R // 2 + 1                      # ⭐ B：多数票（5 ⇒ 3）
    rows, t0 = [], time.time()
    for n, i in enumerate(ids, 1):
        t = tasks[i]
        p = build_prompt(t)
        votes, fails = 0, {}
        canon_seen: list[str] = []
        for _ in range(R):
            raw = ask(key, p, a.model)
            resp = parse_json_reply(raw)
            ok, why, fc = judge(t, resp, opt)
            votes += int(ok)
            if not ok and fc:
                fails[fc] = fails.get(fc, 0) + 1
            canon_seen.append(canonical(canon_answer(t, resp)) if resp is not None else "<非 JSON>")
        modal = max(set(canon_seen), key=canon_seen.count)
        accepted = votes >= need
        rows.append({
            "id": i, "type": t["type"], "R": R, "need": need,
            "accept_votes": votes, "score_pass": votes, "eq": accepted,
            "adopted": accepted,
            "why": "ok" if accepted else f"{votes}/{R} 未过多数票: {fails}",
            "target_source": "good_of" if t["type"] in RULE_TARGET_TYPES else "teacher",
            "teacher_final": (resp if (accepted and t["type"] not in RULE_TARGET_TYPES) else None),
            "distinct_canonical_count": len(set(canon_seen)),
            "modal_count": canon_seen.count(modal),
            "agreement_rate": round(canon_seen.count(modal) / R, 4),
            "failure_reasons": fails,
            "raw_chars": len(raw) if R else 0,
        })
        print(f"  [{n}/{len(ids)}] {i:<12} {t['type']:<9} votes={votes}/{R} "
              f"distinct={len(set(canon_seen))} accept={int(accepted)}"
              + ("" if accepted else f"  <- {fails}"), flush=True)

    # ⑦ 类型级门槛：**只在 n ≥ FLOOR_MIN_N/类 上生效**（第 22 轮 Q2）
    rate = {ty: [r for r in rows if r["type"] == ty] for ty in TYPES}
    cut, skipped = [], []
    for ty, rs in rate.items():
        if not rs:
            continue
        if len(rs) < FLOOR_MIN_N:
            skipped.append((ty, len(rs)))
            continue
        if (sum(r["adopted"] for r in rs) / len(rs)) < ADOPT_FLOOR:
            cut.append(ty)
    for ty, nn in skipped:
        print(f"⚠ 第22轮Q2：类型 {ty} 只有 n={nn} < {FLOOR_MIN_N} ⇒ **不触发整类清零**（n=8 误杀率 32.1%）")
    if cut:
        for r in rows:
            if r["type"] in cut:
                r["adopted"], r["teacher_final"] = False, None
        print(f"⚠ H4⑦：类型 {cut} 采纳率 < {ADOPT_FLOOR}（n ≥ {FLOOR_MIN_N}）⇒ 该类型整体不接入")

    # ⑦ 设红检查：任何 teacher 答案进了「规则目标」类 ⇒ fail
    for r in rows:
        if r["target_source"] == "good_of" and r["teacher_final"] is not None:
            raise SystemExit(f"⛔ {r['id']}：规则目标类却带着老师的答案 ⇒ 第22轮D 被破坏")

    out = pathlib.Path(a.out) if a.out else (cdir / "teacher_fill.jsonl")
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                   encoding="utf-8")

    # Q3：一致性元数据落 manifest（⛔ 不进 SFT 输入/目标）
    man = pathlib.Path(a.manifest) if a.manifest else (cdir / "teacher_fill.manifest.json")
    per_type = {}
    for ty in TYPES:
        rs = rate[ty]
        if not rs:
            continue
        per_type[ty] = {
            "n": len(rs), "adopted": sum(r["adopted"] for r in rs),
            "adopt_rate": round(sum(r["adopted"] for r in rs) / len(rs), 4),
            "mean_agreement": round(sum(r["agreement_rate"] for r in rs) / len(rs), 4),
            "floor_applied": len(rs) >= FLOOR_MIN_N,
            "cut": ty in cut,
        }
    man.write_text(json.dumps({
        "corpus": str(cdir), "model": a.model, "temperature": 0, "R": R, "need": need,
        "n_tasks": len(rows), "calls": len(rows) * R,
        "floor": ADOPT_FLOOR, "floor_min_n": FLOOR_MIN_N,
        "rule_target_types": list(RULE_TARGET_TYPES),
        "per_type": per_type,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    print()
    print("=" * 72)
    for ty in TYPES:
        rs = rate[ty]
        if not rs:
            continue
        tag = "  ⛔ 整体不接入" if ty in cut else (
            f"  ⚠ n={len(rs)} < {FLOOR_MIN_N} ⇒ 门未生效" if len(rs) < FLOOR_MIN_N else "")
        print(f"  {ty:<9} 采纳 {sum(r['adopted'] for r in rs)}/{len(rs)}"
              f"  均值一致率 {sum(r['agreement_rate'] for r in rs)/len(rs):.2f}{tag}")
    tot_adopt = sum(r["adopted"] for r in rows)
    src = "absent" if tot_adopt == 0 else f"deepseek:{a.model}"
    print(f"  合计 {tot_adopt}/{len(rows)} 采纳 ⇒ teacher_answer_source = {src}")
    print(f"  用时 {time.time()-t0:.0f}s · 落盘 {out.name} + {man.name}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
