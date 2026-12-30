# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 每日循环执行器：⭐ 平昨仓 → 开 1 手 SHFE 低名义 → 留过夜。

## 为什么（⚠ 由今晚的实测规则推出）
```
⭐ 规则：⛔ 今仓平不掉；⭐ 昨仓可以平      （⚠ 21:01 平掉 BU2701 昨仓成功；⚠ 21:08 平 RB2701 今仓被拒）
⭐ DCE 品种开仓被"行情时间超前"拒；⭐ SHFE 品种可开   （⚠ c2611 被拒；rb2701 成交）
```
⇒ ⭐⭐ **所以每日循环 = 【平昨仓 → 开 1 手 SHFE 低名义 → 留过夜】** ✓

## ⚠ 品种选择（⭐ SHFE · 低名义 · 高流动性）
| 品种 | 名义 | 判定 |
|---|---|---|
| ⭐ **`rb2701`** | ≈ **30,840** | ⭐ **默认**（⚠ 已实测开仓成功）|
| ⚠ `hc2701` | ≈ 32,510 | 备选 |
| ⚠ 更低的 SHFE 品种 | — | ⚠ 待查 |

## ⚠ 安全
⛔ 不打印凭据 · ⭐ 每步留痕（含 `operationId` 与拒绝理由原文）· ⚠ 限流自动等待
"""
from __future__ import annotations

import argparse
import datetime as dt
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
LOG = ROOT / "logs" / "futures_cup_daily_cycle.log"


def log(msg: str) -> None:
    line = "%s %s" % (dt.datetime.now().isoformat(timespec="seconds"), msg)
    print(line, flush=True)
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def run(args: list, tries: int = 3) -> str:
    for _ in range(tries):
        p = subprocess.run([PANDA, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        if "限流" in out or "rate_limit" in out:
            log("     ⚠ 限流 ⇒ 等 8s")
            time.sleep(8)
            continue
        return out
    return ""


def positions() -> list:
    try:
        return json.loads(run(["positions", "--json"])).get("data") or []
    except Exception:
        return []


def status(out: str) -> tuple:
    oid = None
    for line in out.splitlines():
        if "操作号" in line:
            parts = line.split()
            if parts and len(parts[-1]) > 20:
                oid = parts[-1]
    if not oid:
        tail = [l for l in out.splitlines()
                if any(k in l for k in ("拒绝", "✗", "不足", "超前", "未就绪"))]
        return ("rejected", (tail[0].strip() if tail else out[:180]))
    time.sleep(8)
    try:
        d = json.loads(run(["operation", "show", oid, "--json"])).get("data") or {}
        r = d.get("result") or {}
        return (r.get("status") or "?", "%s | op=%s" % (r.get("message") or "", oid[:12]))
    except Exception:
        return ("parse_failed", oid[:12])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="rb2701", help="⭐ SHFE 低名义品种（⚠ 默认 rb2701）")
    ap.add_argument("--lots", type=int, default=1)
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--dry", action="store_true", help="⚠ 只预演")
    a = ap.parse_args()
    # ⭐⭐ 2026-10-10 加（⭐ 用户批准的单执行者守卫 ✓）：⭐ 未声明 FCUP_EXECUTOR_CONFIRMED=1 时拒绝下单 ✓
    try:
        from _fcup_guard import require_executor_confirmation
    except Exception:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from _fcup_guard import require_executor_confirmation
    require_executor_confirmation("futures_cup_daily_cycle.py", dry=bool(a.dry))
    log("════════ 每日循环：平昨仓 → 开新仓 → 留过夜 ════════")
    log("  ⭐ 品种 = %s · 手数 = %d · 预演 = %s" % (a.symbol, a.lots, a.dry))

    ps = positions()
    log("  ① 当前持仓 **%d** 个：%s" % (len(ps), " ".join(
        "%s×%s(td=%s,yd=%s)" % (p.get("contractCode"), p.get("position"),
                                p.get("tdPosition"), p.get("ydPosition"))
        for p in ps) or "（空）"))

    # ══ 平掉【昨仓】（⚠ 今仓平不掉 ⇒ 跳过并说明）══
    closed = 0
    for p in ps:
        yd = p.get("ydPosition") or 0
        c = (p.get("contractCode") or "").split(".")[0]
        if yd <= 0:
            log("     ⚠ %s 是【今仓】（yd=%s）⇒ ⛔ 平不掉 ⇒ 跳過（⚠ 留过夜）" % (c, yd))
            continue
        d = "sell" if (p.get("direction") or "long") == "long" else "buy"
        log("     ⭐ %s 是【昨仓 %s 手】⇒ 平掉" % (c, yd))
        for i in range(1, a.tries + 1):
            args = ["order", "--symbol", c, "--direction", d, "--offset", "close",
                    "--volume", str(yd), "--client-order-id",
                    "cyc-%s-%d" % (dt.datetime.now().strftime("%m%d%H%M"), i)]
            if not a.dry:
                args.append("-y")
            else:
                args.append("--dry-run")
            st, msg = status(run(args))
            log("        ⭐ %s · %s" % (st, msg[:110]))
            if "active" in st or "filled" in st:
                closed += 1
                break
            time.sleep(4)
        time.sleep(5)

    # ══ 开 1 手（⚠ 留过夜）══
    log("  ② 开 %s × %d 手（⭐ 市价 · 留过夜）" % (a.symbol, a.lots))
    args = ["order", "--symbol", a.symbol, "--direction", "buy", "--offset", "open",
            "--volume", str(a.lots), "--client-order-id",
            "cyc-open-%s" % dt.datetime.now().strftime("%m%d%H%M%S")]
    if not a.dry:
        args.append("-y")
    else:
        args.append("--dry-run")
    st, msg = status(run(args))
    log("     ⭐ %s · %s" % (st, msg[:120]))

    time.sleep(8)
    ps2 = positions()
    log("  ③ 结果持仓 **%d** 个：%s" % (len(ps2), " ".join(
        "%s×%s(yd=%s)" % (p.get("contractCode"), p.get("position"), p.get("ydPosition"))
        for p in ps2) or "（空）"))
    log("  ⭐ 平掉 **%d** 笔 · ⚠ 今日成交需另查 `panda trades --date today`" % closed)
    log("  ⭐ 下一步：⭐ **10-09 20:35 后跑 `futures_cup_valid_day_tracker.py`** 看 `tradingDays`")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
