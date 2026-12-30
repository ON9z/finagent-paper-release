# -*- coding: utf-8 -*-
"""确定性探针: 同一输入跑多次, 比较 net 序列的指纹。

用法:
    python scripts/_determinism_probe.py run  <factor> <h>       # 单次计算 + 打印指纹
    python scripts/_determinism_probe.py drive <factor> <h>      # 驱动 3 次(变 PYTHONHASHSEED)

判定:
    run1 == run2 (同 PYTHONHASHSEED) → 同进程/同环境可复现
    run1 != run3 (变 PYTHONHASHSEED) → set/dict 遍历顺序依赖哈希种子 = 非确定性来源
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PY = r"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"
HERE = os.path.abspath(__file__)


def run(factor: str, h: int) -> None:
    sys.path.insert(0, ".")
    import numpy as np
    from src.agent import param_tuner as pt

    net, dates, market, static = pt._backtest_factor(factor, "high", h, refresh=True, with_tail=True)
    a = np.asarray(net, dtype=float)
    # 指纹: NaN 掩码 + 数值位模式 —— 对浮点末位敏感
    nan_mask = np.isnan(a)
    bits = np.nan_to_num(a, nan=0.0).view(np.uint64) if hasattr(np, "uint64") else None
    h_num = hashlib.sha256(np.nan_to_num(a, nan=0.0).tobytes()).hexdigest()[:20]
    h_mask = hashlib.sha256(nan_mask.tobytes()).hexdigest()[:20]
    print(f"FACTOR={factor} h={h} n={len(a)} nan={int(nan_mask.sum())}")
    print(f"HASH_NUM={h_num}")
    print(f"HASH_MASK={h_mask}")
    print(f"SUM={float(np.nansum(a))!r}")
    print(f"PYTHONHASHSEED={os.environ.get('PYTHONHASHSEED', '<unset>')}")
    _ = bits  # 保留位模式变量(调试用)


def drive(factor: str, h: int) -> None:
    seeds = ["0", "0", "12345"]          # 前两次同种子(测可复现), 第三次换种子(测哈希依赖)
    outs = []
    for i, sd in enumerate(seeds, 1):
        env = dict(os.environ, PYTHONHASHSEED=sd)
        print(f"\n=== run {i}/3  PYTHONHASHSEED={sd} ===", flush=True)
        r = subprocess.run([PY, "-X", "utf8", HERE, "run", factor, str(h)],
                           env=env, cwd=os.path.dirname(os.path.dirname(HERE)),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(r.stdout.strip() or r.stderr[-800:], flush=True)
        outs.append(r.stdout)
    print("\n" + "=" * 70)
    hn = [l.split("=", 1)[1] for o in outs for l in o.splitlines() if l.startswith("HASH_NUM=")]
    if len(hn) == 3:
        print(f"run1 vs run2 (同种子): {'✅ 相同' if hn[0] == hn[1] else '❌ 不同 ⇒ 同环境亦不可复现'}")
        print(f"run1 vs run3 (换种子): {'✅ 相同' if hn[0] == hn[2] else '❌ 不同 ⇒ 依赖 PYTHONHASHSEED'}")
    else:
        print("⚠ 有 run 未产出指纹")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(2)
    mode, factor, h = sys.argv[1], sys.argv[2], int(sys.argv[3])
    (run if mode == "run" else drive)(factor, h)
