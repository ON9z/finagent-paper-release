# -*- coding: utf-8 -*-
"""watchdog 存活性探针 — 供 watchdog.bat 调用。

对 web_server 的 /api/liveness 做一次带超时(10s)的 GET, 用退出码表达结果:
  0 = 健康(端口在且 daemon 心跳 fresh)
  1 = 冻结(端口在但 daemon 心跳 last_tick 停滞 >300s)
  2 = 挂起(HTTP 连不上/超时 = 进程级冻结, 08-25 早盘丢失的那类)
  13 = 盘后窗口(/api/liveness 的 post_market_active=true) — watchdog.bat 必须**跳过本 tick**,
      不许 kill/restart (盘后流水线正在写库, 并发重启会撞 `database is locked`; 账本 77 / T-0)

退出码 1/2 都会触发 watchdog.bat 杀进程重启; 13 则**不重启**。本脚本只做探测, 不杀进程——
杀/重启由 watchdog.bat 负责(纯 ASCII .bat 不适合解析 JSON, 故放这里)。

⭐⭐ **为什么盘后码是 13 而不是 3(2026-10-06 实测, ⛔ 别改回 3)**: cmd.exe **自己**会用
小的非零码表示「命令没能跑起来」——实测同上机:
    `"C:\\no\\such\\python.exe" x.py`(父目录不存在) ⇒ ERRORLEVEL = **3**
    `"C:\\nope.exe"` / 裸未知命令               ⇒ ERRORLEVEL = **9009**
⇒ ⛔ 若盘后码取 3, 那么「**解释器没了**」与「**盘后窗口**」退出码**同为 3** ⇒ .bat 会把
**解释器缺失**读成盘后 ⇒ **永久静默不再重启**(看守者每一秒都看起来在工作)。
⇒ 取 **13**(cmd 的启动失败集 {1,2,3,9008,9009} 之外), 且 .bat 侧必须用**精确比较**
`if "%errorlevel%"=="13"`(⛔ 不是 `if errorlevel 13` —— 后者语义是 `>= 13`, 9009 会命中)。

⭐ 2026-10-06(账本 `77` / `T-0`): 本探针是**唯一**解析 /api/liveness 的地方 ⇒ 盘后判定
放在这里(⛔ 不放进 .bat —— 纯 ASCII .bat 解析不了 JSON)。判定顺序: **先盘后、再冻结**
(⛔ 否则 `{frozen:true, post_market_active:true}` 会先命中 frozen 而误重启)。

## `--post-market` 子模式(⚠ 与上面的 0/1/2/13 是**不同的域**, 勿混)

只问盘后状态, 供 watchdog.bat 的重启路(`:down` 等)在 kill 之前先问一句:
    0 = 盘后窗口活跃(应**跳过**重启)   1 = 不是/问不到(可照常重启)
⚠ 「问不到当作不是」(fail-open 到重启): 服务器真宕了就必须重启, ⛔ 不能因为问不到而僵死。

## 环境变量

`WATCHDOG_LIVENESS_URL` 覆盖默认 URL —— 唯一目的是**喂靶**(拿一个 mock /api/liveness
证明退出码映射真的会随 payload 变), 与本仓 `scripts/probe_watchdog_postmarket.py`
用 `argv[1]` 覆盖输入同一条理由(⛔ 不修改生产路径只是为了测)。
"""
import json
import os
import sys
import urllib.request

URL = os.environ.get("WATCHDOG_LIVENESS_URL", "http://127.0.0.1:8888/api/liveness")
TIMEOUT = 10  # 秒; /api/liveness 是零 IO 探针, 正常 <1ms 返回, 10s 超时只在进程挂起时发生

EXIT_OK = 0
EXIT_FROZEN = 1
EXIT_HANG = 2
EXIT_POST_MARKET = 13   # ⛔ 不是 3 —— cmd 自己的「路径不存在」也是 3, 见模块 docstring


def _fetch(url: str = None):
    """取一次 /api/liveness 并解析。返回 `(ok, data)`; 任何异常都算 ok=False。"""
    try:
        with urllib.request.urlopen(url or URL, timeout=TIMEOUT) as resp:
            return True, json.loads(resp.read().decode("utf-8"))
    except Exception:
        return False, {}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if "--post-market" in argv:
        ok, data = _fetch()
        return EXIT_OK if (ok and data.get("post_market_active")) else 1

    ok, data = _fetch()
    if not ok:
        return EXIT_HANG                     # HANG: 连不上或超时 = 进程级冻结
    if data.get("post_market_active"):
        return EXIT_POST_MARKET              # 盘后: 跳过重启(⭐ 必须先于 frozen 判, 见模块 docstring)
    if data.get("frozen"):
        return EXIT_FROZEN                   # FROZEN: daemon 心跳停滞
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
