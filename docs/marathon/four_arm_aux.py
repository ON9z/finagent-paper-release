# -*- coding: utf-8 -*-
"""四臂语料的 **aux 两份件**（`y_hard.jsonl` / `train_prompts.jsonl`）—— CPU · 确定性 · 只写臂目录。

═══ 它自己声明的规矩（准则 19：改它/断言它之前先读这段）═══
· **为什么存在**：`scripts/mc4_qlora_train.load_corpus` 要求**三份件** id 集合相等
  （`tasks.jsonl` / `y_hard.jsonl` / `train_prompts.jsonl`），且
  `train_prompts[id] == evals/run.py:build_prompt(task)` **逐字节相等**（准则 32）。
  而 `docs/marathon/four_arm_corpus.py` 只产 `tasks.jsonl` ——
  ⇒ 2026-10-17 实测：把 `arms_L0` 喂给 `T.load_corpus` 直接
  `⛔ 缺件 logs\\tmp\\_mc4\\arms_L0\\y_hard.jsonl` ⇒ **四臂链的第一条训练命令会当场死**。
· **输入（全部只读）**：`logs/tmp/_mc4/arms_L{0,16,31,48}/tasks.jsonl`
  + `logs/tmp/_mc4/magnet_corpus_v2/{y_hard,train_prompts}.jsonl`（**冻结源**）。
· **口径**：四臂只是同一批 1212 行的**重排**（`rows_sha` 四臂全等）⇒
  `id → y_hard` 与 `id → prompt` 的映射**与臂无关** ⇒ aux 直接取冻结源的值，
  ⛔ **不重新推导**（重新推导会引入第二个生产者，且若 `good_of` 漂了会静默换掉训练目标）。
  ⭐ 但**不盲抄**：每条当场复核 ① id 集合 == 源 ② `源 prompt == build_prompt(臂内 task)`
  ③ `SCORERS[type](源 y_hard, criteria)` 判绿。
· **顺序**：按**本臂** `tasks.jsonl` 的行序写出（`load_corpus` 按 tasks 顺序建 dict，
  aux 的序不影响训练；按本臂序写只是让目录自洽、便于人读）。
· **产物**：`arms_L{L}/{y_hard,train_prompts}.jsonl` + `logs/tmp/_mc4/arms_aux_manifest.json`
  （⭐ 单独一份 manifest —— ⛔ 不改 `arms_manifest.json`，它归 `four_arm_corpus.py` 所有）。
· ⛔ 不占 GPU · ⛔ 不改冻结件 · ⛔ 不重写 tasks.jsonl。

═══ 自证（准则 10：已知坏必须红，且已知该绿必须绿）═══
`--selftest` 在**临时目录**里喂：
  clean（真臂拷贝）必须全绿 · prompt_drift · id_missing · yhard_bad
必须各自红在**指定那一条**断言上。⛔ 不写任何真臂目录。

rc：0 = 四臂 aux 已落盘且复核全过 · 1 = 自检失败 · 2 = 输入/口径不成立（⛔ 不写盘）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "evals"))
from run import build_prompt, SCORERS  # noqa: E402  （生产者原样 · ⛔ 不另写 builder）

BASE = ROOT / "logs" / "tmp" / "_mc4"
SRC = BASE / "magnet_corpus_v2"
ARMS = [0, 16, 31, 48]
N_ROWS = 1212


SCHEMA_FAIL_MARK = "取工具 schema 失败"      # evals/run.py:build_prompt 的**降级串**（缺 structlog 等依赖时）


def _require_real_schema() -> None:
    """⭐ 2026-10-17 实测：`build_prompt` 在**缺依赖的解释器**里会**静默降级**成
    「（取工具 schema 失败：…）」——题面长度 993 → 120 字节，而**错的那份看起来也像正常文本**
    （准则 20：隐患被一个默认值挡着）。⇒ 本件先自证「我这条 python 能取到真 schema」，
    ⛔ 否则后面所有 prompt 比较都是拿坏量具量好对象。
    """
    d = BASE / "arms_L0"
    if not (d / "tasks.jsonl").exists():
        return
    sample = _jsonl(d / "tasks.jsonl")[0]
    if SCHEMA_FAIL_MARK in build_prompt(sample):
        raise SystemExit(
            "⛔ 当前解释器缺依赖：build_prompt 降级成「%s」⇒ 题面与冻结件不可比。\n"
            "   用训练同一个 venv 跑：C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
            % SCHEMA_FAIL_MARK)


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def _idmap(rows: list[dict], key: str) -> dict:
    out = {}
    for r in rows:
        if r["id"] in out:
            raise SystemExit("⛔ 源件里 id 重复：%s" % r["id"])
        out[r["id"]] = r[key]
    return out


def build_aux(arm_dir: Path, src_ys: dict, src_pr: dict) -> tuple[list, list, list[str]]:
    """→ (ys, pr, problems)。problems 非空 ⇒ ⛔ 不许写。"""
    problems: list[str] = []
    tasks = _jsonl(arm_dir / "tasks.jsonl")
    ids = [t["id"] for t in tasks]
    if len(ids) != N_ROWS:
        problems.append("行数 %d != %d" % (len(ids), N_ROWS))
    if len(set(ids)) != len(ids):
        problems.append("臂内 id 重复")
    if set(ids) != set(src_ys):
        problems.append("id 集合与源 y_hard 不等（差 %d / %d）"
                        % (len(set(ids) - set(src_ys)), len(set(src_ys) - set(ids))))
    if set(ids) != set(src_pr):
        problems.append("id 集合与源 train_prompts 不等")
    ys, pr = [], []
    for t in tasks:
        i = t["id"]
        if i not in src_ys or i not in src_pr:
            continue
        want = build_prompt(t)                      # ⭐ 生产者原样
        if src_pr[i] != want:
            problems.append("%s：源 prompt != build_prompt(task)（冻结件漂了？）" % i)
        ok, why = SCORERS[t["type"]](src_ys[i], t["criteria"])
        if not ok:
            problems.append("%s：源 y_hard 被判红（%s）" % (i, why))
        ys.append({"id": i, "y_hard": src_ys[i]})
        pr.append({"id": i, "prompt": want})
    return ys, pr, problems


def _write_jsonl(p: Path, rows: list[dict]) -> None:
    # ⚠ 与 `_emit_v2_aux.py` 同一写者口径：不 sort_keys（键序 == 训练目标键序）、
    #   newline="\n"（⛔ Windows 的 write_text 会把 \n 翻成 \r\n）
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def emit(arm_dir: Path, ys, pr) -> dict:
    _write_jsonl(arm_dir / "y_hard.jsonl", ys)
    _write_jsonl(arm_dir / "train_prompts.jsonl", pr)
    # ⭐ 读回复核（准则 32：写下的那一份 == 打算写的那一份）
    back_ys = _idmap(_jsonl(arm_dir / "y_hard.jsonl"), "y_hard")
    back_pr = _idmap(_jsonl(arm_dir / "train_prompts.jsonl"), "prompt")
    assert back_ys == {r["id"]: r["y_hard"] for r in ys}, "⛔ 读回 y_hard 不一致"
    assert back_pr == {r["id"]: r["prompt"] for r in pr}, "⛔ 读回 train_prompts 不一致"
    return {"y_hard.jsonl": _sha(arm_dir / "y_hard.jsonl"),
            "train_prompts.jsonl": _sha(arm_dir / "train_prompts.jsonl")}


# ══════════════════════════════════════════════════════════════════════
def selftest() -> int:
    _require_real_schema()
    src_ys = _idmap(_jsonl(SRC / "y_hard.jsonl"), "y_hard")
    src_pr = _idmap(_jsonl(SRC / "train_prompts.jsonl"), "prompt")
    fails = []

    def report(name, want_red, red, why, must=None):
        ok = (red == want_red) and (must is None or any(must in w for w in why))
        print("  %s %-14s 期望=%s 实得=%s%s" % ("✅" if ok else "❌", name,
              "红" if want_red else "绿", "红" if red else "绿",
              "" if not why else "  ← " + " | ".join(why[:2])))
        if not ok:
            fails.append(name)

    tmp = Path(tempfile.mkdtemp(prefix="fourarm_aux_st_"))
    try:
        clean = tmp / "arms_L0"
        clean.mkdir()
        shutil.copyfile(BASE / "arms_L0" / "tasks.jsonl", clean / "tasks.jsonl")

        def run(d, ys=src_ys, pr=src_pr):
            return build_aux(d, ys, pr)

        print("[SELFTEST] ① 先喂【干净】—— 必须全绿（⛔ 只喂坏的一半会让自检杀光真样本）")
        _, _, p = run(clean)
        report("clean", False, bool(p), p)

        print("[SELFTEST] ② 再喂【已知坏】—— 每条都必须红，且红在【指定那一条】上")
        # ⚠ id 从臂里现取（⛔ 不写死 —— 我第一版写死了 `hr_cl_0001`，那是**另一把尺**的 id ⇒ KeyError）
        tid = _jsonl(clean / "tasks.jsonl")[0]["id"]
        pr2 = dict(src_pr)
        pr2[tid] = pr2[tid] + " "
        _, _, p = run(clean, pr=pr2)
        report("prompt_drift", True, bool(p), p, must="prompt != build_prompt")

        ys2 = dict(src_ys)
        ys2.pop(tid)
        _, _, p = run(clean, ys=ys2)
        report("id_missing", True, bool(p), p, must="id 集合")

        ys3 = dict(src_ys)
        ys3[tid] = {"labels": ["不存在的标签"]}
        _, _, p = run(clean, ys=ys3)
        report("yhard_bad", True, bool(p), p, must="源 y_hard 被判红")

        # 写盘 + 读回：写下的必须就是打算写的那份
        ys, pr, p = run(clean)
        assert not p, p
        man = emit(clean, ys, pr)
        got = _idmap(_jsonl(clean / "y_hard.jsonl"), "y_hard")
        report("roundtrip", False, got != src_ys, [])
        assert set(man) == {"y_hard.jsonl", "train_prompts.jsonl"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    if fails:
        print("SELFTEST FAIL：%s" % fails)
        return 1
    print("SELFTEST PASS —— 3 条已知坏全红（各自红在指定断言上）+ 干净/读回全绿")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="只校验，不写盘")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    _require_real_schema()
    src_ys = _idmap(_jsonl(SRC / "y_hard.jsonl"), "y_hard")
    src_pr = _idmap(_jsonl(SRC / "train_prompts.jsonl"), "prompt")
    print("[IN] 源 %s  ids=%d" % (SRC.relative_to(ROOT), len(src_ys)))

    plan = {}
    bad = 0
    for L in ARMS:
        d = BASE / ("arms_L%d" % L)
        if not (d / "tasks.jsonl").exists():
            print("⛔ 缺臂 %s ⇒ 先跑 four_arm_corpus.py" % d)
            return 2
        ys, pr, problems = build_aux(d, src_ys, src_pr)
        if problems:
            bad += 1
            print("[L=%-2d] ❌ %d 条问题：" % (L, len(problems)))
            for x in problems[:5]:
                print("   ·", x)
        else:
            print("[L=%-2d] ✅ 复核过：ids=%d · prompt 逐字节 · y_hard 判绿" % (L, len(ys)))
        plan[L] = (ys, pr)
    if bad:
        print("RESULT: ⛔ 有臂复核不过 ⇒ 一件都不写（⛔ 半套 aux 比没有更误导）")
        return 2
    if a.dry_run:
        print("[DRY-RUN] 不写盘。")
        return 0

    man = {"source": str(SRC.relative_to(ROOT)), "arms": {}}
    for L in ARMS:
        d = BASE / ("arms_L%d" % L)
        man["arms"][str(L)] = emit(d, *plan[L])
        print("[OUT] L=%-2d y_hard=%s… train_prompts=%s…"
              % (L, man["arms"][str(L)]["y_hard.jsonl"][:12],
                 man["arms"][str(L)]["train_prompts.jsonl"][:12]))
    mp = BASE / "arms_aux_manifest.json"
    mp.write_bytes((json.dumps(man, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print("[MANIFEST] %s" % mp.relative_to(ROOT))
    print("RESULT: ARMS AUX BUILT (rc=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
