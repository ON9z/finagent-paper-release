# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 实盘执行器 v2（⚠️ 综合 vol target + 实测成本 + 官方保证金）。

## ⭐ 本器整合（⚠️ 全部已 OOS 验证）
| # | ⭐ 改进 | ⭐ 依据 |
|---|---|---|
| **1** | ⭐ **波动率目标化** | ⭐ OOS IR 7.09 → **9.01** · 回撤 −4.65% → **−2.61%** |
| **2** | ⭐ **实测滑点 1.8 bps** | ⭐ 效应/成本 **7.4 → 19.5** |
| **3** | ⭐ **官方保证金 18%** | ⭐ `panda contract-spec` 实测 |
| **4** | ⭐ **信号 = CL 的 PB 收盘** | ⭐ 实证裁决（⚠️ t=+14.78 vs PB−1 的 −2.29）|
| **5** | ⛔ **不剔交割月** | ⭐ 能源系 12 个月全强正 |
| **6** | ⛔ **不设止损** | ⭐ 代理分证明无止损更优 |

## ⚠️ 用法
```
python -X utf8 scripts/layer3_exec_v2.py            # ⭐ dry-run（默认）
python -X utf8 scripts/layer3_exec_v2.py --go       # ⚠️ 真执行
```
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pathlib
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
OUT = ROOT / "logs" / "layer3_exec_v2_plan.json"
NAV = 5_000_000
FR_T = 0.01
# ⛔ 撤销（2026-10-09 20:0x）：⭐ 三层过滤【全部关闭】
#    ⚠️ 依据：⭐ 全交易日口径下【最简版全面更优】
#       ⭐ 最简（①+②）年化 **+125.7%** · t=+15.69 · IR **5.32** · 净值 +15.192
#       ⚠️ 四层全开  年化 **+59.4%** · t=+10.98 · IR **3.72** · 净值 +3.617
#    ⚠️ 根因：⭐ 我此前用【每信号日口径】报 IR ⇒ ⚠️ 它排除不交易的日子 ⇒ ⛔ 循环论证
SKIP_LONG_HOLIDAY = False
SKIP_FRIDAY = False
ONLY_REVERSED = False
CLIP = (0.5, 2.0)
# ⭐ 品种（⚠️ 等权 0.25x 的基础手数）
# ⛔ 修正（2026-10-09 19:4x）：⭐ sym 改为【运行时动态选主力】
#    ⚠️ 发现：⭐ lu2701 的成交量 44,052 而 **lu2612 是 111,848（2.5 倍）**
#       ⇒ ⭐ **真正的主力是 lu2612** ⇒ ⚠️ 我此前硬编码错了合约！
#    ⭐ 规则：⭐ **用【成交量最大】的合约**（⚠️ 不是持仓量）
LEGS = {
    "lu": dict(cand=["lu2612", "lu2701", "lu2611"], base=11, mult=10, margin=0.18),
    "fu": dict(cand=["fu2701", "fu2611", "fu2612"], base=14, mult=10, margin=0.18),
}


def run(args: list) -> str:
    try:
        p = subprocess.run([PANDA] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        return (p.stdout or "").strip()
    except Exception as e:
        return "ERR:" + str(e)[:60]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true")
    a = ap.parse_args()
    # ⛔⛔ 硬闸（2026-10-09 22:3x 加 · ⭐ 安全类解冻：本策略的信号口径【已证伪】）
    # ⭐ 依据：docs/futures-cup-LOOKAHEAD-FALSIFIED-20261009.md
    #    ⇒ 进场 (D−1) 21:00 早于其 CL 信号条收盘（北京 D 05:00）【8 小时】⇒ 前视
    #    ⇒ 因果版三段全部 ≤0（前视版 +129.5%/年 t=+16.40）
    # ⭐ 默认 dry-run 仍可用于【参照/研究】；⛔ 但 --go 真下单一律拒绝
    if a.go:
        print("⛔⛔ 拒绝执行：本策略（层3 v2）已于 2026-10-09 被证伪【8 小时前视】。")
        print("     ⭐ 证据：docs/futures-cup-LOOKAHEAD-FALSIFIED-20261009.md")
        print("     ⭐ 现象：进场 (D−1) 21:00 早于其信号条 CL(D−1) 收盘（北京 D 05:00）⇒ 用了未来 8 小时的信息")
        print("     ⭐ 因果化后：三段收益全部 ≤0 ⇒ ⛔ 不可交易")
        print("     ⚠️ 如需恢复：必须【先修口径 + 重新做样本外】，且经用户点名授权（MECH_FROZEN）")
        raise SystemExit(2)
    print("══════════════════════════════════════════════════════════════════")
    print("层3 执行器 v2（⚠️ vol target · 实测成本 · 官方保证金）  %s"
          % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════════")
    # ⭐ 目标交易日
    today = dt.date.today()
    D = today + dt.timedelta(days=1)
    while D.weekday() >= 5:
        D += dt.timedelta(days=1)
    PB = D - dt.timedelta(days=1)
    while PB.weekday() >= 5:
        PB -= dt.timedelta(days=1)
    print("  ⭐ 目标交易日 D = **%s** · 夜盘 **%s 21:00**" % (D.isoformat(), PB.isoformat()))
    # ⭐ CL 信号 + 波动
    try:
        import akshare as ak
        d = ak.futures_foreign_hist(symbol="CL")
        cl = {str(r["date"])[:10]: float(r["close"]) for _, r in d.iterrows()}
        src = "实时"
    except Exception as e:
        print("  ⚠ 实时失败（%s）⇒ 用缓存" % str(e)[:40])
        c = json.loads(FCACHE.read_text(encoding="utf-8"))
        cl = {k: v[1] for k, v in c["CL"].items()}
        src = "缓存"
    cds = sorted(cl)
    ret = {}
    for i in range(1, len(cds)):
        ret[cds[i]] = cl[cds[i]] / cl[cds[i - 1]] - 1.0
    rds = sorted(ret)
    usable = [x for x in rds if x <= PB.isoformat()]
    F = usable[-1]
    r = ret[F]
    print("  ⭐ CL 信号（源=%s）：用 **CL %s 收盘** ⇒ **%+.4f%%**" % (src, F, r * 100))
    print("     ⚠ [对照] 最新 CL = %s（⚠️ 若 > %s 则未定型）" % (rds[-1], F))
    # ⭐ 波动率目标
    vol = {}
    for i in range(20, len(rds)):
        rs = [ret[rds[k]] for k in range(i - 20, i)]
        m = sum(rs) / len(rs)
        vol[rds[i]] = math.sqrt(sum((x - m) ** 2 for x in rs) / (len(rs) - 1))
    vds = sorted(vol)
    cand = [x for x in vds if x <= F]
    cur_d = cand[-1] if cand else vds[-1]
    cur = vol[cur_d]
    hist = sorted(vol[x] for x in vds if x <= cur_d)
    med = hist[len(hist) // 2]
    f = min(CLIP[1], max(CLIP[0], med / cur if cur else 1.0))
    print("  ⭐ 波动率目标：当前 %.5f（%s）· 中位 %.5f ⇒ ⭐ **f = %.3f**"
          % (cur, cur_d, med, f))
    print()
    # ⛔ 新增（2026-10-09 19:5x）：⭐ **跳过周五进场**（⚠️ 即周末暴露）
    #    ⭐ 依据：⭐ 周五进场（持过周末 60+ 小时）的每笔 +0.1840% vs 周三 +0.2728%
    #       ⭐ 按跳过天数：1 天 +0.2445% vs 3 天（周末）+0.1974%
    #       ⭐ **OOS（2023+）IR 6.69 → 7.03 · 回撤 −4.69% → −3.68%**
    #       ⭐ **逐年 9/9 改善 IR** ⇒ ⭐ **采纳** ✓
    # ⛔ 新增（2026-10-09 19:5x）：⭐ **跳过长假**（⚠️ gap ≥ 6 日历日 ⇒ 持仓 6+ 天）
    #    ⭐ 依据：⭐ 按跳过天数：1 天 +0.2445% · 3 天 +0.1974% · **4~5 天 −0.1053%**
    #       ⭐ 组合（跳周五+跳长假）⇒ 年化 +57.0% → **+57.8%** · IR 7.84 → **7.99**
    #    ⚠️ 而 db 只有 fu，所以用 CL 的交易日推 gap（⚠️ 简化：用 CL 日历）
    _cl_days = [x for x in rds if x <= PB.isoformat()]
    if len(_cl_days) >= 2:
        _gap = (dt.date.fromisoformat(PB.isoformat())
                - dt.date.fromisoformat(_cl_days[-2])).days
        if SKIP_LONG_HOLIDAY and _gap >= 6:
            print("  ⚠️ 信号日 %s 与前一 CL 日 %s 相隔 **%d 天** ⇒ ⭐ **跳过长假**"
                  % (PB.isoformat(), _cl_days[-2], _gap))
            print("     ⭐ 依据：⭐ 4~5 天档每笔 −0.1053%（t=−1.35）· 组合后 IR 7.84 → 7.99")
            OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(),
                                           D=D.isoformat(), PB=PB.isoformat(),
                                           cl_date=F, cl_ret=r, triggered=False,
                                           reason="holiday_skip", gap=_gap, factor=f),
                                      ensure_ascii=False, indent=1), encoding="utf-8")
            return 0
    if SKIP_FRIDAY and PB.weekday() == 4:   # ⭐ 4 = 周五
        print("  ⚠️ 进场日 %s 是【周五】⇒ ⭐ **跳过**（⚠️ 周末暴露 60+ 小时）"
              % PB.isoformat())
        print("     ⭐ 依据：⭐ 周五进场每笔 +0.1840 percent vs 周三 +0.2728 percent")
        print("     ⭐ OOS IR 6.69 到 7.03 · 回撤 -4.69 到 -3.68 percent · ⭐ 逐年 9/9 改善")
        print("     ⭐ 今晚不动 ⇒ ⭐ 层1 照常（⚠️ 保门槛）")
        OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(), D=D.isoformat(),
                                       PB=PB.isoformat(), cl_date=F, cl_ret=r,
                                       triggered=False, reason="friday_skip", factor=f),
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    if abs(r) < FR_T:
        print("  ⚠️ |CL ret| = %.4f%% ≤ %.1f%% ⇒ ⭐ **层3 无信号**"
              % (abs(r) * 100, FR_T * 100))
        print("     ⭐ 今晚不动 ⇒ ⭐ 层1 照常（⚠️ 保门槛）")
        OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(), D=D.isoformat(),
                                       PB=PB.isoformat(), cl_date=F, cl_ret=r,
                                       triggered=False, factor=f),
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    # ⛔ 新增（2026-10-09 19:5x）：⭐ **只用【反向】信号**（⚠️ CL 与前一日反向）
    #    ⭐ 依据：⭐ CL 的 lag-2 自相关 = **−0.1066（t=−5.10）**（⚠️ 均值回复）
    #       ⭐ 层3：同向 +0.2090% 而 **反向 +0.2487%**
    #       ⭐ **OOS IR 6.69 → 6.92 · 回撤 −4.69% → −2.83%（改善 40%）**
    #    ⚠️ 代价：⭐ 交易天数减半（⚠️ 每月约 7 天）⇒ ⚠️ 需层1 补足门槛
    if ONLY_REVERSED and len(usable) >= 2 and r * ret[usable[-2]] > 0:
        print("  ⚠️ CL 信号 %+.4f%% 与前一日 %+.4f%% 【同向】⇒ ⭐ **跳过**（只用反向）"
              % (r * 100, ret[usable[-2]] * 100))
        print("     ⭐ 依据：⭐ CL lag-2 自相关 −0.1066（t=−5.10）· 同向 +0.2090% vs 反向 +0.2487%")
        print("     ⭐ OOS IR 6.69 到 6.92 · 回撤 -4.69 到 -2.83 percent")
        OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(), D=D.isoformat(),
                                       PB=PB.isoformat(), cl_date=F, cl_ret=r,
                                       triggered=False, reason="same_direction_skip",
                                       factor=f), ensure_ascii=False, indent=1),
                       encoding="utf-8")
        return 0
    side = "buy" if r > 0 else "sell"
    print("  ⭐⭐ **层3 触发**：CL %s ⇒ ⭐ **%s**"
          % ("涨" if r > 0 else "跌", "做多" if r > 0 else "做空"))
    print()
    # ⭐ 逐腿
    print("  ── ⭐⭐ 逐腿（⚠ 手数 = 基础 × f）──")
    print("     %-5s %-9s %8s %8s %10s %10s %12s"
          % ("品种", "合约", "基础", "目标", "最新", "对手价", "名义"))
    print("     " + "-" * 72)
    legs = []
    tot_n = tot_m = 0.0
    ok = True
    for v, cfg in LEGS.items():
        # ⭐ 动态选主力（⚠️ 按成交量）
        best = None
        for sym in cfg["cand"]:
            o2 = run(["quote", sym, "--json"])
            try:
                j2 = json.loads(o2)
                if j2.get("ok"):
                    vol = float(j2["data"].get("volume") or 0)
                    if best is None or vol > best[1]:
                        best = (sym, vol, j2["data"])
            except Exception:
                pass
            time.sleep(1.0)
        if not best:
            print("     ⚠️ %-5s ⛔ 无法选主力" % v)
            ok = False
            continue
        cfg["sym"] = best[0]
        print("     ⭐ %-4s 选主力 **%s**（⚠️ 成交量 %.0f）" % (v, best[0], best[1]))
        out = run(["quote", cfg["sym"], "--json"])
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
            print("     ⚠️ %-5s ⛔ 报价不可用" % v)
            ok = False
            continue
        lots = max(1, round(cfg["base"] * f))
        use = ask if side == "buy" else bid
        nt = px * cfg["mult"] * lots
        tot_n += nt
        tot_m += nt * cfg["margin"]
        legs.append(dict(variety=v, symbol=cfg["sym"], lots=lots, side=side,
                         price=use, notional=nt))
        print("     ⭐ %-4s %-9s %8d %8d %10s %10s %12.0f"
              % (v, cfg["sym"], cfg["base"], lots, px, use, nt))
        time.sleep(1.5)
    print()
    print("  ── ⭐ 资金占比 ──")
    print("     ⭐ 名义 **%.0f（%.3fx NAV）** · 保证金 **%.0f（%.2f%% NAV）**"
          % (tot_n, tot_n / NAV, tot_m, tot_m / NAV * 100))
    print()
    print("  ── ⭐⭐⭐ 执行命令（⚠ %s）──" % ("**真执行**" if a.go else "dry-run"))
    for i, lg in enumerate(legs, 1):
        oid = "fx%s-%s-%d" % (F.replace("-", ""), lg["variety"], i)
        print("     # ⭐ 第 %d 腿：%s" % (i, lg["variety"]))
        print("     panda order --symbol %s --direction %s --offset open --volume %d \\"
              % (lg["symbol"], lg["side"], lg["lots"]))
        print("       --price %s --client-order-id %s -y" % (lg["price"], oid))
    print()
    print("  ── ⭐⭐ 出场（次日 15:00 前）──")
    print("     ⚠️ ⭐ **今仓平不掉** ⇒ 出场只能次日 ⇒ ⭐ 用 `scripts/close_all_yd.py`")
    print()
    OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(), D=D.isoformat(),
                                   PB=PB.isoformat(), cl_date=F, cl_ret=r, triggered=True,
                                   side=side, factor=f, cur_vol=cur, med_vol=med,
                                   total_notional=tot_n, total_margin=tot_m, legs=legs),
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("  ✅ 已写 %s" % OUT.name)
    print()
    print("  ⚠ 四条铁律（照实）：")
    print("     ① ⭐ 唯一 OrderRef  ② ⭐ 对手价  ③ ⭐ 时段内（21:00~23:00）")
    print("     ④ ⭐ 21:00 一次性")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
