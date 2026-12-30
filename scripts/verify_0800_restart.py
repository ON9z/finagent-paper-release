# -*- coding: utf-8 -*-
"""08:00 盘前重启的验收判据（含**失败路径**）。

背景：08:00 重启 web_server 是 A7(#75) 与 E1(_liquidated_today 跨日复位) 生效的唯一途径。
      **重启失败会静默照旧跑旧代码** —— 所以必须显式验证，不能「重启了就算」。

用法:
    python scripts/verify_0800_restart.py            # 全套检查
    python scripts/verify_0800_restart.py --json

判据（用户 2026-09-17 评审要求「4 + 失败路径」）:
  ① 新 PID 存在          ② 启动时间 > 今天 08:00      ③ /api/liveness 正常
  ④ 端口 8888 监听
  F1 旧 PID 仍在 → 重启失败, 需手动重启
  F2 新代码未加载 → 检查 web_server 是否在 08:00 后才起
  F3 liveness 不过 → 查日志
  F4 09-18 14:50 后 _liquidated_today 应为**日期字符串**而非 True
"""
from __future__ import annotations

import datetime as _dt
import json
import subprocess
import sys
import time
from pathlib import Path
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PORT = 8888
TODAY_0800 = None  # 运行时填
ROOT = Path(__file__).resolve().parent.parent


def _watchdog_alive(max_age_s: int = 180) -> tuple[bool, float | None]:
    """watchdog.bat 是否活着 —— 读 `.watchdog.lock` 的 mtime（它每轮 `echo heartbeat>`）。

    ⚠ **为什么必须查它**：watchdog 是**外部保活进程**（负责 web_server 挂了把它拉起来）。
    若 watchdog 自己死了, 本脚本的 ①②③ 仍可能全绿 —— 因为**当前实例还活着**,
    但**下一次崩溃将无人拉起**。只看「服务现在活着」会给出一个虚假的安全感。
    阈值 180s = 3 个心跳周期（60s/轮），容忍系统卡顿导致的 mtime 延迟。

    不用 `tasklist` 判活 —— 见记忆 `env-tasklist-unreliable`（本机三次误报「无进程」）。
    """
    try:
        age = time.time() - (ROOT / ".watchdog.lock").stat().st_mtime
        return age <= max_age_s, age
    except Exception:
        return False, None


def _netstat_pids(port: int) -> list[str]:
    """端口监听 PID（netstat 在本机可靠; `tasklist` 曾两次误报进程不存在）。"""
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             errors="replace", timeout=20).stdout
    except Exception:
        return []
    pids = []
    for ln in out.splitlines():
        if f":{port}" in ln and "LISTENING" in ln:
            parts = ln.split()
            if parts and parts[-1].isdigit():
                pids.append(parts[-1])
    return sorted(set(pids))


def _proc_start(pid: str) -> str | None:
    """PID 的启动时间（ISO 字符串）。

    ⚠ 必须用 `.ToString('yyyy-MM-dd HH:mm:ss')` 显式格式化 ——
    直接取 `StartTime` 会返回**本地化字符串**（如 `2026年9月17日 14:57:08`），
    它在 GBK 代码页下读回时乱码（`2026??9??17??`）导致解析失败并**误报「未重启」**。
    见记忆 `powershell-gbk-gotcha`。
    """
    ps = (f"$p=Get-Process -Id {pid} -ErrorAction SilentlyContinue; "
          f"if($p){{$p.StartTime.ToString('yyyy-MM-dd HH:mm:ss')}}")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, errors="replace", timeout=30)
        s = (r.stdout or "").strip()
        return s or None
    except Exception:
        return None


def _liveness() -> dict:
    for path in ("/api/liveness", "/api/health"):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=10) as f:
                return {"path": path, "ok": True, "body": f.read(400).decode("utf-8", "replace")}
        except Exception as e:
            last = str(e)
    return {"ok": False, "error": last}


def main() -> int:
    global TODAY_0800
    now = _dt.datetime.now()
    TODAY_0800 = now.replace(hour=8, minute=0, second=0, microsecond=0)

    pids = _netstat_pids(PORT)
    live = _liveness()
    starts = {p: _proc_start(p) for p in pids}

    print("=" * 74)
    print(f"08:00 重启验收   现在 {now:%Y-%m-%d %H:%M:%S}")
    print("=" * 74)
    print(f"  ① 端口 {PORT} 监听 PID: {pids or '❌ 无'}")
    for p, s in starts.items():
        print(f"       PID {p} 启动时间 = {s}")

    ok_start = False
    for p, s in starts.items():
        if not s:
            continue
        try:
            dt = _dt.datetime.strptime(s.split(".")[0], "%Y-%m-%d %H:%M:%S")
            if dt >= TODAY_0800:
                ok_start = True
                print(f"       ⇒ ✅ 启动于 08:00 之后（{dt:%H:%M:%S}）")
            else:
                print(f"       ⇒ ❌ **F1/F2: 启动于 08:00 之前（{dt:%H:%M:%S}）"
                      f" ⇒ 未重启 或 旧进程仍在**")
        except Exception as e:
            print(f"       ⚠ 解析启动时间失败: {e}")

    print(f"\n  ③ liveness: {'✅ ' + live.get('path','') if live.get('ok') else '❌ ' + str(live.get('error'))[:70]}")
    if live.get("ok"):
        print(f"       {live['body'][:200]}")

    # ── ③b 内部 TradingDaemon 是否在跑（B1: `_daemon_instance is None` ⇒ 永不重建）──
    # 判据: liveness 的 last_tick 距 now 不超过 180s（daemon 每 tick 更新）。
    ok_daemon, tick_age = False, None
    try:
        b = json.loads(live.get("body", "") or "{}")
        if b.get("alive") and b.get("last_tick"):
            t = _dt.datetime.strptime(b["last_tick"][:19], "%Y-%m-%d %H:%M:%S")
            tick_age = (now - t).total_seconds()
            ok_daemon = (not b.get("frozen")) and tick_age <= 180
        print(f"       ③b daemon: last_tick={b.get('last_tick')} age={tick_age}s "
              f"frozen={b.get('frozen')} ⇒ {'✅ 在跑' if ok_daemon else '❌ 未跑/冻结 (B1)'}")
    except Exception as e:
        print(f"       ③b daemon: ⚠ 无法判定 ({e})")

    ok_wd, wd_age = _watchdog_alive()
    print(f"\n  ④ watchdog 保活: "
          + (f"✅ 心跳 age={wd_age:.0f}s" if ok_wd
             else f"❌ 心跳 age={wd_age} ⇒ **下次崩溃无人拉起**"))

    print("\n  " + "-" * 70)
    print("  判据汇总")
    print(f"     ① 监听         : {'✅' if pids else '❌'}")
    print(f"     ② 启动>08:00   : {'✅' if ok_start else '❌ ⇒ F1/F2 需手动重启'}")
    print(f"     ③ liveness     : {'✅' if live.get('ok') else '❌ ⇒ F3 查日志'}")
    print(f"     ③b daemon 在跑 : {'✅' if ok_daemon else '❌ ⇒ B1 (内部 TradingDaemon 未起)'}")
    print(f"     ④ watchdog     : {'✅' if ok_wd else '❌ ⇒ 外部保活已死, 崩溃无人拉起'}")
    print(f"     ⑤ F4(14:50 后) : 需在 09-18 14:50 之后另跑 "
          f"`--check-liquidated` 确认标志是日期字符串")

    if "--check-liquidated" in sys.argv:
        print("\n  F4: _liquidated_today 只能从进程内读, 本脚本无法直读;")
        print("      间接判据 = 查 sim_trades 是否有 14:50 的清仓成交（09-18 当日）")

    verdict = bool(pids) and ok_start and live.get("ok") and ok_daemon and ok_wd
    # ⚠ 三态判定：`❌` 有两种完全不同的含义 ——
    #   (a) **还没到 08:00**（今天 08:00 前跑，昨天的进程当然「启动于 08:00 之前」）
    #   (b) **重启失败了**（过了 08:00 进程却还是旧的）
    # 混为一谈会把「来早了」误报成「故障」。用户 09-18 评审指出。
    if now < TODAY_0800:
        state = f"⏳ 未到 08:00（现在 {now:%H:%M}）—— 现在跑无意义, 08:00 后再跑"
    elif verdict:
        state = "✅ 重启已生效(A7+E1 上线)"
    else:
        state = "❌ 重启**未完全生效** ⇒ 按 F1/F2/F3 逐条处置"
    print("\n  " + state)
    if "--json" in sys.argv:
        print(json.dumps({"pids": pids, "starts": starts, "ok_start": ok_start,
                          "liveness": live.get("ok"), "verdict": verdict},
                         ensure_ascii=False))
    # 未到 08:00 时不算失败（rc=0), 否则「来早了」会被 CI/脚本误判为故障
    return 0 if (verdict or now < TODAY_0800) else 1


if __name__ == "__main__":
    sys.exit(main())
