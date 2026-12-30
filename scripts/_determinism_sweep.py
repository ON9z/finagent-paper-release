# -*- coding: utf-8 -*-
"""确定性扫描: 3 因子 × 3 horizon × 2 次(同 PYTHONHASHSEED=0) —— 验证确定性是否**普遍**成立。

覆盖 145 处变化涉及的全部因子族: size / analyst_upside / dt_inst_net。
同组合两次指纹一致 ⇒ 该组合确定; 任一不一致 ⇒ 定位到该因子。
"""
from __future__ import annotations
import os, subprocess, sys, time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PY = r"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"
ROOT = r"C:/Users/<USER>/finagent"
PROBE = os.path.join(ROOT, "scripts", "_determinism_probe.py")

FACTORS = ["size", "analyst_upside", "dt_inst_net"]
HORIZONS = [10, 20, 60]
REPEAT = 2


def fingerprint(factor: str, h: int) -> str | None:
    env = dict(os.environ, PYTHONHASHSEED="0")
    r = subprocess.run([PY, "-X", "utf8", PROBE, "run", factor, str(h)],
                       env=env, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    for line in (r.stdout or "").splitlines():
        if line.startswith("HASH_NUM="):
            return line.split("=", 1)[1].strip()
    print(f"    ⚠ 无指纹: {(r.stderr or '')[-300:]}", flush=True)
    return None


def main() -> None:
    print("=" * 78)
    print(f"确定性扫描: {len(FACTORS)}因子 × {len(HORIZONS)}h × {REPEAT}次  (PYTHONHASHSEED=0)")
    print("=" * 78, flush=True)
    results, t0 = [], time.time()
    for f in FACTORS:
        for h in HORIZONS:
            fps = []
            for i in range(REPEAT):
                t1 = time.time()
                fp = fingerprint(f, h)
                fps.append(fp)
                print(f"  {f}:h{h} run{i+1}/{REPEAT} fp={fp} ({time.time()-t1:.0f}s)", flush=True)
            ok = len(set(fps)) == 1 and fps[0] is not None
            results.append((f, h, ok, fps))
            print(f"  ⇒ {f}:h{h} {'✅ 确定' if ok else '❌ 不一致'}", flush=True)
    print("\n" + "=" * 78)
    bad = [r for r in results if not r[2]]
    print(f"合计 {len(results)} 组合, 不确定 = {len(bad)}")
    for f, h, _, fps in bad:
        print(f"  ❌ {f}:h{h}  {fps}")
    print(f"总耗时 {(time.time()-t0)/60:.1f} min")
    # ⚠ 措辞纠正(用户 09-18 评审): 9 组合 = **3 因子 × 3 horizon**, 而库里是 **33 个因子**
    # ⇒ 只覆盖 3/33 = 9%。**不能说「确定性普遍成立」**（那是对 30 个未测因子的过度概括）。
    # 能说的: 「已测的 3 因子(覆盖 145 处变化中的 75.2%)确定」。
    print("✅ 已测 3 因子确定（覆盖 145 处变化中的 75.2%）" if not bad
          else "❌ 存在不确定组合, 见上")
    print("⚠ 未测的 30 个因子**假设同源、未验证** —— 不得据此宣布「33 因子全确定」")


if __name__ == "__main__":
    main()
