# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 每日决策树（⚠️ 层1 + 层3 的统一执行）。

## ⚠️ 为什么（⚠️ 2026-10-09 发现的问题）
```
⚠️ 层1 与层3 会【方向冲突】（⚠️ `fu` 同时在两处）
⇒ ⭐ 我建了【统一持仓规则】⇒ ⭐ **现在需要【可执行的决策树】** ✓
```
## ⚠️ 决策树（⭐ 每个交易日）
| 时点 | ⭐ 条件 | ⭐ 动作 |
|---|---|---|
| **09:00** | ⭐ **无条件** | ⭐ **平掉所有昨仓**（`close_all_yd.py`）|
| **09:05** | ⭐ **今晚有层3 信号?** | ⭐ 有 ⇒ ⭐ **层1【不做】**（⚠️ 等 21:00 层3）|
| **09:05** | ⭐ 今晚【无】层3 信号 | ⭐ 层1 开 1 手（⭐ 用 `eb`/`pp`/`l`/`eg`）|
| **21:00** | ⭐ **\|CL ret\| ≥ 1%** | ⭐ **层3 建仓**（⭐ `lu` 11 · `fu` 14 · 0.244x）|
| **21:00** | ⭐ \|CL ret\| < 1% | ⭐ 不动 |

## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ 读实时 CL ⇒ **判断今晚是否有层3 信号** |
| **2** | ⭐ 读持仓 ⇒ 列出**待平的昨仓** |
| **3** | ⭐ **输出【今天的完整动作清单】**（⚠️ 含命令）|
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sqlite3
import subprocess
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
NAV = 5_000_000
# ⭐ 层1 轮换（⚠️ 已剔除 lu/fu）
ROT = ["eb", "pp", "l", "eg", "rb", "hc", "v", "bu"]
CONT = {"eb": "eb2701", "pp": "pp2701", "l": "l2701", "eg": "eg2701",
        "rb": "rb2701", "hc": "hc2701", "v": "v2701", "bu": "bu2701"}
# ⭐ 层3
L3 = {"lu": ("lu2701", 11), "fu": ("fu2701", 14)}


def run(a: list) -> str:
    try:
        p = subprocess.run([PANDA] + a, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        return (p.stdout or "").strip()
    except Exception as e:
        return "ERR:" + str(e)[:60]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lev", type=float, default=0.25)
    a = ap.parse_args()
    print("══════════════════════════════════════════════════════════════════")
    print("每日决策树  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════════")
    # ⭐ ① 目标交易日
    today = dt.date.today()
    D = today + dt.timedelta(days=1)
    while D.weekday() >= 5:
        D += dt.timedelta(days=1)
    PB = D - dt.timedelta(days=1)
    while PB.weekday() >= 5:
        PB -= dt.timedelta(days=1)
    print("  ⭐ 目标交易日 D = **%s** · 夜盘 **%s 21:00**" % (D.isoformat(), PB.isoformat()))
    print()
    # ⭐ ② CL 信号
    cl = {}
    src = "缓存"
    try:
        import akshare as ak
        d = ak.futures_foreign_hist(symbol="CL")
        for _, r in d.iterrows():
            cl[str(r["date"])[:10]] = float(r["close"])
        src = "实时"
    except Exception as e:
        print("  ⚠ 实时失败（%s）⇒ 用缓存" % str(e)[:40])
        c = json.loads(FCACHE.read_text(encoding="utf-8"))
        cl = {k: v[1] for k, v in c["CL"].items()}
    cds = sorted(cl)
    # ⛔ 修正（2026-10-09 14:2x）：⭐ 进场 = PB 21:00（属交易日 D）
    #    ⭐ 实证裁决：⭐ 信号 = **CL 的 PB 收盘**（t=+14.78）· ⛔ 不是 PB−1（t=−2.29）
    #    ⭐ 可得性：⭐ CL 的 open(PB) == close(PB−1)（4/4 全等）
    #       ⇒ ⭐ 日界在北京 0:00~02:30 ⇒ ⭐ **close(PB) 在 PB 02:30 已定** ✓
    #       ⇒ ⭐ 领先 18.5 小时 ⇒ ⛔ 无前视 ✓
    usable = [x for x in cds if x <= PB.isoformat()]
    F, Fp = usable[-1], usable[-2]
    ret = cl[F] / cl[Fp] - 1.0
    print("  ⭐ CL 信号（源=%s）：用 **%s** ⇒ 收益 **%+.4f%%**" % (src, F, ret * 100))
    l3_on = abs(ret) >= FR_T
    print("     ⭐ **层3 %s**（⚠ 阈值 %.1f%%）· ⭐ 方向 = **%s**"
          % ("✅ 触发" if l3_on else "⛔ 不触发", FR_T * 100,
             "做多" if ret > 0 else "做空"))
    print()
    # ⭐ ③ 持仓
    ps = []
    out = run(["positions", "--json"])
    try:
        j = json.loads(out)
        ps = (j.get("data") or []) if j.get("ok") else []
    except Exception:
        pass
    print("  ⭐ 当前持仓 %d 个：" % len(ps))
    yd_list = []
    for p in ps:
        cc = (p.get("contractCode") or "").split(".")[0]
        yd = p.get("ydPosition") or 0
        print("     ⭐ %-12s %-4s %s手 td=%s yd=%s 浮盈=%s"
              % (cc, p.get("directionText"), p.get("position"),
                 p.get("tdPosition"), yd, p.get("holdingPnl")))
        if yd > 0:
            yd_list.append(p)
    print()
    # ⭐ ④ 决策树输出
    print("  ── ⭐⭐⭐ 今日/次日【完整动作清单】──")
    print()
    print("  ⭐【09:00】无条件：平掉所有昨仓（⚠ %d 个）" % len(yd_list))
    if yd_list:
        for p in yd_list:
            cc = (p.get("contractCode") or "").split(".")[0]
            side = "sell" if "多" in str(p.get("directionText") or "") else "buy"
            print("     ⭐ `%s` %s %s 手 ⇒ `panda order --symbol %s --direction %s "
                  "--offset close --volume %s -y`"
                  % (cc, p.get("directionText"), p.get("ydPosition"), cc, side,
                     p.get("ydPosition")))
        print("     ⭐ 或一键：⭐ **`python -X utf8 scripts/close_all_yd.py`**")
    else:
        print("     ⚠️ 当前无昨仓 ⇒ ⭐ 跳过")
    print()
    print("  ⭐【09:05】层1 决策：")
    if l3_on:
        print("     ⛔ **今晚有层3 信号 ⇒ 层1【不做】**（⚠️ 避免方向冲突）")
        print("     ⭐ 成交由 21:00 的层3 提供")
    else:
        # ⭐ 选轮换品种（⚠️ 避开已持有）
        held = set((p.get("contractCode") or "").split(".")[0].lower() for p in ps)
        pick = None
        for v in ROT:
            if v.lower() not in held:
                pick = v
                break
        if pick:
            sym = CONT[pick]
            print("     ⭐ 层3 无信号 ⇒ ⭐ **层1 开 1 手**")
            print("     ⭐ 轮换选中：⭐ **`%s`**（⚠ 按往返成本升序）" % sym)
            print("     ⭐ `panda order --symbol %s --direction buy --offset open "
                  "--volume 1 --price <卖一价> --client-order-id l1-%s -y`"
                  % (sym, F.replace("-", "")))
        else:
            print("     ⚠️ 轮换品种都用完 ⇒ ⚠️ 跳过")
    print()
    print("  ⭐【21:00】层3 决策：")
    if l3_on:
        side = "sell" if ret > 0 else "buy"   # ⚠️ CL 涨 ⇒ 做多（buy）；跌 ⇒ 做空（sell）
        side = "buy" if ret > 0 else "sell"
        print("     ⭐ **建仓**（%s）· ⚠️ 用【对手价】· 每腿唯一 OrderRef：" % side)
        for v, (sym, lots) in L3.items():
            print("     ⭐ `panda order --symbol %s --direction %s --offset open "
                  "--volume %d --price <对手价> --client-order-id fx%s-%s -y`"
                  % (sym, side, lots, F.replace("-", ""), v))
        print("     ⭐ 名义 0.244x · 保证金 ≈ 4.66%% NAV")
    else:
        print("     ⛔ 无信号 ⇒ 不动")
    print()
    # ⭐ ⑤ 门槛
    print("  ── ⭐ 硬门槛 ──")
    print("     ⭐ 今日成交 = %s" % ("✅ 已有" if ps else "⚠️ 尚无"))
    print("     ⚠️ **必须每日有成交**（⚠️ 月度 ≥10 · 全赛程 ≥60）")
    print()
    print("  ⚠ 四条铁律（照实）：")
    print("     ① ⭐ 唯一 OrderRef  ② ⭐ 对手价  ③ ⭐ 时段内  ④ ⭐ 21:00 一次性")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
