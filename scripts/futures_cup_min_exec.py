# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 最小足迹执行器：⭐ 「平旧仓 → 开新仓 → 当次平掉」＝ 一次往返。

## 为什么（⚠ 由实测推出的硬规则）
```
⭐ tradeCount=1（有开仓成交）但 ⛔ tradingDays=0   ⇒ ⭐ 光是开仓【不算】有效交易日
```
⇒ ⭐⭐ **所以每次必须【往返】**（开 + 平）⇒ ⭐ **本器在一个交易时段里做完三步** ✓

## ⚠ 顺序（⛔ 不许颠倒）
```
⭐ 第 1 步：平掉【所有】遗留持仓（⚠ close-all → 失败则逐笔平）
⭐ 第 2 步：校验 positions == []
⭐ 第 3 步：开 1 手最小品种（⚠ 市价单 ⇒ 确保成交）
⭐ 第 4 步：校验已建仓
⭐ 第 5 步：当次【平掉】它（⚠ 完成往返 ⇒ 这才产生有效交易日）
```
⚠ **每一步都在日志里留痕**（⚠ 含 `operationId` 与拒绝理由原文）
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
LOG = ROOT / "logs" / "futures_cup_exec_min.log"


def log(msg: str) -> None:
    line = "%s %s" % (dt.datetime.now().isoformat(timespec="seconds"), msg)
    print(line, flush=True)
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def run(args: list, retries: int = 3) -> str:
    for _ in range(retries):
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


def op_of(out: str) -> str | None:
    for line in out.splitlines():
        if "操作号" in line:
            parts = line.split()
            if parts and len(parts[-1]) > 20:
                return parts[-1]
    return None


def status(out: str) -> tuple:
    oid = op_of(out)
    if not oid:
        # ⚠ 没有操作号 ⇒ 直接拒绝（⚠ 把原文留下）
        tail = [l for l in out.splitlines() if "拒绝" in l or "✗" in l or "未就绪" in l]
        return ("rejected", (tail[0] if tail else out[:160]))
    time.sleep(8)
    try:
        d = json.loads(run(["operation", "show", oid, "--json"])).get("data") or {}
        r = d.get("result") or {}
        return (r.get("status") or "?", "%s | op=%s" % (r.get("message") or "", oid[:12]))
    except Exception:
        return ("parse_failed", oid[:12])


def show_pos(tag: str) -> list:
    ps = positions()
    log("  %s 持仓 = **%d** 个：%s" % (tag, len(ps), " ".join(
        "%s×%s(%s)" % (p.get("contractCode"), p.get("position"),
                       p.get("directionText")) for p in ps) or "（空）"))
    return ps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="c", help="⭐ 最小品种（⚠ 品种码，CLI 自动解析活跃合约）")
    ap.add_argument("--lots", type=int, default=1)
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--skip-open", action="store_true", help="⚠ 只平不建")
    ap.add_argument("--overnight", action="store_true", default=True, help="⭐ 保险做法：再开 1 手留仓过夜（⚠ 默认开）")
    ap.add_argument("--no-overnight", dest="overnight", action="store_false", help="⚠ 不留仓")
    a = ap.parse_args()
    # ⭐⭐ 2026-10-10 加（⭐ 用户批准的单执行者守卫 ✓）：⭐ 本器【无 --dry 旗标】⇒ ⭐ 一律需显式授权 ✓
    #     ⚠️ 本器是【夜盘下单】的来源（`min-overn-*`）⇒ ⭐ 守卫优先级最高 ✓
    try:
        from _fcup_guard import require_executor_confirmation
    except Exception:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from _fcup_guard import require_executor_confirmation
    require_executor_confirmation("futures_cup_min_exec.py", dry=False)
    log("════════ 最小足迹执行（平旧 → 开新 → 当次平）════════")

    # ══ 第 1 步：平掉所有遗留（⚠ 三层对策：close-all → 逐笔 → target-position 归零）══
    ps = show_pos("①")
    if ps:
        for i in range(1, a.tries + 1):
            log("  ── 第 %d 轮平仓（⚠ 三层）──" % i)
            # ⭐ 第 0 层：撤掉所有挂单（⚠ close-all 会被活动委托拒绝）
            log("     [0] cancel-all（⚠ 清挂单，否则 close-all 会被拒）")
            st0, msg0 = status(run(["cancel-all", "-y"]))
            log("         ⭐ %s · %s" % (st0, msg0[:100]))
            time.sleep(3)
            # ⭐ 第 1 层：close-all
            log("     [1] close-all")
            st, msg = status(run(["close-all", "-y"]))
            log("         ⭐ %s · %s" % (st, msg[:120]))
            if "active" in st:
                time.sleep(8)
                if not positions():
                    break
            # ⭐ 第 2 层：逐笔 order --offset close
            for p in positions():
                c = (p.get("contractCode") or "").split(".")[0]
                if not c:
                    continue
                d = "sell" if (p.get("direction") or "long") == "long" else "buy"
                log("     [2] 逐笔：%s %s close %s" % (d, c, p.get("closable") or 1))
                st2, msg2 = status(run(["order", "--symbol", c, "--direction", d,
                                        "--offset", "close",
                                        "--volume", str(p.get("closable") or 1),
                                        "--client-order-id", "min-%d-%s" % (i, c), "-y"]))
                log("         ⭐ %s · %s" % (st2, msg2[:110]))
            time.sleep(5)
            if not positions():
                break
            # ⭐ 第 3 层：target-position 归零（⚠ 服务端编排 ⇒ 可能自动处理"平今"）
            for p in positions():
                c = (p.get("contractCode") or "").split(".")[0]
                if not c:
                    continue
                tgt = json.dumps([{"symbol": c,
                                   "direction": p.get("direction") or "long",
                                   "volume": 0}], ensure_ascii=False)
                log("     [3] target-position 归零：%s" % tgt)
                st3, msg3 = status(run(["target-position", "--targets", tgt,
                                        "--client-request-id", "min-tp-%d-%s" % (i, c),
                                        "-y"]))
                log("         ⭐ %s · %s" % (st3, msg3[:110]))
            time.sleep(6)
            if not positions():
                break
        ps = show_pos("① 之后")
    if ps:
        log("  ⛔ **仍有持仓 ⇒ ⛔ 不建仓**（⚠ 纪律）")
        return 3
    log("  ✅ 第 1 步完成：**空仓**")

    if a.skip_open:
        log("  ⚠ `--skip-open` ⇒ 只平不建，结束")
        return 0

    # ══ 第 3 步：开仓（⚠ 市价单）══
    log("  ③ 开仓：%s × %d 手（⭐ 市价单）" % (a.symbol, a.lots))
    st, msg = status(run(["order", "--symbol", a.symbol, "--direction", "buy",
                          "--offset", "open", "--volume", str(a.lots),
                          "--client-order-id", "min-open-%s" % dt.datetime.now().strftime("%H%M%S"),
                          "-y"]))
    log("     ⭐ %s · %s" % (st, msg[:120]))
    if "active" not in st:
        log("  ⛔ **开仓被拒 ⇒ 停止**（⚠ 原文已留痕）")
        return 4
    time.sleep(8)
    ps = show_pos("③ 之后")
    if not ps:
        log("  ⚠ **开仓未成交 ⇒ 无持仓**（⚠ 无法往返 ⇒ 不产生有效交易日）")
        return 5

    # ══ 第 5 步：当次平掉（⚠ 完成往返）══
    log("  ⑤ 当次平掉（⭐ 完成往返 ⇒ 这才产生有效交易日）")
    st, msg = status(run(["order", "--symbol", a.symbol, "--direction", "sell",
                          "--offset", "close", "--volume", str(a.lots),
                          "--client-order-id", "min-close-%s" % dt.datetime.now().strftime("%H%M%S"),
                          "-y"]))
    log("     ⭐ %s · %s" % (st, msg[:120]))
    time.sleep(8)
    ps = show_pos("⑤ 之后")
    if not ps:
        log("  ⭐⭐ **往返完成 ⇒ 空仓** ⇒ ⭐ 满足口径 A（当日有成交）")
    else:
        log("  ⚠ **往返未完成 ⇒ 仍有持仓** ⇒ ⚠ 下次再平")

    # ══ 第 6 步：再开 1 手（⚠ 保险做法：满足口径 B「持仓过夜」）══
    if a.overnight:
        log("  ⑥ 再开 %d 手（⭐ 保险做法：持仓过夜 ⇒ 满足口径 B）" % a.lots)
        st, msg = status(run(["order", "--symbol", a.symbol, "--direction", "buy",
                              "--offset", "open", "--volume", str(a.lots),
                              "--client-order-id", "min-overn-%s"
                              % dt.datetime.now().strftime("%H%M%S"), "-y"]))
        log("     ⭐ %s · %s" % (st, msg[:120]))
        time.sleep(8)
        ps = show_pos("⑥ 之后")
        if ps:
            log("  ⭐⭐ **留仓成功 ⇒ 同时满足口径 A 与 B**")
        else:
            log("  ⚠ **留仓未成交 ⇒ 只有口径 A**")
    log("  ⭐ 下一步：跑 `scripts/futures_cup_valid_day_tracker.py` 看 tradingDays"
        "（⚠ **真判据在次日 20:35 结算之后**）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
