# -*- coding: utf-8 -*-
"""`T-0` 的实证量具（只读）：进程外 `watchdog.bat` 的重启，**有没有真的落在盘后窗口里**。

背景 —— `docs/PENDING_TRADING.md` 的 `T-0`：`watchdog.bat` 的三条重启路
（`:down` / `:frozen` / `:hang`）**一处 `post_market` 判定都没有**
（`grep -c post_market watchdog.bat` = 0）⇒ 盘后采集正在写库时被 kill+restart
⇒ 可能并发写库。⚠ 该条此前**零实证**：只证了「路存在」，没证「路开火」。

⭐ 本脚本把「**路会开火**」从理论变成**实测**。它**只读**，⛔ 不改任何东西。

判据口径（⛔ 不自己另定一套）：
  `src/web_server.py::_post_market_active()` 的**兑底硬窗口 = `[15:00,16:00)` 且仅交易日**；
  ⚠ 它有**两个**分支（显式运行标志 `_post_market_running` ｜ 兑底硬窗口）⇒ 本脚本量的
  **只**是兑底窗口那半 ⇒ 结果是**下界**（标志那半需要运行期状态，日志里没有）。

用法：
    "C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 \
        scripts/probe_watchdog_postmarket.py

⚠ **输入 `watchdog.log` 被 gitignore（`.gitignore:87 *.log`）且未被跟踪** ⇒
  它是一份**会滚动**的日志，本脚本的输出**必须连同原始行一起落盘**才有留存价值
  ⇒ 见 `docs/watchdog-postmarket-restarts-20261002.md`（逐字抄录）。
"""
from __future__ import annotations

import datetime
import re
import sys
from pathlib import Path

# ⛔ 一切副作用（含 pandas / 日历缓存读写）都留在 main() 里 —— 见
#    tests/test_no_import_time_db_writes.py 记的假阳性族。
LINE = re.compile(r"^\[(\d{4})/(\d{2})/(\d{2})\s+\S*\s*(\d{1,2}):(\d{2})\]\s*(.*)$")
WIN_LO, WIN_HI = 15 * 60, 16 * 60          # _post_market_active 兑底窗口 [15:00,16:00)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    root = Path(__file__).resolve().parents[1]
    # ⭐ 允许 argv[1] 覆盖输入 —— 唯一目的是【喂靶】：拿合成的坏日志证明 rc=3 真的会红
    #    （⛔ 「没跑」与「通过」在退出码上同形）。
    log = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "watchdog.log"
    if not log.is_file():
        print("⛔ 找不到 %s" % log)
        return 2

    sys.path.insert(0, str(root))
    from src.utils.calendar import get_calendar       # noqa: E402  (必须晚于 sys.path)
    cal = get_calendar()

    raw = log.read_bytes()
    try:
        text = raw.decode("gbk")                      # 本日志含 GBK 中文星期
    except UnicodeDecodeError:
        text = raw.decode("utf-8", "replace")

    total, hits = 0, []
    for ln in text.splitlines():
        m = LINE.match(ln.strip())
        if not m:
            continue
        total += 1
        y, mo, d, hh, mm, msg = m.groups()
        t = int(hh) * 60 + int(mm)
        if WIN_LO <= t < WIN_HI:
            day = datetime.date(int(y), int(mo), int(d))
            hits.append((day, "%02d:%02d" % (int(hh), int(mm)),
                         bool(cal.is_trading_day(day)), msg.strip()))

    print("输入: %s" % log.name)
    print("可解析重启行 = %d" % total)
    print("落在兑底盘后窗口 [15:00,16:00) 的 = %d（下界；标志分支未覆盖）" % len(hits))
    for day, hm, is_td, msg in hits:
        print("  %s %s  交易日=%s  %s" % (day.isoformat(), hm, is_td, msg))
    n_td = sum(1 for _d, _h, td, _m in hits if td)
    print("其中交易日 = %d" % n_td)

    # ⛔ 下界断言：本仓 `T-0` 的实证依赖「至少有一条」。塌到 0 时**必须看得见**
    #    （⚠ 「数出来的闸」塌到 0 而无断言 = 静默变哑）。
    if total == 0 or len(hits) == 0:
        print("⛔ 下界不成立：total=%d hits=%d —— 日志被轮转或格式变了，⛔ 不是「没有盘后重启」"
              % (total, len(hits)))
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
