# -*- coding: utf-8 -*-
"""硬件/拓扑面：从两次同配置训练的 per-opt-step 墙钟读数构建吞吐画像（只读，零 GPU）。

输入：
  logs/tmp/_mc4/arms_v6_20261030/s20261019/train.log   （v6，2026-10-30 起跑）
  logs/tmp/_mc4/r1_train_20261031b.log                 （R1，2026-10-31 11:58 起跑，同 config/seed）
启动头两行都打印了 `GPU 显存 free=... MiB / total=... MiB`。
每步一行 `ep? opt_step N/227 ... t=SECONDS`。

复算： python -X utf8 docs/research/_lane-lifecycle-20261031/_calc_hardware.py
"""
import re
import statistics

LOGS = {
    "v6": "C:/Users/<USER>/finagent/logs/tmp/_mc4/arms_v6_20261030/s20261019/train.log",
    "R1": "C:/Users/<USER>/finagent/logs/tmp/_mc4/r1_train_20261031b.log",
}
PAT = re.compile(r"opt_step\s+(\d+)/(\d+)\s+loss=([0-9.]+)\s+lr=([0-9.eE+-]+)\s+t=(\d+)s")
GPU_PAT = re.compile(r"GPU 显存 free=(\d+) MiB / total=(\d+) MiB")


def parse(path):
    rows = []
    gpu = None
    for ln in open(path, encoding="utf-8", errors="replace"):
        m = PAT.search(ln)
        if m:
            rows.append(dict(step=int(m.group(1)), total=int(m.group(2)),
                             loss=float(m.group(3)), lr=float(m.group(4)), t=int(m.group(5))))
        g = GPU_PAT.search(ln)
        if g:
            gpu = (int(g.group(1)), int(g.group(2)))
    return rows, gpu


def deltas(rows):
    return [(rows[i]["step"], rows[i]["t"] - rows[i - 1]["t"]) for i in range(1, len(rows))]


def profile(name, rows, gpu):
    d = [x for _, x in deltas(rows)]
    out = {
        "arm": name,
        "logged_step_lines": len(rows),
        "first_step": rows[0]["step"] if rows else None,
        "last_step": rows[-1]["step"] if rows else None,
        "last_t_s": rows[-1]["t"] if rows else None,
        "gpu_free_mib": gpu[0] if gpu else None,
        "gpu_total_mib": gpu[1] if gpu else None,
        "gpu_used_at_launch_mib": (gpu[1] - gpu[0]) if gpu else None,
        "n_deltas": len(d),
        "sum_delta_s": sum(d),
        "mean_s": round(statistics.mean(d), 2) if d else None,
        "median_s": statistics.median(d) if d else None,
        "min_s": min(d) if d else None,
        "max_s": max(d) if d else None,
        "p10": sorted(d)[int(len(d) * 0.10)] if d else None,
        "p90": sorted(d)[int(len(d) * 0.90)] if d else None,
        "cv": round(statistics.pstdev(d) / statistics.mean(d), 3) if d else None,
        "warmup_first12_mean_s": round(statistics.mean(d[:12]), 2) if len(d) >= 12 else None,
        "steady_13plus_mean_s": round(statistics.mean(d[12:]), 2) if len(d) > 12 else None,
        "steady_13plus_median_s": statistics.median(d[12:]) if len(d) > 12 else None,
    }
    # 快速步（<40s）与慢速步（>=60s）占比
    out["fast_lt40_n"] = sum(1 for x in d if x < 40)
    out["slow_ge60_n"] = sum(1 for x in d if x >= 60)
    out["fast_lt40_frac"] = round(out["fast_lt40_n"] / len(d), 3) if d else None
    return out


def main():
    prof = {}
    rows_all = {}
    for name, p in LOGS.items():
        rows, gpu = parse(p)
        rows_all[name] = rows
        prof[name] = profile(name, rows, gpu)
        r = prof[name]
        print(f"== {name} ==")
        for k, v in r.items():
            if k != "arm":
                print(f"  {k:24s} {v}")
        print()

    # 两次同配置同 seed：逐 step 墙钟之差（不是 loss，是硬件时间）
    a, b = rows_all["v6"], rows_all["R1"]
    n = min(len(a), len(b))
    da, db = deltas(a), deltas(b)
    n = min(len(da), len(db))
    diff = [db[i][1] - da[i][1] for i in range(n)]
    print("== v6 vs R1：同配置、同 seed 的逐 step 墙钟差（R1 - v6, 秒） ==")
    print(f"  pairs={n} mean={statistics.mean(diff):+.2f}s median={statistics.median(diff):+.1f}s "
          f"min={min(diff)}s max={max(diff)}s  identical={sum(1 for x in diff if x == 0)}/{n}")
    print(f"  v6 total_t={a[-1]['t']}s  R1 total_t={b[-1]['t']}s  ratio={b[-1]['t']/a[-1]['t']:.4f}")
    print()
    # 吞吐近似：每 opt step = 16 行（batch=1, grad_accum=16）；总 3636 行
    for name, rows, r in (("v6", a, prof["v6"]), ("R1", b, prof["R1"])):
        wall = rows[-1]["t"]
        print(f"  {name}: rows=3636 wall={wall}s -> {3636/wall:.3f} rows/s ; "
              f"{3636/wall*3600:.0f} rows/h ; {wall/227:.2f} s/opt-step(含首步)")


if __name__ == "__main__":
    main()
