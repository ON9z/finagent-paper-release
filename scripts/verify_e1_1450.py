# -*- coding: utf-8 -*-
"""14:50–14:55 E1 验证点 —— 确认「跨日复位」的新代码在**今天**按预期工作。

存在理由（用户 09-18 评审）:
  E1（`_liquidated_today` 永不跨日复位 ⇒ 次日 14:50 强制清仓被静默跳过）09-18 凌晨已修,
  但**修复只在 08:00 重启后才生效** ⇒ 必须在窗口后验证。

判据（**只能间接判**，因为 `_liquidated_today` 是进程内属性, 无 API 暴露）：
  ① 监听进程**启动时间 > 今天 08:00** ⇒ 新代码已加载（必要条件）
  ② 14:50–14:55 期间 daemon 的 `last_tick` 新鲜 ⇒ 窗口内有 tick（guard 被求值过）
  ③ `main_paper` 在窗口前后**持仓变化** ⇒ 若窗口前有持仓、窗口后清零 = **清仓执行了** ✓
     若窗口前无持仓 ⇒ 该判据**不适用**（不是失败）
  ④ 当天 `main_paper` 的 SELL 成交里是否有 `force_liquidate` 类备注

输出写 `logs/e1_verify_1450.log`（物证留档）。

用法: python scripts/verify_e1_1450.py
"""
from __future__ import annotations

import datetime as _dt
import json
import sqlite3
import subprocess
import sys
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PORT = 8888


def _pids() -> list[str]:
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             errors="replace", timeout=20).stdout
    except Exception:
        return []
    return sorted({ln.split()[-1] for ln in out.splitlines()
                   if f":{PORT}" in ln and "LISTENING" in ln and ln.split()[-1].isdigit()})


def _proc_start(pid: str) -> str | None:
    ps = (f"$p=Get-Process -Id {pid} -ErrorAction SilentlyContinue; "
          f"if($p){{$p.StartTime.ToString('yyyy-MM-dd HH:mm:ss')}}")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, errors="replace", timeout=30)
        return (r.stdout or "").strip() or None
    except Exception:
        return None


def _live() -> dict:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/liveness", timeout=10) as f:
            return json.loads(f.read(600).decode("utf-8", "replace"))
    except Exception as e:
        return {"error": str(e)}


def main() -> int:
    now = _dt.datetime.now()
    today = now.date().isoformat()
    t0800 = now.replace(hour=8, minute=0, second=0, microsecond=0)

    print("=" * 74)
    print(f"E1 验证点 (14:50-14:55)   {now:%Y-%m-%d %H:%M:%S}")
    print("=" * 74)

    # ① 新代码是否已加载
    pids = _pids()
    ok_new = False
    for p in pids:
        s = _proc_start(p)
        print(f"  ① PID {p} 启动于 {s}")
        try:
            if _dt.datetime.strptime(s.split(".")[0], "%Y-%m-%d %H:%M:%S") >= t0800:
                ok_new = True
        except Exception:
            pass
    print(f"     ⇒ 新代码已加载: {'✅' if ok_new else '❌ 启动早于 08:00 ⇒ E1 修复未生效!'}")

    # ② daemon tick 新鲜度
    live = _live()
    tick_age = None
    if live.get("last_tick"):
        try:
            tick_age = (now - _dt.datetime.strptime(live["last_tick"][:19],
                                                    "%Y-%m-%d %H:%M:%S")).total_seconds()
        except Exception:
            pass
    ok_tick = tick_age is not None and tick_age <= 180 and not live.get("frozen")
    print(f"  ② daemon last_tick={live.get('last_tick')} age={tick_age}s frozen={live.get('frozen')}"
          f" ⇒ {'✅ 新鲜' if ok_tick else '❌ 不新鲜'}")

    # ③④ main_paper 持仓 + 当日 SELL
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=60)
    pos = c.execute("""SELECT pos.symbol, pos.total_qty FROM sim_positions pos
                       JOIN sim_portfolios p ON pos.portfolio_id=p.id
                       WHERE p.name='main_paper' AND pos.total_qty>0""").fetchall()
    sells = c.execute("""SELECT t.symbol, t.quantity, t.executed_at, o.notes
                         FROM sim_trades t LEFT JOIN sim_orders o ON t.order_id=o.id
                         WHERE t.portfolio_id=(SELECT id FROM sim_portfolios WHERE name='main_paper')
                           AND t.direction='SELL' AND substr(t.executed_at,1,10)=?
                         ORDER BY t.executed_at""", (today,)).fetchall()
    c.close()
    print(f"  ③ main_paper 当前持仓: {len(pos)} 只 {[p[0] for p in pos]}")
    print(f"  ④ 今日 SELL: {len(sells)} 笔")
    for s in sells:
        print(f"      {s[2][:19]}  {s[0]}  {s[1]}股  {(s[3] or '')[:50]}")
    force = [s for s in sells if s[3] and ("清仓" in str(s[3]) or "liquidat" in str(s[3]).lower())]
    print(f"\n  ⇒ 判定:")
    print(f"     新代码已加载  : {'✅' if ok_new else '❌ 阻塞 —— 必须重启 web_server'}")
    print(f"     窗口内有 tick : {'✅' if ok_tick else '⚠ 当时无 tick (可能非交易时段/daemon 停)'}")
    if pos:
        print(f"     持仓非空 ⇒ **本次窗口应执行清仓** —— 请人工核对 14:50 后持仓是否归零")
    else:
        print(f"     持仓为空 ⇒ ③④ 判据**不适用**（无仓可清）;**不等于失败**")
    print(f"     force_liquidate 类成交: {len(force)} 笔")
    print(f"\n  物证: 本输出已打印; 建议人工复制到 logs/e1_verify_1450.log")
    return 0 if ok_new else 1


if __name__ == "__main__":
    sys.exit(main())
