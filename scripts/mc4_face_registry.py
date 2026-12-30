# -*- coding: utf-8 -*-
"""mc4_face_registry · 把「面」从磁盘扫成机器可读的登记表

⭐ 存在的理由（RULER-SPEC-20261106 §10.2-1）：主尺不是一个分数，是一个准入机制。
   准入机制要有**登记表**，否则「哪个面能判什么」只能靠人记，而人会记错
   （2026-11-06 实伤：我把 D-B 记成 `Q vs Gp`，真值是 `Q vs I`，见该文档 §8）。

⚠ 本脚本**只登记事实**，⛔ 不下判决：
   `eligible` 一律留 null ——「过没过 G1..G8」必须由**逐面的执行器/审计**填，
   ⛔ 不许由这里猜（S-a 对「可算」失明，见 §10.2.1）。

输出：JSON（默认 stdout），每面一条。
零依赖 · 只读 · 不写 evals/frozen/**。
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path("evals/frozen")
NUM_TOK = re.compile(r"^-?\d+(?:\.\d+)?$")
NUMIN = re.compile(r"-?\d+(?:\.\d+)?")


def _vals(x):
    if isinstance(x, dict):
        return list(x.values())
    if isinstance(x, list):
        return x
    return [x] if x is not None else []


def gold_strings(crit) -> list[str]:
    """从 criteria 取金标字符串。字段名由 criteria 自己声明（⛔ 不按位置猜）。"""
    out: list[str] = []
    if not isinstance(crit, dict):
        return out
    for f in ("fields", "args", "args_any"):
        for v in _vals(crit.get(f) or {}):
            for y in (v if isinstance(v, list) else [v]):
                if isinstance(y, (str, int, float)):
                    out.append(str(y))
    for f in ("label", "labels"):
        for y in _vals(crit.get(f)):
            for z in (y if isinstance(y, list) else [y]):
                if isinstance(z, (str, int, float)):
                    out.append(str(z))
    return out


def present(gold: str, text: str) -> bool:
    """数字按整词边界匹配（子串会让 3.94 命中 13.94）。"""
    g = gold.replace(",", "").strip()
    if not g:
        return False
    if NUM_TOK.match(g):
        return re.search(r"(?<![\d.])" + re.escape(g) + r"(?![\d.])", text) is not None
    return g in text


def copy_screen(tasks: list[dict]) -> dict:
    """S-a：金标是否逐字出现在题面里。⚠ 只对 extract/fm 且非数值表输入有定义。"""
    idx = [i for i, t in enumerate(tasks) if str(t.get("type")) in ("extract", "fm")]
    if not idx:
        return {"applicable": False, "why": "无 extract/fm 题"}
    med_nums = sorted(len(NUMIN.findall(str(tasks[i].get("input") or ""))) for i in idx)[len(idx) // 2]
    if med_nums > 20:
        return {"applicable": False, "why": "数值表输入：答案本就落在表内取值范围"}
    labs = set()
    for i in idx:
        c = tasks[i].get("criteria") or {}
        for f in ("label", "labels"):
            for v in _vals(c.get(f)):
                for z in (v if isinstance(v, list) else [v]):
                    labs.add(str(z))
    if 0 < len(labs) <= 5:
        return {"applicable": False, "why": "标签词表 ≤5：任何标签都能命中任何题面"}
    gs = [gold_strings(tasks[i].get("criteria")) for i in idx]
    tx = [str(tasks[i].get("input") or "") for i in idx]
    n = len(idx)

    def rate(shift: int) -> tuple[int, int]:
        h = tot = 0
        for j in range(n):
            g = gs[j] if shift == 0 else gs[(j + shift) % n]
            if not g:
                continue
            tot += 1
            if all(present(x, tx[j]) for x in g):
                h += 1
        return h, tot

    h0, t0 = rate(0)
    if not t0:
        return {"applicable": False, "why": "无金标字段"}
    base = sum(rate(k)[0] / max(1, rate(k)[1]) for k in (1, 7, 31)) / 3
    return {
        "applicable": True,
        "n": n,
        "hit_rate": round(h0 / t0, 4),
        "baseline": round(base, 4),
        "excess": round(h0 / t0 - base, 4),
        "verdict_candidate": "抄写面" if h0 / t0 - base >= 0.15 else "非抄写",
        "⚠": "候选，⛔ 非判决",
    }


TASK_PRIORITY = ("tasks.jsonl", "confirm_tasks.jsonl", "test.jsonl")


def pick_task_file(d: pathlib.Path) -> pathlib.Path | None:
    for name in TASK_PRIORITY:
        if (d / name).exists():
            return d / name
    cands = [p for p in sorted(d.glob("*.jsonl")) if "gold" not in p.name and "y_hard" not in p.name]
    return max(cands, key=lambda p: p.stat().st_size) if cands else None


def scan_face(d: pathlib.Path) -> list[dict]:
    """⚠ 一个**目录** = 一个面。目录里的其它 .jsonl 是附件，⛔ 不许各算一个面。"""
    out = []
    tf = pick_task_file(d)
    for f in ([tf] if tf else []):
        lines = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        bad = 0
        tasks = []
        for l in lines:
            try:
                tasks.append(json.loads(l))
            except Exception:
                bad += 1
        if not tasks:
            continue
        types: dict[str, int] = {}
        fams: dict[str, int] = {}
        for t in tasks:
            ty = str(t.get("type"))
            types[ty] = types.get(ty, 0) + 1
            fam = t.get("sub_axis") or t.get("skeleton_id")
            if fam:
                fams[str(fam)] = fams.get(str(fam), 0) + 1
        pfield = "input" if "input" in tasks[0] else ("prompt" if "prompt" in tasks[0] else None)
        n_crit = sum(1 for t in tasks if isinstance(t.get("criteria"), dict))
        gold = sum(len(gold_strings(t.get("criteria"))) for t in tasks)
        role = "corpus" if ("corpus" in d.name or "train" in d.name) else "eval"
        aux = sorted(p.name for p in d.glob("*.jsonl") if p != f)
        rec = {
            "face": d.name,
            "task_file": str(f).replace("\\", "/"),
            "aux_files": aux,
            "role": role,
            "n": len(tasks),
            "bad_lines": bad,
            "task_types": types,
            "families": fams or None,
            "prompt_field": pfield,
            "n_with_criteria": n_crit,
            "n_gold_strings": gold,
            "silent": False,          # G1/§1 要的「构念覆盖」需要 ≥2 类动作
            # ⚠ 只在 4 类动作词表内判「单类」；词表外的 type（如 composed 的 C1/C2/C3）
            #    可能是三种不同操作 ⇒ 判不了 ⇒ 留 None，⛔ 不许兜成 True/False。
            "g8_single_action": (
                len([k for k, v in types.items() if v and k in ("tool_call", "extract", "classify", "format")]) < 2
                if any(k in ("tool_call", "extract", "classify", "format") for k in types)
                else None
            ),
            "eligible": None,         # ⛔ 本脚本不判 —— 由逐面审计填
            "copy_screen": copy_screen(tasks),
        }
        out.append(rec)
    return out


def main() -> None:
    if not ROOT.exists():
        print("⛔ 找不到 evals/frozen", file=sys.stderr)
        raise SystemExit(2)
    faces = []
    for d in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        faces.extend(scan_face(d))
    if not faces:
        print("⛔ 一个面都没扫到（空结果不等于不存在，先核路径）", file=sys.stderr)
        raise SystemExit(2)
    doc = {"generated_by": "scripts/mc4_face_registry.py", "n_faces": len(faces), "faces": faces}
    json.dump(doc, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
