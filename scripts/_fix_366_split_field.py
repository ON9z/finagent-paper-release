"""#366 补字段: 给 PID 69584(旧 one(), 无 split 字段)产出的 jsonl 补 split=fb.SPLIT_TUNE。

背景: 后台 99 重跑(PID 69584, 09-16 22:42 启动)用的是旧 one()——有 cost_model 无 split 字段。
#366 后来给 one() 加了 split=fb.SPLIT_TUNE。旧进程 Python 已把模块载入内存, 不会热重载,
故它产出的所有行都缺 split。补字段前已确认 split=0.7 正确(factor_backtester.py mtime 09-16
13:43 < 69584 启动 22:42; 且 git 仅 1 个基线 commit 4686b76, 09-16 的 SPLIT_TUNE 改动未 commit,
mtime 是唯一权威)。

三件套(用户点名):
1. 备份: jsonl → jsonl.bak-fixsplit-<ts>(时间戳, 保留原样可回滚)。
2. 幂等: 只给「有 cost_model 且缺 split 且非 error」的行补 split=fb.SPLIT_TUNE; 已有 split 不动;
   重跑本脚本不重复补、不产生副作用。
3. 验证: 补完后逐行(非 error 行)断言口径 6 项签名 == 当前 _caliber_key(); 报不匹配行数。

行不完整处理(用户点名): 69584 可能中途崩溃/被杀, 产出 N<99 行。脚本输出行数 vs 预期(33 原子
×3 horizon=99)告警; 逐行 JSON parse 坏行跳过 + 计数, 不中断。

用法(⚠ 必须在 69584 进程退出后手动执行, 否则会读到半截文件):
  python scripts/_fix_366_split_field.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_backtester as fb
from src.agent import factor_library as fl

JSONL = "scripts/_nw_t_rerun_results.jsonl"
LIVE = ["size", "analyst_upside", "dt_inst_net", "insider_net", "smart_analyst"]


def _caliber_key() -> tuple:
    return (fb.BASE_COST_PRE, fb.BASE_COST, fb.STAMP_DUTY_CUTOFF,
            fb.ILLIQ_COST, fb.COST_CAP, fb.SPLIT_TUNE)


def main():
    if not os.path.exists(JSONL):
        print(f"缺失 {JSONL}, 无行可补")
        return

    # 预期行数 = 33 原子因子(LIVE 5 observing + dead 28) × 3 horizon; 动态算避免硬编码漂移
    expected = len(set(LIVE) | set(fl.FACTORS)) * 3

    # 1. 备份(时间戳, 幂等: 每次运行产生新备份, 不覆盖旧备份)
    ts = time.strftime("%Y%m%d-%H%M%S")
    bak = f"{JSONL}.bak-fixsplit-{ts}"
    shutil.copy2(JSONL, bak)
    print(f"备份 → {bak}")

    # 2. 逐行补 split(只补「有 cost_model 且缺 split 且非 error」, 幂等); 坏行跳过+计数
    rows = []
    n_missing = 0
    n_badline = 0
    with open(JSONL, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                n_badline += 1
                print(f"⚠ 坏行(跳过, 不补字段): {e} → {line[:80]}")
                continue
            if "error" not in r and "split" not in r:
                r["split"] = fb.SPLIT_TUNE
                n_missing += 1
            rows.append(r)

    # 2b. 行不完整告警(69584 崩溃/被杀产 N<99)
    if len(rows) < expected:
        print(f"⚠ 行数 {len(rows)} < 预期 {expected}: 69584 可能中途崩溃/被杀, "
              f"缺 {expected - len(rows)} 条需重跑(可 re-run reverify_nw_t.py 续跑)")
    elif len(rows) > expected:
        print(f"⚠ 行数 {len(rows)} > 预期 {expected}: 多出 {len(rows) - expected} 行, 需排查重复/异口径")
    else:
        print(f"✅ 行数 {len(rows)} = 预期 {expected}")

    # 3. 验证: 每个非 error 行口径 6 项签名 == 当前(缺任一列/任一项不匹配都算 bad)
    cur = _caliber_key()
    n_ok = n_bad = n_err = 0
    for r in rows:
        if "error" in r:
            n_err += 1
            continue
        cm = r.get("cost_model") or {}
        key = (cm.get("pre"), cm.get("post"), cm.get("cutoff"),
               cm.get("illiq"), cm.get("cap"), r.get("split"))
        if key == cur:
            n_ok += 1
        else:
            n_bad += 1

    # 4. 原子写回(tmp 再 replace, 防半截)
    tmp = JSONL + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, JSONL)

    print(f"补 split 行数 = {n_missing} / 总行数 = {len(rows)} (error 行 {n_err}, 坏行 {n_badline})")
    print(f"验证: 口径匹配 {n_ok} 行, 不匹配 {n_bad} 行")
    if n_bad:
        print(f"⚠ {n_bad} 行口径不匹配(非 error), 见备份 {bak} 逐行排查, 勿直接续跑")
        sys.exit(1)
    else:
        print(f"✅ 全部非 error 行口径签名匹配当前(cost 5 常量 + split={fb.SPLIT_TUNE}), 可安全续跑")


if __name__ == "__main__":
    main()
