# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层1 日循环 v2（⚠️ 可执行版 · 处理"今仓平不掉"）。

## ⚠️ 现实约束（⚠️ 实测）
```
⛔ **今仓平不掉**（"当前没有 X 可平多头持仓"）
⭐ **昨仓可以平**
⇒ ⭐ 所以【同日平昨+开新】不可能 ⇒ ⚠️ 需要【隔日配对】✓
```
## ⚠️ 可执行设计（⭐ T+1 配对 · 持仓始终 1 手）
| 步 | ⭐ 动作 |
|---|---|
| **①** | ⭐ 读持仓 ⇒ ⭐ **找出 `yd>0` 的**（= 昨天的）|
| **②** | ⭐ **平掉它**（⚠️ 用唯一 OrderRef）|
| **③** | ⭐ **若无 `yd>0` 的** ⇒ ⚠️ **不再开新**（⚠️ 避免累积）|
| **④** | ⭐ **开 1 手新仓**（⚠️ 用【下一个轮换品种】）|
| ⭐ 结果 | ⭐ **始终 1 手**（⚠️ 平 1 开 1）· ⭐ **每日有成交** ✓
## ⚠️ 轮换品种（⭐ SHFE/CZCE 低保证金 · 避免累积）
⭐ `rb` → `hc` → `SA` → `FG` → `MA` → `v`（⚠️ 循环）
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

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
LOG = ROOT / "logs" / "layer1_cycle.log"
# ⭐⭐ 顺位（2026-10-09 改）＝【1 手日盈亏 σ】升序（⚠️ 依据 = docs/futures-cup-RESEARCH-R5-LEGVOL-20261009.md）
#    ⭐ 实测日盈亏 σ：c 137 · rb 177 · hc 180 · m 325 · v 455 · l 750 · pp 933 · bu 1057 · eb 1137 · eg 1454 元/日
#    ⚠️ 旧序（eb→pp→l→eg→rb→hc→v→bu）按"真实往返 bps"排 ⇒ ⛔ 首顺位 eb 恰是**风险第 9 差**
#    ⚠️ 教训：「往返便宜」≠「分数友好」—— v14 目标函数里【不加深回撤】占 20% 权重
# ⚠️ 剔除 lu/fu（2026-10-09）：它们是层3 的品种 ⇒ ⛔ 避免方向冲突
ROT = ["c", "rb", "hc", "m", "v", "l", "pp", "bu", "eb", "eg"]
# ⭐ 候选合约（⚠️ 2026-10-09 改：⛔ 不再硬编码单合约 —— 运行时按【成交量最大】动态选主力）
#    ⚠️ 旧表已陈旧：`eb` 真主力 = eb2612(30,289) 而非 eb2701(10,570) · `bu` 真主力 = bu2611(67,373) 而非 bu2701(10,666)
#    ⭐ 依据 = 本仓 `layer3_exec_v2.py` 的同一模式（已验证）· 复核法 = `panda quote <候选>` 比成交量
CAND = {
    "c": ["c2611", "c2701", "c2703", "c2705"],
    "rb": ["rb2701", "rb2611", "rb2705"],
    "hc": ["hc2701", "hc2611", "hc2610"],
    "m": ["m2701", "m2612", "m2705"],
    "v": ["v2701", "v2612", "v2705"],
    "l": ["l2701", "l2612", "l2705"],
    "pp": ["pp2701", "pp2612", "pp2705"],
    "bu": ["bu2611", "bu2612", "bu2701"],
    "eb": ["eb2612", "eb2701", "eb2702"],
    "eg": ["eg2701", "eg2612", "eg2705"],
}


def pick_main(v: str):
    """⭐ 运行时按【成交量最大】选主力（⛔ 不硬编码 ⇒ ⚠️ 换月自动跟随）。"""
    best, bvol = None, -1.0
    for sym in CAND.get(v, []):
        try:
            j = json.loads(run(["quote", sym, "--json"]))
            vol = float((j.get("data") or {}).get("volume") or 0)
        except Exception:
            vol = 0.0
        if vol > bvol:
            best, bvol = sym, vol
    return best if bvol > 0 else None


def log(m: str) -> None:
    line = "%s %s" % (dt.datetime.now().isoformat(timespec="seconds"), m)
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def run(args: list) -> str:
    try:
        p = subprocess.run([PANDA] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
        return (p.stdout or "").strip()
    except Exception as e:
        return "ERR:" + str(e)[:80]


def positions() -> list:
    out = run(["positions", "--json"])
    try:
        j = json.loads(out)
        return j.get("data") or [] if j.get("ok") else []
    except Exception:
        return []


def oid(tag: str) -> str:
    return "%s-%s-%d" % (tag, dt.datetime.now().strftime("%m%d%H%M%S"),
                         int(time.time() * 1000) % 10000)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--lots", type=int, default=1)
    ap.add_argument("--first-n-days", type=int, default=0,
                    help="⭐ 只在每月【前 N 个交易日】开仓（⭐ 0 = 不限制 ⇒ 默认行为不变 ✓）")
    a = ap.parse_args()
    # ⭐⭐ 2026-10-11 加（⭐ 落实已证实的最终方案 ✓）：⭐ 最终方案 = "每月只做前 11 个交易日"
    #    （⭐ 依据：⭐ R174 随机对照证明"选日无 alpha"，⭐ 因此只需【确定地做够天数】⇒ ⭐ 用最简单的确定性规则 ✓）
    #    ⚠️ **默认 0 ⇒ 行为完全不变** ⇒ ⭐ 只有显式传 `--first-n-days 11` 才启用 ✓
    if a.first_n_days > 0:
        today = dt.date.today()
        try:
            import sqlite3
            con = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
            rows = [r[0] for r in con.execute(
                "SELECT DISTINCT trade_date FROM futures_daily WHERE trade_date LIKE ? "
                "ORDER BY trade_date", (today.strftime("%Y-%m") + "%",))]
            # ⭐ 用【全品种】日历（⭐ ⛔ 不用单一品种 ⇒ ⭐ 因 `c` 尾部滞后 5 个交易日 ✓✗ · ⭐ R117 ✓）
            con.close()
        except Exception as ex:
            log("  ⚠️ 天数闸读库失败（%s）⇒ ⭐ 本次【跳过闸】（⚠️ 保守：不阻止交易 ✓）" % str(ex)[:50])
            rows = []
        # ⭐ 今天若不在库里 ⇒ ⭐ 用"≤ 今天的交易日数"兜底 ✓
        ds = [d for d in rows if d <= today.isoformat()]
        n = len([d for d in ds if d != today.isoformat()]) + (1 if today.isoformat() in rows else 0)
        log("  ⭐ 天数闸诊断：⭐ 本月库内交易日 = %s · ⭐ today = %s ⇒ ⭐ 计数 n = %d"
            % (rows[:6], today.isoformat(), n))
        if ds and n > a.first_n_days:
            log("  ⛔ **天数闸**：⭐ 本月已到第 %d 个交易日 > 上限 %d ⇒ ⭐ **今天不开仓**"
                % (n, a.first_n_days))
            log("     ⭐ 依据：⭐ 最终方案 = 每月前 %d 个交易日（⭐ R174 证明选日无 alpha ✓）" % a.first_n_days)
            log("════ 完成（天数闸：平 0 · 开 0）════")
            return 0
        log("  ⭐ 天数闸：⭐ 本月第 %d 个交易日 ≤ 上限 %d ⇒ ⭐ 允许交易 ✓" % (n, a.first_n_days))
    # ⭐⭐ 2026-10-10 加（⭐ 用户批准的单执行者守卫 ✓）：⭐ 未声明 `FCUP_EXECUTOR_CONFIRMED=1` 时
    #    【拒绝下单】并退出码 3（⭐ `--dry` 干跑不受影响 ✓）⇒ ⭐ 见 `scripts/_fcup_guard.py` ✓
    try:
        from _fcup_guard import require_executor_confirmation
    except Exception:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from _fcup_guard import require_executor_confirmation
    require_executor_confirmation("layer1_cycle_v2.py", dry=bool(a.dry))
    log("════ 层1 日循环 v2（T+1 配对）════")
    ps = positions()
    log("  ① 持仓 %d 个：%s" % (len(ps), " ".join(
        "%s×%s(td=%s,yd=%s)" % (p.get("contractCode"), p.get("position"),
                                p.get("tdPosition"), p.get("ydPosition"))
        for p in ps) or "（空）"))
    # ⭐ 平掉【昨仓】
    closed = 0
    for p in ps:
        yd = p.get("ydPosition") or 0
        if yd <= 0:
            continue
        cc = (p.get("contractCode") or "").split(".")[0]
        d = "sell" if (p.get("direction") or "long") == "long" else "buy"
        log("     ⭐ %s 昨仓 %s 手 ⇒ 平掉" % (cc, yd))
        args = ["order", "--symbol", cc, "--direction", d, "--offset", "close",
                "--volume", str(yd), "--client-order-id", oid("c1")]
        args.append("--dry-run" if a.dry else "-y")
        log("        %s" % run(args)[:150])
        closed += 1
        time.sleep(4)
    # ⭐ 开新仓（⚠️ 但【必须平过昨仓】才开 ⇒ ⛔ 否则会累积）
    if closed == 0:
        log("  ② ⚠️ **本次没有可平的昨仓 ⇒ ⛔ 不开新仓**（⚠️ 避免持仓累积）")
        log("     ⭐ 理由：⭐ 层1 的定位是【最小足迹】⇒ 持仓应始终 ≤1 手")
        log("════ 完成（平 0 · 开 0）════")
        return 0
    if closed > 0 and len(ps) - closed >= 1:
        # ⚠️ 平了但还有别的持仓 ⇒ 说明持仓 >1 ⇒ ⚠️ 也不再加
        log("  ② ⚠️ 平 %d 后仍有 %d 个持仓 ⇒ ⛔ 不再加（⚠️ 先降到 1 手）"
            % (closed, len(ps) - closed))
        log("════ 完成（平 %d · 开 0）════" % closed)
        return 0
    # ⭐⭐ 2026-10-10 修（⭐ 依 R138/R140 审计与顾问指控）：⭐ 原代码 `held` 装的是【合约码】（如 `hc2701`），
    #    却在 L151 拿【品种名】（如 `hc`）去比 ⇒ 永不相等 ⇒ `pick` 恒为 `ROT[0]`(`c`) ⇒ 品种轮换是死代码 ✓
    #    ⇒ ⭐ 改为剥掉合约码尾部数字 ⇒ `hc2701`→`hc` · `c2611`→`c` · `rb2701`→`rb` ✓
    held = set((p.get("contractCode") or "").split(".")[0].lower().rstrip("0123456789") for p in ps)
    # ⭐⭐ 2026-10-10 修（⭐ 顾问建议）：⭐ 原逻辑 = 取第一个"未持有"的品种 ⇒ ⚠️ 若它没有可用主力合约
    #    就【整笔放弃当天开仓】（⭐ 如 2027-01 后 `hc` 候选表过期 ⇒ 会天天放弃 ✓✗）
    #    ⇒ ⭐ 改为【逐个试】⇒ 跳过无行情的品种，⛔ 不强行硬凑不可用合约 ✓
    pick, sym = None, None
    for v in ROT:
        if v.lower() in held:
            continue
        s = pick_main(v)
        if s:
            pick, sym = v, s
            break
        log("  ⚠️ 品种 %s 无可用主力合约 ⇒ 试下一个品种" % v)
    if pick is None or not sym:
        log("  ⛔ 所有轮换品种均无可用主力合约 ⇒ ⛔ 不开仓")
        log("════ 完成（平 %d · 开 0）════" % closed)
        return 0
    # ⭐ 报价（⚠️ 用卖一价 ⇒ 立即成交）
    out = run(["quote", sym, "--json"])
    px = None
    try:
        j = json.loads(out)
        if j.get("ok"):
            px = j["data"].get("askPrice1") or j["data"].get("last")
    except Exception:
        pass
    log("  ② 开 %s × %d 手（⭐ 限价 %s · 卖一价）" % (sym, a.lots, px))
    args = ["order", "--symbol", sym, "--direction", "buy", "--offset", "open",
            "--volume", str(a.lots), "--client-order-id", oid("o1")]
    if px:
        args += ["--price", str(px)]
    args.append("--dry-run" if a.dry else "-y")
    log("        %s" % run(args)[:200])
    log("════ 完成（平 %d · 开 %s）════" % (closed, sym))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
