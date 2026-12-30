# -*- coding: utf-8 -*-
"""期货大赛【后端健康探测】—— ⚠ 只读轮询 + 落盘，⛔ 不下单、⛔ 不撤单、⛔ 不改任何账户状态。

## 为什么有它（2026-10-07 一手实测的现场）
开赛前一日（10-08 开赛）实测：比赛后端**所有账户/交易/排名端点返回 HTTP 503**
（而官网首页 200）⇒ ⭐ **无法读账户、无法下单、无法确认赛程状态**。
⇒ 顾问处方（逐字）：「**离线闭环优先，后端恢复只是触发器**」——
   ⇒ 本器就是那个**触发器**：定时打端点、把每次结果**追加落盘**，恢复的那一刻能被看见 ✓

## 判据（⚠ 每一条都写进落盘行里，⛔ 不靠"感觉恢复了"）
- `ok`      = 端点返回 `{"ok": true, ...}`
- `http503` = 明确是 503（⭐ 与「网络不通」**分开**——两者处置不同）
- `other`   = 其它错误（⚠ 如实记下 `error.code`）

## 用法
    python -X utf8 scripts/futures_cup_probe.py                  # 打一轮
    python -X utf8 scripts/futures_cup_probe.py --json           # 机器可读
    python -X utf8 scripts/futures_cup_probe.py --loop 300       # 每 300s 一轮（前台阻塞）

⚠ 输出**追加**到 `logs/futures_cup_probe.jsonl`（一行一轮）⇒ ⭐ 恢复时刻可回溯 ✓
⛔ 本器**只读**：`whoami` / `doctor` / `account` / `positions` / `orders` / `ranking-me`
   —— 全部是查询类，⛔ 不含 `order` / `cancel` / `close-all` / `rollover` 中的任何写动作 ✓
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

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOG = ROOT / "logs" / "futures_cup_probe.jsonl"

# ⚠ panda 的 npm 垫片：本机 PowerShell ExecutionPolicy 禁 `.ps1`
#   ⇒ 用 `.cmd`（⭐ 已实测：`.ps1` 报 UnauthorizedAccess，`.cmd` 正常）✓
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"

# ⚠ 全是**只读**查询（⛔ 无任何写账户状态的子命令）
PROBES = [
    ("whoami", ["whoami", "--json"]),
    ("account", ["account", "--json"]),
    ("positions", ["positions", "--json"]),
    ("orders_open", ["orders", "--status", "open", "--json"]),
    ("ranking_me", ["ranking-me", "--json"]),
]


def _classify(out: str) -> tuple[str, str]:
    """把一次调用的输出判成 (判定, 摘要)。⚠ 503 与「网络不通」**分开**（处置不同）。"""
    s = out.strip()
    if '"ok":true' in s.replace(" ", ""):
        return "ok", "ok"
    if "503" in s:
        return "http503", "HTTP 503（服务端临时不可用）"
    try:
        d = json.loads(s)
        err = d.get("error") or {}
        return "other", "%s: %s" % (err.get("code", "?"), str(err.get("message", ""))[:60])
    except Exception:
        return "other", s[:80] if s else "(空输出)"


def one_round() -> dict:
    rec: dict = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "probes": {}}
    for name, args in PROBES:
        t0 = time.time()
        try:
            p = subprocess.run([PANDA, *args], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=60)
            verdict, detail = _classify((p.stdout or "") + (p.stderr or ""))
        except subprocess.TimeoutExpired:
            verdict, detail = "timeout", ">60s 无响应"
        except Exception as e:                                   # noqa: BLE001
            verdict, detail = "spawn_error", "%s: %s" % (type(e).__name__, str(e)[:60])
        rec["probes"][name] = {"verdict": verdict, "detail": detail,
                               "ms": int((time.time() - t0) * 1000)}
        # ⚠ 一旦某个端点不是 503，就不再假设其余也是 503（⭐ 恢复往往是逐端点的）
    oks = [k for k, v in rec["probes"].items() if v["verdict"] == "ok"]
    rec["ok_count"] = len(oks)
    rec["all_ok"] = len(oks) == len(PROBES)
    # ⭐⭐ 2026-10-07（实时规则复核）新增：**让「结算时段」与「真故障」可区分** ——
    #   官方报名页逐字：「**每日 18:00—20:30 为仿真柜台结算时段，暂不支持新开户**」
    #   ⇒ ⚠ 那个窗口里的 503 是**正常**的 ⇒ ⛔ 别把它读成故障（⛔ 也别据此以为后端挂了）✓
    hm = int(time.strftime("%H%M"))
    rec["settlement_window"] = 1800 <= hm <= 2030
    if rec["all_ok"]:
        rec["verdict"] = "up"
    elif oks:
        rec["verdict"] = "partial"
    elif all(v["verdict"] == "http503" for v in rec["probes"].values()):
        # ⚠ 503 且落在结算时段 ⇒ 判成单独一档，⛔ 不叫 down_503
        rec["verdict"] = "settlement_503" if rec["settlement_window"] else "down_503"
    else:
        rec["verdict"] = "down_other"
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true", help="只打印 JSON（⛔ 不落盘）")
    ap.add_argument("--loop", type=int, default=0, metavar="SEC",
                    help="每 SEC 秒打一轮（⚠ 前台阻塞；0 = 只打一轮）")
    ap.add_argument("--no-log", action="store_true", help="⛔ 不追加落盘（调试用）")
    a = ap.parse_args()

    while True:
        rec = one_round()
        if a.json:
            print(json.dumps(rec, ensure_ascii=False))
        else:
            icon = {"up": "✅", "partial": "⚠️", "down_503": "⛔",
                    "settlement_503": "🕗", "down_other": "❓"}[rec["verdict"]]
            print("%s %s  verdict=%-11s ok=%d/%d" % (icon, rec["ts"], rec["verdict"],
                                                     rec["ok_count"], len(PROBES)))
            for k, v in rec["probes"].items():
                if v["verdict"] != "ok":
                    print("      %-11s %-9s %s" % (k, v["verdict"], v["detail"][:70]))
        if not a.no_log and not a.json:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if not a.loop:
            return 0 if rec["all_ok"] else 1
        time.sleep(a.loop)


if __name__ == "__main__":
    raise SystemExit(main())
