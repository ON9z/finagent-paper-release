# -*- coding: utf-8 -*-
"""PandaAI 每日算力巡检（2026-09-24 建；用户：「每日签到10算力，**当天有效**，合理利用到因子」）。

## ⚠ 先读它自己的规矩（本脚本照抄 skill 的教条，⛔ 不自创）
`_pandaai_skill_review/references/playbook.md:6-18` 逐字：
  · **创建因子不扣算力**；**一次成功的 Python 运行 ≈ 2 算力**（2026-08-05 CLI 0.1.3 实测）
  · 「开始前先通过**首个完成运行的 `billing.deducted`** 核对口径再定分配」
  · 预算：**试探 40%（短区间广撒网）· 全区间 30%（只跑幸存者）**
`SKILL.md:369`：**50-factor pool cap**（⚠ 是**入池**上限，⛔ 不是创建上限；入池增删限**每月 1–3 日 + 19:00 截止**）

## ⛔⛔ **花钱政策 = 【不花】—— 这是用户的【永久裁决】（2026-09-29，⚠ 已说过多次，⛔ 不再问）**
⭐ 用户 2026-09-29 逐字：「**PandaAI 花钱政策说过不花钱了，第 n 次说了**」⇒
⭐ **从今以后，本脚本【只巡检】；⛔ 不再生成「要不要花」这类待裁项；⛔ 不再向用户提问** ✓

**理由（不变，且正是当初判「不花」的依据）**：平台上 **56 个因子已全部跑过（均 08-31），零存量**
⇒ 那 10 算力**没有现成的可花**，只能花在**新假设**上；而"自动发明假设然后花掉"
= **往用户竞赛账号里灌噪声**，⚠ 且入池有 50 上限、改公式会**重置生效历史**（`SKILL.md:365-369`）
⇒ **代价不对称** ⇒ ⭐ **判：不花** ✓

⚠ **`--spend` 仍留在代码里，但【不许用】** —— 它现在是一个**需要用户【重新】点头**才会启用的开关；
⭐ 而在那之前，**它出现在任何一次运行里都算违规** ✓

⭐ **那巡检还有什么用（⛔ 不是走过场）**：它现在的价值**只剩一条**（⚠ 而这条很有用）——
⭐ **余额走势 + 队列条数**是「**LLM＋因子假设产出链**」**是否在动**的**唯一观测点**
（实测：09-27 → 09-29 队列**停在 5 条不增长**、余额**恒定 508** ⇒ 每天 10 算力白废）✓
⇒ ⭐ **故本脚本从此是【观测器】，⛔ 不是【执行器】** ✓

## ⚠ 已知的硬边界
1. **签到本身我做不了** —— `pandaai-cli` 子命令只有 `login/factor_create/factor_info/factor_update/factor_run/factor_list/balance/factor_result/factor_delete`
   ⇒ **没有签到**；签到是**网页动作**。
   ⚠ 但 `balance` 已能读出 `nextExpireAmount/nextExpireAt/nextExpireCategory`（GIFT）⇒ **不签到也看得见后果**。
2. **子进程输出是 GBK** —— 实测直接读会 `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xd2`
   ⇒ 必须给**子进程**设 `PYTHONIOENCODING=utf-8`/`PYTHONUTF8=1`（⛔ 只设自己没用）。
3. ⛔ **绝不经手凭据** —— token 由 `pandaai-cli` 自己从 `~/.panda/credentials.json` 读；本脚本只调 CLI、只读 stdout。

## 用法
    python scripts/panda_credit_daily.py              # 只巡检（默认；不花算力）
    # ⛔ --spend 已【封】—— 用户 2026-09-29 永久裁决「不花」（⚠ 说过多次）⇒ 不许用
    python scripts/panda_credit_daily.py --json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
CLI = "pandaai-cli"
QUEUE = ROOT / "config" / "panda_hypothesis_queue.jsonl"   # ⚠ 假设队列（一行一条；空/不存在 = 无可花）
LOG = ROOT / "logs" / "panda_credit_daily.log"
CREDITS_PER_RUN = 2          # ⚠ 口径来自 playbook:8，⛔ 但**首次真跑后必须用 billing.deducted 复核**


def _env() -> dict:
    """⚠ 给【子进程】设 UTF-8 —— 实测不加就 UnicodeDecodeError（0xd2）。"""
    e = dict(os.environ)
    e["PYTHONIOENCODING"] = "utf-8"
    e["PYTHONUTF8"] = "1"
    return e


def call(args: list[str], timeout: int = 120) -> dict:
    """调 pandaai-cli。⚠ 从不抛异常 —— 一切失败都变返回值（与审计器同一形状）。"""
    try:
        # ⚠ 实测 `~/.local/bin/pandaai-cli.exe` 是**真 exe** ⇒ `subprocess` 裸名可解析，
        #   ⛔ 不需要 `shell=True`（在 Windows 上 shell+list 的引号处理是另一个坑）。
        p = subprocess.run([CLI, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           env=_env(), timeout=timeout)
    except FileNotFoundError:
        return {"ok": False, "why": f"找不到 {CLI}（不在 PATH？）"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "why": f"超时 >{timeout}s"}
    except Exception as e:                                    # noqa: BLE001
        return {"ok": False, "why": f"{type(e).__name__}: {e}"}
    out = (p.stdout or "").strip()
    try:
        return {"ok": True, "data": json.loads(out), "rc": p.returncode}
    except json.JSONDecodeError:
        return {"ok": False, "why": f"非 JSON（rc={p.returncode}）", "head": out[:300]}


def balance() -> dict:
    r = call(["--json", "balance"])
    if not r.get("ok"):
        return {"known": False, "why": r.get("why") or r.get("head")}
    b = (r["data"] or {}).get("balance") or {}
    return {
        "known": True,
        "computingPower": b.get("computingPower"),
        "gift": b.get("giftBalance"),
        "recharge": b.get("rechargeBalance"),
        "free": b.get("freeBalance"),
        "nextExpireAmount": b.get("nextExpireAmount"),
        "nextExpireAt": b.get("nextExpireAt"),
        "nextExpireCategory": b.get("nextExpireCategory"),
    }


def queue() -> list[dict]:
    """读假设队列。⚠ 不存在/空 ⇒ 返回 []，**⛔ 不临场发明假设**。"""
    if not QUEUE.exists():
        return []
    out = []
    for ln in QUEUE.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def expiring_today(b: dict) -> bool:
    """今天到期的量。⚠ `nextExpireAt` 形如 `2026-09-24 23:59:59`。"""
    at = str(b.get("nextExpireAt") or "")
    return at[:10] == date.today().isoformat()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spend", action="store_true",
                    help="⛔ 已封（用户 2026-09-29 永久裁决：不花）—— 留着只为兼容，⛔ 不许用")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    b = balance()
    q = queue()
    if not b.get("known"):
        print(f"[!!] 读不到余额：{b.get('why')}")
        return 2

    amt = float(b.get("nextExpireAmount") or 0)
    exp_today = expiring_today(b)
    can_run = int(amt // CREDITS_PER_RUN)

    rep = {"now": datetime.now().isoformat(timespec="seconds"), **b,
           "expires_today": exp_today, "queue_len": len(q),
           "affordable_runs": can_run, "spend": bool(a.spend)}

    if a.json:
        print(json.dumps(rep, ensure_ascii=False))
    else:
        print(f"算力余额      : {b['computingPower']}  (gift {b['gift']} / recharge {b['recharge']})")
        print(f"将到期        : {amt} {b['nextExpireCategory']} @ {b['nextExpireAt']}"
              f"   {'← ⚠ 今天到期' if exp_today else ''}")
        print(f"可跑次数      : {can_run} 次（≈{CREDITS_PER_RUN} 算力/次；⚠ 口径待首次 billing.deducted 复核）")
        print(f"假设队列      : {len(q)} 条  ({QUEUE})")
        if exp_today and amt > 0 and not q:
            print()
            print("⚠⚠ 今天有算力到期，而【队列为空】⇒ 按本脚本的设计【不花】。")
            print("     ⛔ 不临场发明假设（会往竞赛账号灌噪声，且入池 50 上限 + 改公式重置历史）。")
            print("     ⇒ 要么往队列里加候选，要么**接受它作废**（照实记）。")
        if not a.spend:
            print()
            print("（本次为【只巡检】。加 --spend 才会真的创建/运行。）")

    # ⚠ 花钱分支：默认关闭
    if a.spend and exp_today and amt > 0:
        if not q:
            print("[skip] 队列为空 ⇒ 不花（见上）")
        else:
            print(f"[plan] 队列 {len(q)} 条，本次最多花 {min(len(q), can_run)} 条 × {CREDITS_PER_RUN} 算力")
            # ⚠ 真正的创建/运行留给用户点头后再开 —— ⛔ 此处刻意留空，不是忘了写
            print("[stop] ⛔ 创建/运行**未实现**：花钱政策需用户点名（本脚本只到「计划」为止）")

    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rep, ensure_ascii=False) + "\n")
    except OSError as e:
        print(f"[warn] 写日志失败：{e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
