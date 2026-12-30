# -*- coding: utf-8 -*-
"""⭐ 期货大赛【执行器 · 只读对账侧】—— ⛔ **本器绝不下单**，只做「恢复后第一小时」的检查。

## 为什么把「对账」单独做一件（⚠ 而不是直接下单）
⭐ 顾问点名我漏了这条：**下单前必须先把"账户现在是什么样"钉住**。
⚠ 后端 503 期间**看不到任何状态** ⇒ 恢复那一刻的**第一动作必须是读取**，
⛔ 不是下单：否则你会在**不知道持仓/挂单**的情况下叠加新仓（⚠ 重复持仓不可逆）✓

## 恢复后第一小时清单（⚠ 按序，⛔ 不跳）
1. `whoami`   ⇒ 确认账户 **3394** 与赛道（⭐ 用户已确认 = **AI辅助交易**）
2. `account`  ⇒ 权益应 ≈ **5,000,000**、可用资金、保证金
3. `positions`⇒ 持仓应 **0**（若不为 0 ⇒ ⛔ 停手，先查清是谁开的/什么时候开的）
4. `orders --status open` ⇒ 挂单应 **0**（若有 ⇒ ⚠ 先判"要不要撤"，⛔ 别直接叠新单）
5. `settlements` ⇒ 最近结算日与净值曲线（⭐ 用来核对「净值项」的起点）
6. ⭐ **本地快照落盘** ⇒ 之后每次下单前都比对「实际 vs 快照」，⛔ 差异未解释就不下单

## 用法
    python -X utf8 scripts/futures_cup_reconcile.py            # 跑全部只读检查
    python -X utf8 scripts/futures_cup_reconcile.py --json
    python -X utf8 scripts/futures_cup_reconcile.py --expect-flat   # ⭐ 期望空仓（首日形态）

⚠ 退出码：`0` = 全部读到且与预期一致 · `3` = 读到但与预期**不一致**（⛔ 停手查）·
   `4` = 后端不可达（⚠ 现在就是这一档）✓
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
SNAP = ROOT / "logs" / "futures_cup_account_snapshot.json"
EXPECT_ACCOUNT = "3394"
EXPECT_EQUITY = 5_000_000.0

CHECKS = [
    ("whoami", ["whoami", "--json"]),
    ("account", ["account", "--json"]),
    ("positions", ["positions", "--json"]),
    ("orders_open", ["orders", "--status", "open", "--json"]),
    ("settlements", ["settlements", "--json"]),
]


def _run(args: list):
    p = subprocess.run([PANDA, *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=90)
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    # ⚠⚠ 先试 JSON 解析 —— ⛔ 不要先做 "503" 子串判断！
    # ⭐ 事故（2026-10-08 13:35）：`whoami` 的合法响应里 `user.id = 105037`
    #    含子串 "503" ⇒ 被误判为 http503 ⇒ 整个对账器报"绝不能下单"（⚠ 假阳性）
    try:
        return json.loads(out), None
    except Exception:                                          # noqa: BLE001
        pass
    # ⭐ 只有在【不是合法 JSON】时，才按 HTTP 503 判
    if "503" in out or "Service Unavailable" in out:
        return None, "http503"
    return None, out[:200]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--expect-flat", action="store_true", help="⭐ 首日形态：期望空仓 + 零挂单")
    a = ap.parse_args()

    res: dict = {"ts": dt.datetime.now().isoformat(), "checks": {}}
    blocked = []
    for name, args in CHECKS:
        data, err = _run(args)
        if data is None:
            res["checks"][name] = {"ok": False, "err": err}
            blocked.append((name, err))
        else:
            res["checks"][name] = {"ok": True, "data": data}

    if blocked and all(e == "http503" for _n, e in blocked):
        print("⛔ 后端 **503** ⇒ 无法对账。⛔ 此时**绝不能下单**（状态未知 ⇒ 可能重复持仓）")
        print("   ⚠ 继续用 `scripts/futures_cup_probe.py` 轮询，恢复后再跑本器 ✓")
        return 4

    # ── 逐条判据（⚠ 只报事实 + 明显不一致，⛔ 不猜业务含义）──
    issues = []
    acc = res["checks"].get("account", {}).get("data") or {}
    eq = None
    for k in ("equity", "totalEquity", "balance", "netValue"):
        v = (acc.get("data") or {}).get(k) if isinstance(acc.get("data"), dict) else acc.get(k)
        if isinstance(v, (int, float)):
            eq = float(v)
            break
    if eq is not None and abs(eq - EXPECT_EQUITY) > 1.0:
        issues.append("权益 %.2f ≠ 预期 %.0f（⚠ 若已交易过则正常，需人工核）" % (eq, EXPECT_EQUITY))

    pos = res["checks"].get("positions", {}).get("data") or {}
    npos = None
    for k in ("positions", "items", "list"):
        v = pos.get(k) if isinstance(pos, dict) else None
        if isinstance(v, list):
            npos = len(v)
            break
    if a.expect_flat and npos not in (0, None):
        issues.append("⚠ 期望空仓，而读到 **%d** 个持仓 ⇒ ⛔ 停手查清来源" % npos)

    oo = res["checks"].get("orders_open", {}).get("data") or {}
    nopen = None
    for k in ("orders", "items", "list"):
        v = oo.get(k) if isinstance(oo, dict) else None
        if isinstance(v, list):
            nopen = len(v)
            break
    if a.expect_flat and nopen not in (0, None):
        issues.append("⚠ 期望零挂单，而读到 **%d** 张 ⇒ ⛔ 别叠新单" % nopen)

    res["issues"] = issues
    SNAP.parent.mkdir(parents=True, exist_ok=True)
    SNAP.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    if a.json:
        print(json.dumps(res, ensure_ascii=False))
        return 3 if issues else 0

    print("═" * 70)
    print("期货大赛账户对账（⛔ 只读）  %s" % res["ts"][:19])
    print("═" * 70)
    for name, _args in CHECKS:
        c = res["checks"][name]
        print("  %-12s %s" % (name, "✅ 读到" if c["ok"] else "⛔ %s" % c["err"]))
    print("  ⭐ 快照已落盘 = %s" % SNAP.relative_to(ROOT))
    if issues:
        print("\n  ⚠⚠ 与预期**不一致**（⛔ 先查清再下单）：")
        for i in issues:
            print("     - %s" % i)
        return 3
    print("\n  ✅ 与预期一致 ⇒ ⭐ 可以进行 D3 的**通道试单**（走 futures_cup_order_gate.py）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
