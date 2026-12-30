# -*- coding: utf-8 -*-
"""MC-4 模板级重叠测量 —— 把 MANIFEST 里 `heldout_template: "unverified"` 变成【实测的一个数】。

⭐ 为什么需要它（2026-10-10 · 顾问第 26 轮 Q4）：
    语料侧自带 `skeleton_id`（如 `sk_tc_mkt`），**尺子侧没有** ⇒ MANIFEST 里那句
    `skeleton_keys_train: 27 vs skeleton_keys_203: 158 / 交集 empty` 比的是**两个不同口径的模板**
    ⇒ 它证明不了「模板级不重叠」。本工具对**两侧 input** 施加**同一套**签名函数，令比较同口径。

模板签名 T(task) = 对 `input` 规范化（⛔ 只读，⛔ 不碰 frozen 尺子）：
    空白归一 · 小写 · URL/email/UUID→<ID> · ASCII 引号内串→<S> · 数字→<N>
变体：
    · 默认        —— 保留契约词（工具名 / 标签名 / 字段名）
    · --mask-tools —— 再掩码注册表工具名 ⇒ 「新工具名泛化」的**上界**

输出（stdout + JSON）：
    · 每类 `instance_overlap`、`template_overlap = |T_eval ∩ T_corpus| / |T_eval|`
    · 反向 `|T_corpus ∩ T_eval| / |T_corpus|`
    · 冲突模板样例（前若干条）

用法：
    C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 \
        scripts/mc4_template_overlap.py --eval evals/frozen/tool_contract_v1/tasks.jsonl \
        --corpus evals/frozen/mc4_corpus_v1/tasks.jsonl [--mask-tools] [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
from collections import defaultdict

RE_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
RE_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
RE_DQ = re.compile(r'"[^"]*"')
RE_SQ = re.compile(r"'[^']*'")
RE_NUM = re.compile(r"\d+(?:\.\d+)?")


def load_tools() -> set[str]:
    """注册表里的工具名（用于 --mask-tools）。读不到就返回空集（⛔ 不静默造名）。"""
    for p in ("evals/frozen/mc4_corpus_v1/skeleton_registry.json",
              "evals/frozen/mc4_corpus_v1/slot_pool_v1.json"):
        f = pathlib.Path(p)
        if not f.exists():
            continue
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        names: set[str] = set()

        def walk(x):
            if isinstance(x, dict):
                for k, v in x.items():
                    if k in ("tool", "name", "tool_name") and isinstance(v, str):
                        names.add(v)
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(j)
        if names:
            return names
    return set()


def template_sha(text: str, tools: set[str], mask_tools: bool) -> str:
    s = re.sub(r"\s+", " ", text or "").strip().lower()
    s = RE_URL.sub("<ID>", s)
    s = RE_EMAIL.sub("<ID>", s)
    s = RE_UUID.sub("<ID>", s)
    if mask_tools:
        for t in sorted(tools, key=len, reverse=True):
            s = s.replace(t.lower(), "<TOOL>")
    s = RE_DQ.sub("<S>", s)
    s = RE_SQ.sub("<S>", s)
    s = RE_NUM.sub("<N>", s)
    return s


def read_rows(path: str) -> list[dict]:
    out = []
    for ln in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        if ln.strip():
            out.append(json.loads(ln))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", required=True)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--mask-tools", action="store_true")
    ap.add_argument("--json", default=None)
    ap.add_argument("--show", type=int, default=8)
    a = ap.parse_args()

    tools = load_tools()
    ev = read_rows(a.eval)
    co = read_rows(a.corpus)

    T_ev = {t["id"]: template_sha(t.get("input", ""), tools, a.mask_tools) for t in ev}
    T_co = {t["id"]: template_sha(t.get("input", ""), tools, a.mask_tools) for t in co}

    ev_by_type: dict[str, list[str]] = defaultdict(list)
    for t in ev:
        ev_by_type[t["type"]].append(T_ev[t["id"]])
    co_by_type: dict[str, list[str]] = defaultdict(list)
    for t in co:
        co_by_type[t["type"]].append(T_co[t["id"]])

    all_co = set(T_co.values())
    all_ev = set(T_ev.values())

    # 实例级：同一 type 内 id 不可直接比（命名空间不同） ⇒ 只报模板级
    report = {"mask_tools": a.mask_tools, "eval": a.eval, "corpus": a.corpus,
              "n_eval": len(ev), "n_corpus": len(co),
              "template_distinct_eval": len(all_ev),
              "template_distinct_corpus": len(all_co),
              "intersection_all": len(all_ev & all_co),
              "per_type": {}}

    print(f"=== 模板签名重叠（mask_tools={a.mask_tools}）===")
    print(f"  eval   {len(ev):>4} 题 / {len(all_ev):>4} 个不同模板")
    print(f"  corpus {len(co):>4} 题 / {len(all_co):>4} 个不同模板")
    print(f"  全体交集 = {len(all_ev & all_co)} 个模板")
    print()
    tot_ev_t, tot_hit = 0, 0
    for ty in sorted(set(list(ev_by_type) + list(co_by_type))):
        te = ev_by_type.get(ty, [])
        tc = set(co_by_type.get(ty, []))
        hit = [x for x in te if x in tc]
        ov = (len(hit) / len(te)) if te else 0.0
        rev = (len([x for x in tc if x in set(te)]) / len(tc)) if tc else 0.0
        tot_ev_t += len(te)
        tot_hit += len(hit)
        report["per_type"][ty] = {
            "n_eval": len(te), "n_corpus": len(co_by_type.get(ty, [])),
            "template_hits": len(hit), "template_overlap": round(ov, 4),
            "reverse_overlap": round(rev, 4)}
        print(f"  {ty:<10} eval={len(te):>3} corpus={len(co_by_type.get(ty,[])):>3} "
              f"命中模板={len(hit):>3}  forward={ov:6.1%}  reverse={rev:6.1%}")
        if hit and a.show:
            for h in hit[:a.show]:
                print(f"      ⚠ 撞模板: {h[:110]}")

    ov_all = (tot_hit / tot_ev_t) if tot_ev_t else 0.0
    report["overall_forward"] = round(ov_all, 4)
    print()
    print(f"  ⇒ 整体 forward 模板重叠 = {ov_all:.2%}  ({tot_hit}/{tot_ev_t})")
    verdict = ("模板级与尺子【不重叠】" if tot_hit == 0
               else f"⚠ 有 {tot_hit} 题与语料【共享模板】⇒ 记忆风险活跃")
    print(f"  ⇒ 判据：{verdict}")

    if a.json:
        pathlib.Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.json).write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
        print(f"  ✅ JSON 落盘 {a.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
