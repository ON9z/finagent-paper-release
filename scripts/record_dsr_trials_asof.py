"""记录 DSR 试验数 T 的 as-of 快照（用户 2026-10-18 批准）。

用户批准逐字：「DSR 试验数 T 改为每年 1 月按独立因子族重估并写 as-of，不再固定 45。」

⛔ 本脚本**不改变任何判决**：
  · `DSR_N_TRIALS` **已不是活值**——2026-10-31 用户裁决冻结为**整数字面量**（`factor_backtester.py` 该常量处），
    本脚本**只读它**，不写回、不改常量、不碰 `_verdict`。
    ⚠ **原文（2026-10-18 版）逐字保留在下方**：「`DSR_N_TRIALS` 仍由 `factor_library.independent_factor_count()`
    在导入时算出（`factor_backtester.py:281`）」—— 该句在 2026-10-31 之后**不再成立**（冻结的理由：
    库里 10-18 是 48 因子/T=45，10-31 已是 61 因子/T=56，同一份判决件跨日重跑判决不可比）。
  · 它唯一做的事：把「某一时刻的 T 是多少、由哪些因子构成」落成一条带日期的记录，
    让历史判决**可复现**（在此之前，同一份 `failed_gates` 里的 `T=` 是不可复算的 —— 见
    `docs/gate-layering-design-20261018.md` §16.1：09-17 那件里 98 行各自一个 T，∈[286,386]）。

为什么需要它（实测依据）：
  · 09-17 的结果件在**全局单调计数器**下产出（每行 T 不同）；
  · 09-30 `5dbb7e05` 改成族大小后 T 固定为 45，但**没有任何带日期的记录**；
  · ⇒ 两次口径之间的判决**无法区分「闸门变了」与「数据变了」**。

用法:
  python -X utf8 scripts/record_dsr_trials_asof.py            # 当年已记过则跳过
  python -X utf8 scripts/record_dsr_trials_asof.py --force    # 强制追加一条新记录

落盘: docs/dsr-trials-asof.jsonl （一year一行；同一年重复运行=no-op）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone, timedelta

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_backtester as fb
from src.agent import factor_library as fl

OUT = "docs/dsr-trials-asof.jsonl"
_TZ = timezone(timedelta(hours=8))  # 本机 CST；与其余落盘一致


def snapshot() -> dict:
    names = sorted(fl.FACTORS)
    h = hashlib.sha256("\n".join(names).encode("utf-8")).hexdigest()[:16]
    now = datetime.now(_TZ)
    return {
        "as_of": now.isoformat(timespec="seconds"),
        "year": now.year,
        "month": now.month,
        "T": int(fb.DSR_N_TRIALS),
        "independent_factor_count": int(fl.independent_factor_count()),
        "n_factors": len(fl.FACTORS),
        "n_non_independent": len(fl.NON_INDEPENDENT_FACTORS),
        "factors_sha256_16": h,
        "recompute_rule": "每年 1 月按 fl.independent_factor_count() 重估（用户 2026-10-18 批准）",
        "note": "只记录；不改任何判决。判决件里的 `T=` 应与同年本条一致，否则该判决件是跨口径的。",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="同一年也追加（口径事件后使用）")
    a = ap.parse_args()

    rec = snapshot()
    existing = []
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    existing.append(json.loads(line))

    same_year = [r for r in existing if r.get("year") == rec["year"]]
    if same_year and not a.force:
        last = same_year[-1]
        if last.get("T") == rec["T"] and last.get("factors_sha256_16") == rec["factors_sha256_16"]:
            print(f"SKIP 本年已有同一份快照: as_of={last['as_of']} T={last['T']} "
                  f"sha={last['factors_sha256_16']}")
            return 0
        print(f"⚠ 本年已有快照但 T/因子集合变了: 旧 T={last.get('T')} sha={last.get('factors_sha256_16')} "
              f"→ 新 T={rec['T']} sha={rec['factors_sha256_16']}（用 --force 才追加）")
        return 1

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"APPENDED {OUT}: as_of={rec['as_of']} T={rec['T']} "
          f"n_factors={rec['n_factors']} non_indep={rec['n_non_independent']} "
          f"sha={rec['factors_sha256_16']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
