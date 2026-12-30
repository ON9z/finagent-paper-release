# -*- coding: utf-8 -*-
"""判决面的**自动消费者**：把 readout 的 `floor_ok` / `UNJUDGED` 变成 rc。

存在的理由（本仓实测，2026-10-31）：
    `_r1_chain_20261031.py:184-186` 只写 `say("[name] ⚠ 非零…")`，
    全件**一处都没有**读 `.readout.json` 的 `floor_ok` / `UNJUDGED`。
⇒ 判定写进 JSON 了，但没有任何东西看它 —— 这就是「接线 ≠ 生效」在判决面上的形态。
   本件把「有没有地板」「有没有臂被判 UNJUDGED」变成**进程退出码**，并落一份判决文件。

⛔ 本件**只读**：不改 `_ablation_readout_*` / `_posp_readout_*` / `_r1_chain_*`
   （它们或正被收尾链调用，或按裁定排队）。⛔ 不猜字段名：每件的顶层键**先原样打印再读**。

用法：
    python -X utf8 scripts/mc4_readout_verify.py                     # 扫默认根（⚠ 会落判决）
    python -X utf8 scripts/mc4_readout_verify.py --root D [--root E] # 指定根（可重复）
    python -X utf8 scripts/mc4_readout_verify.py --no-emit           # 只判不落盘
    python -X utf8 scripts/mc4_readout_verify.py check [--verdict-dir D]
    python -X utf8 scripts/mc4_readout_verify.py selftest
    ⚠ 顶层与子命令**都接受** --root / --verdict-dir / --no-emit（2026-10-31 复核时补：
      它们原先只挂在子命令上 ⇒ 上面第 2、3 行**实测 rc=2**（`argument cmd: invalid choice`），
      而第 1 行不带 --no-emit ⇒ **每次裸调用都落判决**。见本节末「复核记录」。）

退出码（与 `mc4_verdict_io.check_face` 对齐 —— 落盘的判决读回来是同一个码）：
    0 = 全部有地板且无 UNJUDGED（并已落 readout 判决）
    5 = 判不了（地板未立 / 有臂 UNJUDGED / 地板未传导 / 字段互矛盾）
    6 = 一件都没扫到（入口条件不成立 ⇒ ⛔ 不是通过，只是没跑）
    7 = 有件无量（没有地板字段 / 没有逐臂 verdict）
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import pathlib
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
DEFAULT_ROOTS = [REPO / "logs/tmp/_mc4"]
DEFAULT_VERDICT_DIR = REPO / "logs/tmp/_mc4/_verdicts_20261031"
VERDICT_TOOL = REPO / "scripts/mc4_verdict_io.py"

# ── 判据域：声明的名字（⛔ 不许在代码里悄悄多认一种，也不许少认一种） ──
#     `ablation_readout_{tag}.json` 是 `_ablation_readout_20261031.py:142` 的**默认**落盘名，
#     它**不带** `.readout.json` 后缀 ⇒ 只扫后者会把它整件漏掉（准则 24：先列名字）。
PATTERNS = ("*.readout.json", "ablation_readout_*.json")

# 夹具：路径任一段以这些前缀开头 ⇒ 在**判据域之外**，单列打印（⛔ 不是静默丢弃）
FIXTURE_COMPONENT_PREFIXES = ("_selftest", "_feed")

# 地板字段：按声明顺序试；两个读数器各用各的名字（逐字取自它们自己的写盘处）
#   `_posp_readout_20261031.py:51`      out["gates"]["floor_ok"] = flips == 0
#   `_ablation_readout_20261031.py:99`  "gate2_noise_floor_ok": floor_ok
FLOOR_CANDIDATES = (("gates", "floor_ok"), ("gate2_noise_floor_ok",))

# 逐臂容器（两种读数器各一种）
ARM_CONTAINER_CANDIDATES = ("cells", "arms")


def _rel(p: pathlib.Path) -> str:
    try:
        return str(p.relative_to(REPO))
    except ValueError:
        return str(p)


def is_fixture(p: pathlib.Path, base: pathlib.Path | None = None) -> bool:
    """⚠ 只判 **base 以下** 的路径段：否则「根目录本身叫 `_selftest_*`」会把整棵树都判成夹具。"""
    try:
        parts = p.relative_to(base).parts if base is not None else p.parts
    except ValueError:
        parts = p.parts
    return any(part.startswith(FIXTURE_COMPONENT_PREFIXES) for part in parts)


def discover(roots) -> tuple[list[pathlib.Path], list[pathlib.Path], int]:
    """返回 (真实件, 夹具件, 命中数)。⛔ 不递归进不存在的根。"""
    seen: dict[pathlib.Path, pathlib.Path] = {}
    for r in roots:
        r = pathlib.Path(r)
        if not r.is_dir():
            continue
        for pat in PATTERNS:
            for p in sorted(r.rglob(pat)):
                seen.setdefault(p.resolve(), r.resolve())
    real, fixture = [], []
    for p in sorted(seen):
        (fixture if is_fixture(p, seen[p]) else real).append(p)
    return real, fixture, len(seen)


def outside_census(roots) -> tuple[list[pathlib.Path], int]:
    """域外同名件：⛔ 不进判据，但**必须被数到**（不静默丢）。
    返回 (域外的真实件, 域外的夹具件数 —— 只报数、不展开)。"""
    rootset = [pathlib.Path(r).resolve() for r in roots]
    out, n_fix = [], 0
    base = REPO / "logs/tmp"
    if not base.is_dir():
        return out, n_fix
    for pat in PATTERNS:
        for p in sorted(base.rglob(pat)):
            rp = p.resolve()
            if any(rp.is_relative_to(r) for r in rootset):
                continue
            if is_fixture(rp, base):
                n_fix += 1
            else:
                out.append(rp)
    return out, n_fix


def _get_path(obj, path: tuple):
    cur = obj
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return False, None
        cur = cur[k]
    return True, cur


def judge(p: pathlib.Path) -> tuple[int, str, dict]:
    """对一件 readout 下判决。返回 (码, 说明, 量)。⛔ 判不了 ≠ 通过。"""
    try:
        r = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        return 5, "文件不可解析：%s" % type(e).__name__, {}
    if not isinstance(r, dict):
        return 5, "顶层不是 object（keys 无法打印）", {}

    keys = list(r.keys())
    print("   TOPKEYS %s" % keys)          # ⭐ 先原样打印，再按名字取

    hits = []
    for path in FLOOR_CANDIDATES:
        ok, v = _get_path(r, path)
        if ok:
            hits.append((".".join(path), v))
    cand_txt = [ ".".join(x) for x in FLOOR_CANDIDATES ]
    if not hits:
        return 7, "没有地板字段（试过 %s）⇒ 有件无量，⛔ 判不了不是通过" % cand_txt, {"keys": keys}
    if len(hits) > 1:
        return 5, "地板字段出现 %d 处且口径不明：%r" % (len(hits), hits), {"keys": keys}
    fname, floor = hits[0]
    print("   FLOOR   %s = %r" % (fname, floor))
    if not isinstance(floor, bool):
        return 5, "%s=%r 不是 bool（⛔ 不能当「立住」）" % (fname, floor), {"keys": keys, "floor": floor}

    arms = None
    aname = None
    for c in ARM_CONTAINER_CANDIDATES:
        v = r.get(c)
        if isinstance(v, dict) and v:
            arms, aname = v, c
            break
    if arms is None:
        return 7, "没有非空的逐臂容器（试过 %s）⇒ 读不到 UNJUDGED 标记" % list(ARM_CONTAINER_CANDIDATES), \
                   {"keys": keys, "floor": floor}

    noverdict = [k for k, v in arms.items() if not (isinstance(v, dict) and "verdict" in v)]
    if noverdict:
        return 7, "臂缺 verdict 字段：%s" % noverdict[:5], {"keys": keys, "floor": floor}

    unj = [k for k, v in arms.items() if "UNJUDGED" in str(v.get("verdict"))]
    print("   ARMS    %s · %d 臂 · UNJUDGED %d 个%s"
          % (aname, len(arms), len(unj), ("：" + str(unj[:6])) if unj else ""))
    if floor is False and not unj:
        return 5, "地板未立却没有任何臂被标 UNJUDGED ⇒ 闸没传导到臂（比地板红更危险）", \
                   {"keys": keys, "floor": floor, "arms": len(arms)}
    if unj:
        return 5, "%d/%d 臂 UNJUDGED ⇒ 本件**不参与任何臂间对比**" % (len(unj), len(arms)), \
                   {"keys": keys, "floor": floor, "arms": len(arms), "unj": len(unj)}
    return 0, "%s %d 臂 · %s=True · 无 UNJUDGED" % (aname, len(arms), fname), \
               {"keys": keys, "floor": floor, "arms": len(arms), "unj": 0}


def _emit(verdict: str, rc: int, denom: int, quantities: dict, note: str,
          verdict_dir: pathlib.Path) -> int:
    """落判决 —— 走**同一个** `mc4_verdict_io.py emit`，⛔ 不另写一份格式。"""
    cmd = [sys.executable, "-X", "utf8", str(VERDICT_TOOL), "emit",
           "--face", "readout", "--verdict", verdict, "--rc", str(rc),
           "--denominator", str(denom),
           "--quantities", json.dumps(quantities, ensure_ascii=False),
           "--note", note, "--dir", str(verdict_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("   [emit] " + (r.stdout or "").strip())
    if r.returncode != 0:
        print("   [emit] ⛔ rc=%d\n%s" % (r.returncode, (r.stderr or "").strip()))
    return r.returncode


def scan(roots, verdict_dir: pathlib.Path, do_emit: bool = True) -> int:
    print("[patterns] %s" % (list(PATTERNS),))
    print("[fixture ] 路径任一段以 %s 开头 ⇒ 夹具，单列、不进判据域" % (list(FIXTURE_COMPONENT_PREFIXES),))
    print("[floor   ] 候选（按序）：%s" % ([ ".".join(x) for x in FLOOR_CANDIDATES ],))
    real, fixture, n_hits = discover(roots)

    if fixture:
        print("\n── 夹具（⛔ 不进判据域，仅列出，不静默丢）──")
        for p in fixture:
            print("   [fixture] %s" % _rel(p))

    outside, n_fix_out = outside_census(roots)
    if outside or n_fix_out:
        print("\n── 域外同名件（⛔ 不进判据域）──")
        for p in outside:
            print("   [outside] %s" % _rel(p))
        if n_fix_out:
            print("   [outside] 另有 %d 件夹具（名字以 %s 开头，未展开）"
                  % (n_fix_out, list(FIXTURE_COMPONENT_PREFIXES)))
        print("   ⚠ 要把它们纳入 ⇒ 显式加 --root；⛔ 不许因为它们影响本域判决")

    print("\n── 真实件 %d 件 ──" % len(real))
    if not real:
        print("   ⛔ 一件都没有 ⇒ 入口条件不成立 —— 这是「没跑」，⛔ 不是「通过」")
        print("\n[readout-verify] 命中 %d 件（全在夹具里）⇒ rc=6" % n_hits)
        if do_emit:
            # ⭐ 缺件时**不落判决**，并删掉旧件：否则昨天的 PASS 会冒充今天的结论
            stale = verdict_dir / "readout.json"
            if stale.exists():
                stale.unlink()
                print("   [emit] ⛔ 删掉陈旧判决 %s（今天的入口条件不成立）" % _rel(stale))
            print("   [emit] ⛔ 不落判决 ⇒ 读者会给 6（缺件），与本次 rc=6 同一个码")
        return 6

    rows = []
    for p in real:
        print("\n── %s" % _rel(p))
        code, why, q = judge(p)
        print("   rc=%d  %s" % (code, why))
        rows.append((p, code, why, q))

    first = next((c for _, c, _, _ in rows if c != 0), 0)
    n_clean = sum(1 for _, c, _, _ in rows if c == 0)
    print("\n[readout-verify] %d 件 · 干净 %d · 首个非 0 = %d ⇒ rc=%d"
          % (len(rows), n_clean, first, first))

    if do_emit:
        if first == 0:
            _emit("PASS", 0, len(rows),
                  {"files": len(rows), "clean": n_clean, "patterns": list(PATTERNS)},
                  "全部 readout 有地板且无臂 UNJUDGED", verdict_dir)
        else:
            verdict = {5: "UNJUDGED", 7: "NO_QUANTITY"}.get(first, "UNJUDGED")
            _emit(verdict, first, len(rows),
                  {"files": len(rows), "clean": n_clean, "patterns": list(PATTERNS),
                   "first_bad": _rel(rows[[c for _, c, _, _ in rows].index(first)][0])},
                  "首个非 0 = %d" % first, verdict_dir)
    return first


def cmd_check(a) -> int:
    spec = pathlib.Path(VERDICT_TOOL)
    r = subprocess.run([sys.executable, "-X", "utf8", str(spec), "check",
                        "--dir", str(a.verdict_dir), "--face", "readout"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print((r.stdout or "").rstrip())
    return r.returncode


# ───────────────────────────── selftest ─────────────────────────────
def _w(path: pathlib.Path, obj) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


def cmd_selftest(a) -> int:
    # ⚠ 名字以 `_selftest` 开头 ⇒ `is_fixture` 认得它（与仓里其它夹具同一套约定）
    root = REPO / "logs/tmp/_selftest_readout_verify_20261031"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)

    # 好件：两种读数器各一件（键名逐字取自各自的写盘处）
    good = root / "good"
    _w(good / "posp_good.readout.json",
       {"gates": {"floor_ok": True, "c1_all_pass": True},
        "cells": {"c1": {"verdict": "PASS"}, "c2": {"verdict": "≈ 无效应"}}})
    _w(good / "ablation_readout_demo.json",
       {"gate2_noise_floor_ok": True,
        "arms": {"A0": {"verdict": "仪器基线"}, "A1d": {"verdict": "≈ 无效应"}}})

    # 坏件：地板未立 + 臂 UNJUDGED
    bad = root / "bad"
    _w(bad / "posp_bad.readout.json",
       {"gates": {"floor_ok": False},
        "cells": {"c1": {"verdict": "PASS"}, "c2": {"verdict": "UNJUDGED（噪声地板未立）"}}})

    # 坏件：地板未立但**没有**任何臂被标 UNJUDGED（闸没传导）
    noprop = root / "no_propagation"
    _w(noprop / "abd.readout.json",
       {"gate2_noise_floor_ok": False,
        "arms": {"A0": {"verdict": "仪器基线"}, "A1d": {"verdict": "≈ 无效应"}}})

    # 坏件：没有地板字段
    nofloor = root / "no_floor"
    _w(nofloor / "x.readout.json", {"arms": {"A": {"verdict": "ok"}}})

    # 坏件：文件不可解析 ⇒ 5（2026-10-31 复核补：原自检没有这一格，
    #       而 `judge()` 里有一条 `return 5, "文件不可解析"` 从未被喂过靶 —— 准则 10）
    broken = root / "broken"
    broken.mkdir(parents=True)
    (broken / "y.readout.json").write_text("{not json", encoding="utf-8")

    # 正控：好件旁边放一个**夹具名**子目录（内含坏件）⇒ 仍须 rc=0（夹具不进判据域）
    withfix = root / "with_fixture"
    _w(withfix / "ok.readout.json",
       {"gates": {"floor_ok": True}, "cells": {"c1": {"verdict": "PASS"}}})
    _w(withfix / "_selftest_noise" / "bad.readout.json",
       {"gates": {"floor_ok": False}, "cells": {"c9": {"verdict": "UNJUDGED"}}})

    empty = root / "empty"
    empty.mkdir()

    def run(d: pathlib.Path, vd: pathlib.Path) -> int:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            return scan([d], vd, do_emit=True)

    cases = []
    vd_good = root / "_vd_good"
    rc_good = run(good, vd_good)
    emitted = (vd_good / "readout.json").exists()
    cases.append(("G 好件 ⇒ 0 且真的 emit", "0+emit", "%d+%s" % (rc_good, "emit" if emitted else "NOEMIT"),
                  rc_good == 0 and emitted))

    vd_bad = root / "_vd_bad"
    rc_bad = run(bad, vd_bad)
    cases.append(("B1 地板未立 + 臂 UNJUDGED ⇒ 5", 5, rc_bad, rc_bad == 5))

    rc_np = run(noprop, root / "_vd_np")
    cases.append(("B2 地板未立但无臂 UNJUDGED ⇒ 5", 5, rc_np, rc_np == 5))

    rc_nf = run(nofloor, root / "_vd_nf")
    cases.append(("B3 没有地板字段 ⇒ 7", 7, rc_nf, rc_nf == 7))

    rc_br = run(broken, root / "_vd_br")
    cases.append(("B5 不可解析件 ⇒ 5", 5, rc_br, rc_br == 5))

    # ⭐ B6 必须**双向**夹逼（准则 05）：只断言 rc==0，在「夹具根本没被扫到」时也绿
    #    ⇒ 额外断言输出里真的打印了 `[fixture]`，否则这一格恒真。
    buf_wf = io.StringIO()
    with contextlib.redirect_stdout(buf_wf):
        rc_wf = scan([withfix], root / "_vd_wf", do_emit=True)
    txt_wf = buf_wf.getvalue()
    cases.append(("B6 夹具坏件不影响判决 ⇒ 0 且真被识别", "0+fixture",
                  "%d+%s" % (rc_wf, "fixture" if "[fixture]" in txt_wf else "NOTSEEN"),
                  rc_wf == 0 and "[fixture]" in txt_wf))

    vd_empty = root / "_vd_empty"
    vd_empty.mkdir(parents=True, exist_ok=True)
    (vd_empty / "readout.json").write_text('{"stale": "PASS"}', encoding="utf-8")  # 陈旧件
    rc_e = run(empty, vd_empty)
    stale_gone = not (vd_empty / "readout.json").exists()
    cases.append(("B4 一件都没扫到 ⇒ 6 且删陈旧判决", 6, "%d+%s" % (rc_e, "deleted" if stale_gone else "STALE_KEPT"),
                  rc_e == 6 and stale_gone))

    # 判决读回：与 mc4_verdict_io 的读者**同一个码**
    def check(d: pathlib.Path) -> int:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            return cmd_check(argparse.Namespace(verdict_dir=str(d)))

    rc_ck_good = check(vd_good)
    cases.append(("C1 好件判决读回 ⇒ 0", 0, rc_ck_good, rc_ck_good == 0))
    rc_ck_bad = check(vd_bad)
    cases.append(("C2 坏件判决读回 ⇒ 5", 5, rc_ck_bad, rc_ck_bad == 5))
    rc_ck_empty = check(root / "_vd_none")
    cases.append(("C3 判决缺件读回 ⇒ 6", 6, rc_ck_empty, rc_ck_empty == 6))
    rc_ck_e = check(vd_empty)
    cases.append(("C4 空域读回（不落件）⇒ 6", 6, rc_ck_e, rc_ck_e == 6))

    ok = all(hit for _, _, _, hit in cases)
    print("\n%s" % ("-" * 68))
    print("%-38s %-6s %-6s %s" % ("用例", "期望", "实得", ""))
    for name, exp, got, hit in cases:
        print("%-38s %-6s %-6s %s" % (name, exp, got, "✓" if hit else "✗"))
    print("\n[selftest] %s" % ("PASS %d/%d" % (len(cases), len(cases)) if ok else "FAIL"))
    return 0 if ok else 5


# ───────────────────────────── main ─────────────────────────────
def _add_common(p: argparse.ArgumentParser, suppress: bool) -> None:
    """把三个选项同时挂到顶层与各子命令上。

    ⚠ **必须用 `argparse.SUPPRESS` 给子命令那一份**：否则子命令的默认值会在
      `parse_known_args` 里**覆盖**顶层已解析到的值（argparse 的已知坑）——
      表现是「顶层写了 --root，一进子命令就被 None 冲掉」，而它读起来像正常。
    """
    d_root = argparse.SUPPRESS if suppress else None
    d_vd = argparse.SUPPRESS if suppress else str(DEFAULT_VERDICT_DIR)
    d_ne = argparse.SUPPRESS if suppress else False
    p.add_argument("--root", action="append", default=d_root)
    p.add_argument("--verdict-dir", default=d_vd)
    p.add_argument("--no-emit", action="store_true", default=d_ne)


def main() -> int:
    ap = argparse.ArgumentParser()
    _add_common(ap, suppress=False)
    sub = ap.add_subparsers(dest="cmd")
    for name in ("scan", "check", "selftest"):
        _add_common(sub.add_parser(name), suppress=True)
    a = ap.parse_args()

    if a.cmd == "selftest":
        return cmd_selftest(a)
    if a.cmd == "check":
        return cmd_check(a)
    # ⚠ 无子命令时 argparse 只给顶层 Namespace（没有 --root 等）⇒ 用 getattr 兜住
    root_arg = getattr(a, "root", None)
    roots = [pathlib.Path(x) for x in root_arg] if root_arg else DEFAULT_ROOTS
    vd = pathlib.Path(getattr(a, "verdict_dir", str(DEFAULT_VERDICT_DIR)))
    return scan(roots, vd, do_emit=not getattr(a, "no_emit", False))


if __name__ == "__main__":
    raise SystemExit(main())
