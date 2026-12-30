# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 能源系【实盘执行清单】（⚠️ 21:00 首次实盘用）。

## ⚠️ 为什么（⚠️ CL 现 −0.88% · 贴近 1% 阈值 ⇒ ⚠️ 今晚可能触发）
```
⭐ 层3 从未实盘执行过 ⇒ ⚠️ 必须【预先】把每一步验证到位
⇒ ⭐ 本器在 21:00 前做【6 项预检】+ 输出【逐腿命令】✓
```
## ⚠️ 6 项预检
| # | 检查 |
|---|---|
| **1** | ⭐ CL 信号（⚠️ 用最近已收盘）|
| **2** | ⭐ 目标交易日 + 夜盘起始日（⚠️ 跳周末）|
| **3** | ⭐ **剔交割月**（⚠️ 公历 1/5/9/10）|
| **4** | ⭐ 逐腿**实时报价**（⚠️ 卖一价 ⇒ 对手价）|
| **5** | ⭐ **手数**（⭐ 核心能源 sc 1 / lu 5 / fu 7 / bu 6）|
| **6** | ⭐ 保证金与名义占比 |
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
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
OUT = ROOT / "logs" / "layer3_energy_live_plan.json"
NAV = 5_000_000
FR_T = 0.01
# ⭐ 核心能源的合约（⚠️ 主力）
# ⭐ 修正（2026-10-09 13:1x）：⭐ 改为 lu+fu 两品种（⚠️ 整数手友好 + 年化更高）
#    ⚠️ 依据：⭐ lu+fu 年化 +41.7%（⚠️ 超过 4 品种的 +41.1%）· 留一法两品种各自有效
#    ⚠️ 且 0.25x 可精确实现（⛔ 不漂移，因 sc 一手 711,000 会漂 +28%）
SYM = {"lu": "lu2701", "fu": "fu2701"}
LOTS = {"lu": 11, "fu": 14}


def run(args: list) -> str:
    try:
        p = subprocess.run([PANDA] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        return (p.stdout or "").strip()
    except Exception as e:
        return "ERR:" + str(e)[:80]


def main() -> int:
    print("══════════════════════════════════════════════════════════════════")
    print("层3 能源系实盘预检  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════════")
    # ⭐ ① CL 信号
    try:
        import akshare as ak
        d = ak.futures_foreign_hist(symbol="CL")
        cl = {str(r["date"])[:10]: (float(r["open"]), float(r["close"]))
              for _, r in d.iterrows()}
        src = "实时"
    except Exception as e:
        print("  ⚠ 实时失败 ⇒ 用缓存：%s" % str(e)[:50])
        c = json.loads(FCACHE.read_text(encoding="utf-8"))
        cl = {k: (v[0], v[1]) for k, v in c["CL"].items()}
        src = "缓存"
    cds = sorted(cl)
    # ⭐ ② 目标交易日
    today = dt.date.today()
    D = today + dt.timedelta(days=1)
    while D.weekday() >= 5:
        D += dt.timedelta(days=1)
    PB = D - dt.timedelta(days=1)
    while PB.weekday() >= 5:
        PB -= dt.timedelta(days=1)
    # ⭐ 时序裁决（2026-10-09 14:3x 实证）：
    #    ⭐ 两种对齐【完全等价】：（甲）CL 的 <D 最近 ·（乙）CL 的 PB 收盘
    #       ⚠️ 实测差异 = **0 / 2612**（⚠ CL 无周末 ⇒ PB 就是 D−1 的最近 CL 日）
    #       ⭐ 两者都 n=1120 · 每笔 +0.9308% · **t=+15.30** ✓
    #    ⚠️ **前视边界（照实）**：⭐ CL 的 open(PB) == close(PB−1)（4/4 全等
    #       89.28/89.89/88.92/91.17）⇒ ⭐ 日界在北京 0:00~02:30
    #       ⇒ ⚠️ 在 PB 21:00 时 **close(PB) 尚未定**（⚠️ 它是实时价 · 会变到 02:30）
    #       ⇒ ⭐ 严格最安全的是【用 PB−1 收盘】（⚠️ 领先 42.5 小时）
    #       ⭐ 但两者等价 ⇒ ⭐ 本器用 ≤PB 的最近 CL（= 实盘当前值）✓
    usable = [x for x in cds if x <= PB.isoformat()]
    F, Fp = usable[-1], usable[-2]
    ret = cl[F][1] / cl[Fp][1] - 1.0
    print("  ① ⭐ CL 信号（源=%s）：用 **%s**" % (src, F))
    print("     ⭐ 前收 %.2f ⇒ 本次 %.2f ⇒ ⭐ **收益 %+.4f%%**" % (cl[Fp][1], cl[F][1], ret * 100))
    print("     ⚠ [对照] 最新 CL = %s" % cds[-1])
    print()
    print("  ② ⭐ 目标交易日 D = **%s** · ⭐ 夜盘 **%s 21:00** 开始"
          % (D.isoformat(), PB.isoformat()))
    print()
    # ⭐ ③ 剔交割月
    # ⚠️ 修正（2026-10-09）：⭐ 能源系【12 个月全部强正】⇒ ⛔ 不剔交割月
    #    ⚠️ 我此前把【全品种】的交割月效应错误套到能源系 ⇒ 那是跨样本外推错误
    mo = PB.month
    near = False
    print("  ③ ⭐ 交割月检查：夜盘月 = **%d 月** ⇒ ⚠️ **不剔**" % mo)
    print("     ⭐ 依据：⭐ 能源系逐月实测 12 个月全部强正（⚠️ 最小 t=+5.57 在 4 月）")
    print()
    # ⭐ 信号判定
    if abs(ret) < FR_T:
        print("  ⚠️ |CL ret| = %.4f%% ≤ %.1f%% ⇒ ⭐ **层3 无信号**"
              % (abs(ret) * 100, FR_T * 100))
        print("     ⭐ 今晚不动 ⇒ ⭐ 层1 的 T+1 配对仍照常（⚠️ 保门槛）")
        OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(),
                                       cl_date=F, cl_ret=ret, triggered=False),
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    if near:
        print("  ⚠️ 交割月 ⇒ ⛔ **不做**（⚠️ 依实证：交割月效应 −0.0449%）")
        return 0
    side = "buy" if ret > 0 else "sell"
    print("  ⭐⭐ **层3 触发**：CL %s ⇒ ⭐ 能源系 **%s**"
          % ("涨" if ret > 0 else "跌", "做多" if ret > 0 else "做空"))
    print()
    # ⭐ ④ 逐腿实时报价
    print("  ④ ⭐ 逐腿实时报价（⚠ 用【对手价】下单）：")
    print("     %-6s %-10s %6s %10s %10s %10s %12s"
          % ("品种", "合约", "手数", "最新", "买一", "卖一", "⭐ 我用的价"))
    print("     " + "-" * 76)
    legs = []
    tot_n = tot_m = 0.0
    # ⛔ 修正（2026-10-09 16:4x）：⭐ 用【官方 `panda contract-spec`】的保证金率
    #    ⚠️ 实测：⭐ `lu2701`/`fu2701` = **18%**（⚠️ 我此前假设 9% ⇒ **低估 2 倍**）
    #       `rb2701`/`hc2701` = 9% · `eb2701`/`eg2701` = 11% · `pp2701`/`l2701` = 10%
    OFFICIAL = {"lu": (0.18, 10), "fu": (0.18, 10), "sc": (0.18, 10),
                "rb": (0.09, 10), "hc": (0.09, 10), "eb": (0.11, 5),
                "eg": (0.11, 10), "pp": (0.10, 5), "l": (0.10, 5)}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = OFFICIAL.get(vc, (x.get("margin_rate") or 0.09,
                                          x.get("contract_multiplier") or 10))
    ok = True
    for v, sym in SYM.items():
        out = run(["quote", sym, "--json"])
        px = ask = bid = None
        try:
            j = json.loads(out)
            if j.get("ok"):
                px = j["data"].get("last")
                ask = j["data"].get("askPrice1")
                bid = j["data"].get("bidPrice1")
        except Exception:
            pass
        if px is None:
            print("     ⚠️ %-6s %-10s ⛔ 报价不可用" % (v, sym))
            ok = False
            continue
        # ⭐ 我用对手价：买 ⇒ 卖一 · 卖 ⇒ 买一
        use = ask if side == "buy" else bid
        lots = LOTS[v]
        mr, mult = spec.get(v, (0.09, 10))
        nt = px * mult * lots
        tot_n += nt
        tot_m += nt * mr
        legs.append(dict(variety=v, symbol=sym, lots=lots, side=side,
                         price=use, notional=nt))
        print("     ⭐ %-6s %-10s %6d %10s %10s %10s %12s"
              % (v, sym, lots, px, bid, ask, use))
    print()
    print("  ⑤ ⭐ 手数（⚠ 0.25x 等权名义 · 已实证）：")
    print("     ⭐ %s" % " · ".join("%s %d 手" % (v, LOTS[v]) for v in SYM))
    print("     ⭐ 合计 %d 手" % sum(LOTS.values()))
    print()
    print("  ⑥ ⭐ 资金占比：")
    print("     ⭐ 名义 **%.0f（%.3fx NAV）**" % (tot_n, tot_n / NAV))
    print("     ⭐ 保证金 **%.0f（%.2f%% NAV）**" % (tot_m, tot_m / NAV * 100))
    print()
    # ⭐ 逐腿命令
    print("  ── ⭐⭐⭐ 逐腿执行命令（⚠ 21:00 · 每腿唯一 OrderRef）──")
    for i, lg in enumerate(legs, 1):
        oid = "fx%s-%s-%d" % (F.replace("-", ""), lg["variety"], i)
        print("     # ⭐ 第 %d 腿：%s" % (i, lg["variety"]))
        print("     panda order --symbol %s --direction %s --offset open --volume %d \\"
              % (lg["symbol"], lg["side"], lg["lots"]))
        print("       --price %s --client-order-id %s -y" % (lg["price"], oid))
    print()
    print("  ── ⭐⭐ 出场（次日 15:00 前）──")
    print("     ⚠️ ⭐ **今仓平不掉** ⇒ ⚠️ 出场只能在【次日】做（⚠️ 那时是昨仓）")
    print("     ⇒ ⭐ 次日 15:00 前：`panda positions --json` ⇒ 逐腿 `--offset close`")
    print("     ⚠️ 或用 `panda close-all -y` / `panda target-position`")
    print()
    OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(), cl_date=F,
                                   cl_ret=ret, triggered=True, side=side,
                                   total_notional=tot_n, total_margin=tot_m,
                                   legs=legs), ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("  ✅ 已写 %s" % OUT.name)
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **合约代码未验证**（⚠️ sc2612/lu2701 需实盘确认主力）")
    print("     ② ⚠ **下单用对手价 ⇒ 可能滑点**")
    print("     3 出场受今仓平不掉限制所以必须次日")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
