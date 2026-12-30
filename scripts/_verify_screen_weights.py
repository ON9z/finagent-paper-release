"""(a) 「权重随预设走」的守卫自证：新加的断言必须在**已知坏版本**上 FAIL。

为什么要有它：记忆中 `work-style-guard-must-fail-on-known-bad` ——
**新写的守卫必须拿已知坏版本喂一遍证明它会 FAIL**，否则可能是装饰性断言。

用法（不需要参数）：
    python -X utf8 scripts/_verify_screen_weights.py

它自己用 `git log -S` 找出**引入 `_PRESET_WEIGHTS` 的那次提交**，取其父提交作为
「修复前」版本 —— 不写死 commit hash，也不会被后续提交带偏。
显式指定：`--ref <任意 pre-(a) 的 commit>`。
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
import tempfile

import pandas as pd

sys.path.insert(0, ".")


def _discover_pre_fix_ref() -> str | None:
    """引入 `_PRESET_WEIGHTS` 的那次提交的**父提交**（= 修复前）。"""
    try:
        out = subprocess.run(
            ["git", "log", "--format=%H", "-S", "_PRESET_WEIGHTS",
             "--", "src/analysis/screening.py"],
            capture_output=True, text=True, check=True).stdout.split()
    except Exception:
        return None
    if not out:
        return None
    return f"{out[-1]}~1"          # 最早那次 = 引入它；其父 = 修复前


def _load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _row(**kw) -> dict:
    base = {"code": "AAA", "close": 10.0, "change_pct": 1.0, "volume": 1e6,
            "amount": 1e8, "turnover": 0.02, "pe_ttm": 15.0, "pb": 1.0,
            "total_mv": 1e6, "circ_mv": 1e6}
    base.update(kw)
    return base


def checks(mod) -> list[tuple[str, bool, str]]:
    out: list[tuple[str, bool, str]] = []

    def run(name, fn):
        try:
            ok, why = fn()
        except Exception as e:
            ok, why = False, f"{type(e).__name__}: {str(e)[:70]}"
        out.append((name, ok, why))

    def c1():
        P, W = mod.SCREENER_PRESETS, getattr(mod, "_PRESET_WEIGHTS", None)
        if W is None:
            return False, "模块没有 _PRESET_WEIGHTS"
        if set(P) != set(W):
            return False, "两表键不一致"
        miss = [n for n, f in P.items() if "weights" not in f]
        return (not miss), ("全部声明" if not miss else f"未声明: {miss}")

    def c2():
        W = getattr(mod, "_PRESET_WEIGHTS", None)
        D = getattr(mod, "_DEFAULT_WEIGHTS", None)
        if W is None or D is None:
            return False, "模块没有 _PRESET_WEIGHTS/_DEFAULT_WEIGHTS"
        bad = [n for n, s in list(W.items()) + [("__default__", D)]
               if abs(sum(w for w, _ in s.values()) - 1.0) > 1e-9]
        return (not bad), ("全部=1.0" if not bad else f"不等于1: {bad}")

    def c3():
        base = [_row(code=f"S{i}", change_pct=float(i), turnover=0.01 * (i + 1),
                     amount=1e7 * (i + 1), pe_ttm=5.0 + i, pb=1.0 + i * 0.1)
                for i in range(20)]
        flip = [{**r, "pe_ttm": 100.0 - r["pe_ttm"], "pb": 10.0 - r["pb"]} for r in base]
        F = mod.SCREENER_PRESETS["momentum"]
        a = list(mod._compute_composite_score(pd.DataFrame(base), F))
        b = list(mod._compute_composite_score(pd.DataFrame(flip), F))
        return (a == b), ("pe/pb 翻转后分数不变" if a == b
                          else "pe/pb 翻转改变了 momentum 分数")

    def c4():
        df = pd.DataFrame([_row(code=f"R{i}", rsi_14=float(r))
                           for i, r in enumerate([10.0, 20.0, 30.0])])
        s = mod._compute_composite_score(df, mod.SCREENER_PRESETS["oversold_bounce"])
        ok = bool(s.iloc[0] > s.iloc[2] and s.idxmax() == 0)
        return ok, f"rsi10={s.iloc[0]:.3f} vs rsi30={s.iloc[2]:.3f}"

    def c5():
        df = pd.DataFrame([_row(code=f"S{i}", change_pct=float(i),
                                turnover=0.01 * (i + 1), amount=1e7 * (i + 1))
                           for i in range(20)])
        s = mod._compute_composite_score(df, mod.SCREENER_PRESETS["momentum"])
        ok = bool(s.min() >= 0.0 and abs(s.max() - 1.0) < 1e-9)
        return ok, f"min={s.min():.3f} max={s.max():.3f}（缺 rsi_14 时）"

    def c6():
        df = pd.DataFrame([_row(code="X")])
        df["mystery"] = [1.0]
        try:
            mod._compute_composite_score(df, {"weights": {"mystery": (1.0, "rank")}})
        except KeyError:
            return True, "raise KeyError"
        return False, "静默跳过、不 raise"

    for nm, fn in [("预设自带 weights", c1), ("权重和=1", c2),
                   ("momentum 不受 pe/pb 影响", c3), ("oversold 越超卖越好", c4),
                   ("缺列时归一化", c5), ("未登记方向 raise", c6)]:
        run(nm, fn)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default=None, help="修复前的 commit（默认自动发现）")
    a = ap.parse_args()
    ref = a.ref or _discover_pre_fix_ref()
    if not ref:
        print("❌ 无法自动发现修复前的 commit，请显式传 --ref", file=sys.stderr)
        return 2
    # ⚠ `encoding` 必给：子进程吐的是**该文件在那一版的 UTF-8 字节**（`screening.py` 含中文注释），
    #   而父进程默认按 locale(cp936) 解 ⇒ ⛔ 要么 mojibake、要么 `UnicodeDecodeError`（stdout→None）。
    #   `errors="replace"`：git 读的是**历史 blob**（字节任意）⇒ 解码永不抛。
    src = subprocess.run(["git", "show", f"{ref}:src/analysis/screening.py"],
                         capture_output=True, text=True,
                         encoding="utf-8", errors="replace", check=True).stdout
    fd, tmp = tempfile.mkstemp(suffix=".py"); os.close(fd)
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(src)
    try:
        old = _load(tmp, "old_screening")
        new = _load("src/analysis/screening.py", "new_screening")
    finally:
        os.unlink(tmp)

    ro, rn = checks(old), checks(new)
    print(f"「修复前」= {ref}\n")
    print(f"{'断言':<28}{'旧版':<8}{'新版':<8}说明(旧)")
    print("-" * 94)
    for (nm, ok_o, why_o), (_, ok_n, _) in zip(ro, rn):
        print(f"{nm:<28}{'通过' if ok_o else 'FAIL':<8}{'通过' if ok_n else 'FAIL':<8}{why_o}")
    n_o = sum(1 for _, ok, _ in ro if not ok)
    n_n = sum(1 for _, ok, _ in rn if not ok)
    print("-" * 94)
    print(f"旧版挂 {n_o} 条（须 > 0） · 新版挂 {n_n} 条（须 == 0）")
    ok = n_o > 0 and n_n == 0
    print("=> (a) 守卫自证:", "通过 ✅" if ok else "失败 ❌")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
