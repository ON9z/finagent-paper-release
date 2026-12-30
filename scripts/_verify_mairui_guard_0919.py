# -*- coding: utf-8 -*-
"""自证脚本（09-19）：mairui 采集器新增的两道反爬闸（时间锁 / 配额账本）。

依据记忆 `work-style-guard-must-fail-on-known-bad`：新守卫必须拿**已知坏样本**喂一遍,
亲眼看见它响；且好样本必须不响。本脚本打印**原始输出**：

  A. 坏样本 1（并发）: 存在一把**新鲜的**锁 → `main()` 必须**不调用 update**, 打印 locked
  B. 坏样本 2（超额）: 账本当日已 500 → 必须**不调用 update**, 打印 quota_exhausted
  C. 好样本: 无锁 + 账本 0 → `update()` 恰好被调 1 次; 且锁**用完自动释放**
  D. 误导样本: **陈旧锁**（31min, 超过 30min 阈值）→ 必须**放行**（否则锁会永久卡死采集）

⚠ 全程**不碰生产库、不发任何 HTTP**：`update()` 被替换成记录器（下方 `_spy`）。
   这是刻意的 —— 采集器真实运行会写 market_data.db 并烧 500/天 配额, 本自证不需要。
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.data.market import limitup_pool_mairui as M   # noqa: E402


def run_case(name: str, *, lock_age_s: float | None, quota: int) -> tuple[int, bool]:
    """跑一次 main()，返回 (update 调用次数, 是否打印了拒跑语)。"""
    tmp = Path(tempfile.mkdtemp(prefix="mairui_guard_"))
    M._QUOTA_FILE = str(tmp / "mairui_quota.json")
    M._LOCK_FILE = str(tmp / "mairui_ztgc.lock")

    if quota:
        import json
        (tmp / "mairui_quota.json").write_text(
            json.dumps({M._today(): quota}), encoding="utf-8")
    if lock_age_s is not None:
        (tmp / "mairui_ztgc.lock").write_text("pid=99999\n", encoding="utf-8")
        t = time.time() - lock_age_s
        os.utime(tmp / "mairui_ztgc.lock", (t, t))

    calls = []
    real_update = M.update
    M.update = lambda **kw: (calls.append(kw), {"fetched": 0, "rows": 0})[1]

    argv, out = sys.argv, sys.stdout
    sys.argv = ["limitup_pool_mairui"]
    import io
    buf = io.StringIO()
    sys.stdout = buf
    try:
        M.main()
    finally:
        sys.stdout = out
        M.update = real_update
        sys.argv = argv
    text = buf.getvalue()
    refused = ("skipped" in text)
    print(f"--- [{name}] update 调用 {len(calls)} 次; "
          f"输出={'拒跑' if refused else '放行'}")
    for ln in text.strip().splitlines():
        print(f"      | {ln}")
    print(f"      锁文件跑完还在吗: {os.path.exists(M._LOCK_FILE)}")
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    return len(calls), refused


def main() -> int:
    print(f"阈值: _LOCK_STALE_SEC={M._LOCK_STALE_SEC}s  _QUOTA_LIMIT={M._QUOTA_LIMIT}\n")
    fails = 0

    n, refused = run_case("A 坏样本·新鲜锁(并发)", lock_age_s=0, quota=0)
    ok = (n == 0 and refused)
    print(f"    期望 update=0 且拒跑 → {'PASS' if ok else '*** FAIL ***'}\n")
    fails |= 0 if ok else 1

    n, refused = run_case("B 坏样本·账本已满 500", lock_age_s=None, quota=M._QUOTA_LIMIT)
    ok = (n == 0 and refused)
    print(f"    期望 update=0 且拒跑 → {'PASS' if ok else '*** FAIL ***'}\n")
    fails |= 0 if ok else 1

    n, refused = run_case("C 好样本·无锁 + 账本 0", lock_age_s=None, quota=0)
    ok = (n == 1 and not refused)
    print(f"    期望 update=1 且放行 → {'PASS' if ok else '*** FAIL ***'}\n")
    fails |= 0 if ok else 1

    n, refused = run_case("D 误导样本·陈旧锁(31min > 30min)", lock_age_s=31 * 60, quota=0)
    ok = (n == 1 and not refused)
    print(f"    期望 update=1 且放行(陈旧锁必须自失效, 否则锁会永久卡死采集) → "
          f"{'PASS' if ok else '*** FAIL ***'}\n")
    fails |= 0 if ok else 1

    print(f"总判定 = {'全部 PASS' if fails == 0 else '*** 有 FAIL ***'} (rc={fails})")
    return fails


if __name__ == "__main__":
    sys.exit(main())
