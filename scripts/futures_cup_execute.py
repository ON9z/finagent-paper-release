# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 执行脚本：⭐ 先平仓 → 再按清单建仓（⚠ 逐笔重试 + 限速）。

## 为什么
⭐ **夜盘 21:00 是下一个交易时段** ⇒ ⚠ **机会窗口有限** ⇒ ⭐ **要一把做完** ✓
⛔ **而柜台"缺少有效的柜台原始交易日"会拒** ⇒ ⭐ **所以每一笔都要重试 + 记录** ✓

## ⚠ 顺序（⚠ ⛔ 不许颠倒）
```
⭐ 第 1 步：⭐ 平掉遗留持仓（⚠ `close-all` → 失败则逐合约 `order --offset close`）
⭐ 第 2 步：⭐ 校验 `positions == []`
⭐ 第 3 步：⭐ 只有第 2 步通过，才按 10-09 清单建仓
```
## ⚠ 限流
⭐ `order` / `positions` 都算轮询类 ⇒ ⭐ **每步之间等 6 秒** ✓
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")


def run(args: list, retries: int = 3) -> str:
    for k in range(retries):
        p = subprocess.run([PANDA, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        if "rate_limit" in out or "限流" in out:
            print("        ⚠ 限流 ⇒ 等 8s")
            time.sleep(8)
            continue
        return out
    return ""


def positions() -> list:
    out = run(["positions", "--json"])
    try:
        return json.loads(out).get("data") or []
    except Exception:
        return []


def op_status(out: str) -> tuple:
    """⭐ 从下单输出里取操作号 ⇒ 再查回执"""
    oid = None
    for line in out.splitlines():
        if "操作号" in line:
            parts = line.split()
            if len(parts) >= 2 and len(parts[-1]) > 20:
                oid = parts[-1]
    if not oid:
        return ("no_operation_id", out[:160])
    time.sleep(8)
    r = run(["operation", "show", oid, "--json"])
    try:
        d = json.loads(r).get("data") or {}
        res = d.get("result") or {}
        return (res.get("status") or "?", res.get("message") or "")
    except Exception:
        return ("parse_failed", r[:160])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", default="logs/futures_cup_A_entry_20261009.json")
    ap.add_argument("--do-entry", action="store_true", help="⭐ 平仓成功后才建仓")
    ap.add_argument("--tries", type=int, default=3)
    a = ap.parse_args()
    # ⭐⭐ 2026-10-10 加（⭐ 用户批准的单执行者守卫 ✓）：⭐ 本器【会开新仓】⇒ ⭐ 无 `--dry` ⇒ 一律需显式授权 ✓
    try:
        from _fcup_guard import require_executor_confirmation
    except Exception:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from _fcup_guard import require_executor_confirmation
    require_executor_confirmation("futures_cup_execute.py", dry=False)
    print("══════════════════════════════════════════════════════════════")
    print("期货大赛 —— 执行（⚠ 先平仓 → 再建仓）")
    print("══════════════════════════════════════════════════════════════")

    # ══ 第 1 步：平仓 ══
    pos = positions()
    print("  ① 当前持仓：**%d** 个" % len(pos))
    for p in pos:
        print("     %s %s %s 手 · 开仓 %s · 现价 %s · 浮盈 %s"
              % (p.get("contractCode"), p.get("directionText"), p.get("position"),
                 p.get("openPrice"), p.get("lastPrice"), p.get("holdingPnl")))
    if pos:
        for i in range(1, a.tries + 1):
            print("  ── 平仓尝试 %d/%d（`close-all`）──" % (i, a.tries))
            out = run(["close-all", "-y"])
            st, msg = op_status(out)
            print("     ⭐ status=%s · %s" % (st, msg[:100]))
            if "active" in st:
                time.sleep(8)
                if not positions():
                    print("     ✅ 已平仓")
                    break
            # ⭐ 逐合约兜底
            for p in positions():
                c = p.get("contractCode", "").split(".")[0]
                if not c:
                    continue
                d = "sell" if (p.get("direction") or "long") == "long" else "buy"
                print("     ── 兜底逐合约：%s %s close 1 ──" % (d, c))
                o2 = run(["order", "--symbol", c, "--direction", d, "--offset", "close",
                          "--volume", str(p.get("closable") or 1),
                          "--client-order-id", "cls-%d-%s" % (i, c), "-y"])
                st2, msg2 = op_status(o2)
                print("        ⭐ status=%s · %s" % (st2, msg2[:90]))
            time.sleep(6)
            if not positions():
                print("     ✅ 已平仓")
                break
        pos = positions()
    if pos:
        print("  ⛔ **仍有持仓 ⇒ ⛔ 不建仓**（⚠ 纪律：双向通之前不开新仓）")
        return 3
    print("  ✅ 第 1 步完成：**空仓**（⚠ 通道双向通）")

    # ══ 第 3 步：建仓 ══
    if not a.do_entry:
        print("  ⚠ 未加 `--do-entry` ⇒ ⛔ 不建仓（⚠ 只做到平仓）")
        return 0
    f = ROOT / a.entry
    if not f.exists():
        print("  ⛔ 找不到清单 `%s`" % a.entry)
        return 4
    d = json.loads(f.read_text(encoding="utf-8"))
    legs = d["legs"]
    print("  ③ 建仓：**%d 腿**（⚠ 总名义 %.0f 元）" % (len(legs), d.get("total_notional", 0)))
    ok, fail = 0, 0
    for k, lg in enumerate(legs, 1):
        sym = lg["contract_hint"] or lg["symbol"]
        direc = "buy" if lg["side"] == "long" else "sell"
        # ⚠ 限价单（⚠ 用参考价）⇒ ⭐ 避免市价滑点
        px = lg.get("ref_px")
        args = ["order", "--symbol", sym, "--direction", direc, "--offset", "open",
                "--volume", str(lg.get("lots", 1)),
                "--client-order-id", "A1009-%02d-%s" % (k, sym), "-y"]
        if px:
            args += ["--price", str(px)]
        print("     [%2d/%d] %s %s × %s @ %s" % (k, len(legs), sym, direc,
                                                lg.get("lots", 1), px or "市价"))
        out = run(args)
        st, msg = op_status(out)
        print("            ⭐ %s · %s" % (st, msg[:90]))
        if "active" in st:
            ok += 1
        else:
            fail += 1
        time.sleep(2.5)
    print()
    print("  ── 建仓结果：⭐ 受理 **%d** · ⛔ 拒绝 **%d** ──" % (ok, fail))
    time.sleep(8)
    p2 = positions()
    print("  ⭐ 现在持仓 **%d** 个" % len(p2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
