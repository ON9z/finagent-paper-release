# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 期货大赛 · **每日单入口**（⭐ 交接专用：⭐ 一条命令跑完当日流程 ✓）

## ⭐ 为什么有这个东西
⭐ 我给 6 个下单脚本加了"执行者守卫"（⭐ 未声明 `FCUP_EXECUTOR_CONFIRMED=1` 就拒绝 ✓）
   ⇒ ⚠️ **别的窗口不知道这个环境变量 ⇒ 跑不动** ✓✗
⭐ 顾问指出（⭐ 2026-10-10）：⭐ **"这不是安全，是【沉默的停机】"** ⇒ ⭐ 且最危险的是
   ⭐ **"静默成功幻觉"**（⭐ 别的窗口得 exit 3 却以为跑成功 ⇒ ⭐ 当天零成交 ⇒ ⭐ **资格归零** ✓✗）
⇒ ⭐⭐ **本器把"授权 + 对账 + 幂等"收进【一个受控入口】** ✓✓

## ⭐ 用法（⭐ 三档 · ⭐ 由安全到真发）
```
python -X utf8 scripts/fcup_daily.py --check      # ⭐ 只核对现状（默认 · 不下单 ✓）
python -X utf8 scripts/fcup_daily.py --dry        # ⭐ 干跑：看当日计划（⛔ 不下单 ✓）
python -X utf8 scripts/fcup_daily.py --confirm --adopt-legs   # ⚠️ 真跑（⭐ 见下 ✓）
```
## ⭐ 四条硬约束（⭐ 依顾问意见 + ml4t/live operator guide 的"对账门"模式 ✓）
| # | ⭐ 约束 | ⭐ 理由 |
|---|---|---|
| 1 | ⭐ **默认只 `--check`** | ⭐ 不带参数 ⛔ 不下单 ✓ |
| 2 | ⭐ **`--confirm` 才真发**（⭐ 并自动声明授权 ✓）| ⭐ 一处声明，⭐ 交接友好 ✓ |
| 3 | ⭐ **快照门**：⭐ 运行前若发现【非本设计内的腿】⇒ ⭐ **默认拒绝**，⭐ 需显式 `--adopt-legs` | ⭐ 顾问：⭐ **无差别平 `yd>0` 会打掉别人正在建的腿**，⭐ 且可能把"锁仓"变"净仓" ⇒ ⭐ 放大保证金 ✓ |
| 4 | ⭐ **幂等**：⭐ 当日已真跑过 ⇒ ⭐ **默认拒绝重复**（⭐ `--force` 才允许 ✓）| ⭐ 顾问：⭐ 连跑两遍在"先平后反手"写法下会**真反向开仓** ✓ |
⭐ 另：⭐ **kill switch** = ⭐ 若存在 `state/FCUP_STOP` ⇒ ⭐ 一律拒绝（⭐ 任何人放一个空文件即可急停 ✓）
⭐ 另：⭐ **JSONL 日志** = ⭐ `logs/fcup_daily_YYYYMMDD.jsonl`（⭐ 每次运行 append 一行 ✓）
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
PY = sys.executable or "python"
ENV = "FCUP_EXECUTOR_CONFIRMED"
STOP = ROOT / "state" / "FCUP_STOP"
JOURNAL_DIR = ROOT / "logs"
# ⭐ 设计内的腿 = 只允许 `c`（⭐ 设计 = 1 手 `c` ✓）；⭐ 其它品种的腿都算"遗留腿" ✓
DESIGNED = {"c"}


def jlog(rec: dict) -> None:
    try:
        JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
        p = JOURNAL_DIR / ("fcup_daily_%s.jsonl" % dt.datetime.now().strftime("%Y%m%d"))
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def run(args: list, env=None) -> int:
    print("─" * 66)
    print("⭐ 执行：⭐ %s" % " ".join(args))
    print("─" * 66)
    return subprocess.run([PY, "-X", "utf8"] + args, cwd=str(ROOT), env=env).returncode


def positions() -> list:
    """⭐ 读持仓（⭐ 只读 ✓）⇒ ⭐ 返回 [{code, lots}] ✓"""
    try:
        p = subprocess.run(["cmd", "/c", "panda.cmd", "position", "--json"],
                           capture_output=True, cwd=str(ROOT), timeout=90)
        raw = (p.stdout or b"").decode("utf-8", errors="replace")
        i, j = raw.find("{"), raw.rfind("}")
        d = json.loads(raw[i:j + 1])["data"]
        items = d if isinstance(d, list) else (d.get("items") or [])
        out = []
        for x in items:
            code = (x.get("contractCode") or "").split(".")[0]
            lots = x.get("position") or x.get("totalPosition") or 0
            if code and lots:
                out.append({"code": code, "lots": lots})
        return out
    except Exception as ex:
        print("⚠️ 读持仓失败：%s" % str(ex)[:80])
        return []


def var_of(code: str) -> str:
    return code.lower().rstrip("0123456789")


def main() -> int:
    ap = argparse.ArgumentParser(description="期货大赛 · 每日单入口（⭐ 交接用）")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="⭐ 只核对现状（默认 · 不下单 ✓）")
    g.add_argument("--dry", action="store_true", help="⭐ 干跑当日动作（⛔ 不下单 ✓）")
    g.add_argument("--confirm", action="store_true", help="⚠️ **真跑**（⭐ 会下单 ✓）")
    ap.add_argument("--adopt-legs", action="store_true",
                    help="⚠️ 显式承认：⭐ 快照里的【遗留腿】可以平（⭐ 否则默认拒绝 ✓）")
    ap.add_argument("--force", action="store_true", help="⚠️ 允许当日重复真跑（⭐ 默认拒绝 ✓）")
    a = ap.parse_args()
    mode = "confirm" if a.confirm else ("dry" if a.dry else "check")
    rec = {"ts": dt.datetime.now().isoformat(timespec="seconds"), "mode": mode,
           "argv": sys.argv[1:], "pid": os.getpid()}

    print("═" * 66)
    print("⭐⭐⭐⭐⭐ 期货大赛 · 每日单入口（⭐ 模式 = %s）" % mode)
    print("═" * 66)

    # ⭐ 0. kill switch
    if STOP.exists():
        print("⛔ **急停开关存在**：⭐ %s ⇒ ⭐ 一律拒绝（⭐ 删除该文件即恢复 ✓）" % STOP)
        rec["result"] = "stopped"
        jlog(rec)
        return 4

    # ⭐ 1. 快照门（⭐ 顾问：⭐ 只动可归属的腿 ✓）
    ps = positions()
    unknown = [p for p in ps if var_of(p["code"]) not in DESIGNED]
    print("⭐ 运行前持仓：⭐ %s" % (" ".join("%s×%s" % (p["code"], p["lots"]) for p in ps) or "（空）"))
    if unknown:
        print("⚠️ **发现【非设计内的腿】%d 条**：⭐ %s"
              % (len(unknown), " ".join("%s×%s" % (p["code"], p["lots"]) for p in unknown)))
        print("   ⭐ 顾问意见：⭐ **无差别平掉它们会打掉别人正在建的腿**，")
        print("      ⭐ 且若其中是【锁仓】⇒ ⭐ 平掉后可能变【净仓】⇒ ⭐ 放大保证金与回撤 ✓")
        print("   ⇒ ⭐ 若你已确认这些腿可以平（⭐ 例如你要的就是【归一】✓）⇒ ⭐ 加 `--adopt-legs` ✓")
        if mode != "check" and not a.adopt_legs:
            print("⛔ **快照门拒绝**：⭐ 未加 `--adopt-legs` ⇒ ⭐ 不下单 ✓")
            rec["result"] = "refused_snapshot_gate"
            rec["unknown"] = unknown
            jlog(rec)
            return 5
    rec["positions_before"] = ps

    # ⭐ 2. 核对现状（⭐ 任何模式都先看 ✓）
    rc0 = run(["logs/tmp/_fcup_monitor.py"])
    if mode == "check":
        print("\n⭐ `--check` 完成（⭐ 未下任何单 ✓）")
        rec["result"] = "check"
        jlog(rec)
        return rc0

    # ⭐ 3. 幂等门（⭐ 顾问：⭐ 当日重复真跑 ⇒ 可能反向开仓 ✓）
    jp = JOURNAL_DIR / ("fcup_daily_%s.jsonl" % dt.datetime.now().strftime("%Y%m%d"))
    if mode == "confirm" and jp.exists() and not a.force:
        try:
            done = [json.loads(x) for x in jp.read_text(encoding="utf-8").splitlines() if x.strip()]
        except Exception:
            done = []
        if any(x.get("result") == "executed" for x in done):
            print("⛔ **幂等门拒绝**：⭐ 今天已经真跑过一次（⭐ 见 %s ✓）" % jp.name)
            print("   ⭐ 顾问意见：⭐ 连跑两遍在【先平后反手】写法下会**真的反向开仓** ✓")
            print("   ⇒ ⭐ 若你确实要再跑一次 ⇒ ⭐ 加 `--force` ✓")
            rec["result"] = "refused_idempotent"
            jlog(rec)
            return 6

    # ⭐ 4. 干跑 / 真跑（⭐ 真跑前也先预演 ✓）
    rc1 = run(["scripts/layer1_cycle_v2.py", "--dry"])
    if mode == "dry":
        print("\n⭐ `--dry` 完成（⭐ 未下任何单 ✓）")
        rec["result"] = "dry"
        jlog(rec)
        return rc1

    env = dict(os.environ)
    env[ENV] = "1"
    print("\n⚠️ 即将【真跑】—— ⭐ 会平昨仓并开新仓（⭐ `%s=1` 已自动声明 ✓）" % ENV)
    if unknown and a.adopt_legs:
        print("   ⚠️ 并已用 `--adopt-legs` **显式承认**平掉 %d 条遗留腿 ✓" % len(unknown))
    rc2 = run(["scripts/layer1_cycle_v2.py"], env=env)
    rec["result"] = "executed"
    rec["rc"] = rc2
    rec["positions_after"] = positions()
    jlog(rec)
    print("\n⭐ 真跑完成（退出码 %s）⇒ ⭐ 请跑 `--check` 复核 ✓" % rc2)
    return rc2


if __name__ == "__main__":
    sys.exit(main())
