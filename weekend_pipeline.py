"""周末流水线 (Weekend pipeline) — 非交易日离线工作.

替代已删除的 WeekendLearn 死任务(那个只跑 auto_run.bat, 非交易日直接退出, 无实际产出).

在周六/周日运行. 全部本地计算, 无 baostock / 无实时行情, 不依赖开盘.
每步独立 try/except + 写日志, 单步失败不中断后续.

步骤:
  0. 资金流周度重跑 (backfill_money_flow_sina.py --clear-progress: 新浪覆盖近期东财每日数据)
  1. 全量重训模型 (retrain_models.py: 日线 + 分钟, 读本地 DB)
  2. 重启 web_server (杀掉进程, watchdog 60s 内自动拉起, 加载重训后的新模型)
  3. 数据体检 (3 个 DB 各表行数, 只读, 供周一核对: 市场库 / 分钟库 / 记忆库)
  4. 因子死结论 regime 对称性周度复验 (_spike_dead_symmetry, 盲区②假阴性检测)

刻意不含 (避免冗余/脏数据):
  - baostock 数据回补: 周末服务器停, 会空跑或超时
  - 因子 IC 评估: 已有 IC_Eval 周任务在做
  - 周度记忆整合: 周五盘后 Stage-5 已做; 周日再跑会因 date 不同绕过
    fingerprint 去重 → 重复写 "Weekly summary"(坏行)

用法:
  python weekend_pipeline.py               # 正常(交易日自动跳过)
  python weekend_pipeline.py --force       # 忽略交易日守卫(测试用)
  python weekend_pipeline.py --skip-retrain
  python weekend_pipeline.py --skip-backfill
  python weekend_pipeline.py --skip-restart
  python weekend_pipeline.py --skip-symmetry
"""

import sys, os, subprocess
import json
import threading
from datetime import datetime, date

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable  # 由 .bat 用 Python311 全路径调用时即 Python311
LOG = os.path.join(ROOT, "weekend_pipeline.log")

# ⭐ 2026-09-27（账本 `117`）：长跑**只告警不杀**的小时数。
#   ⚠ 取 6h 的依据：本脚本编排的三个重活历史上都在小时级；⭐ **而它⛔ 不杀任何东西** ⇒
#   取值过小的唯一代价是「多打一条告警」，⛔ 不是误杀（⚠ 所以这里可以保守取小）。
WATCH_ALERT_H = 6
# ⚠ 轮询间隔（秒）。⭐ **为什么把它做成常量而不是写死 60**：⚠ 我第一版写的是 `p.wait(timeout=60)`，
#   于是**告警的粒度 = 60s** ⇒ ⚠ **用短子进程根本测不出告警会不会响**（⭐ 我第一次喂 4 秒子进程 + 阈值
#   压到 1 秒，告警**没响，而代码是对的**）⇒ ⭐ **一个无法被测试触发的告警，等于没有告警。**
WATCH_POLL_SEC = 60
HEARTBEAT = os.path.join(ROOT, "weekend_pipeline.heartbeat.json")


def _hb_write(pid: int, cmd: list, t0: datetime, elapsed: float = None) -> None:
    """⭐ 写「哪个子进程正在跑 + 它跑了多久」——⚠ 供人/看板在【外面】看见它。

    ⚠⚠ 2026-09-30 修：**原来是 `open(HEARTBEAT, "w")`（立刻截断）+ `json.dump` ⇒ 非原子**。
      ⭐ 后果不变性：**截断与写满之间，任何读者都会读到【空文件或半截 JSON】** ——
      ⚠ 而本函数自己声明的用途逐字是「供**人/看板**在【外面】看见它」⇒ ⭐ **读者正是外部的** ✓
      ⭐ 实伤证据（可复跑）：`tests/test_weekend_pipeline_long_child_is_visible.py`
      在**全量并发**跑时会**间歇**报 `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)`
      —— ⚠ 那条不是测试写错，是**它读到了这个非原子写的中间态** ✓
      ⭐ 本仓同族已登记：`C1`「**状态文件非原子写 → 截断 → 幽灵补跑整日**」✓
    ⇒ ⭐ 改成**临写 + `os.replace`**（同目录内 ⇒ 原子）⇒ ⭐ **读者只会看到【旧的完整】**或
      **【新的完整】**，⛔ 永不看到中间态 ✓
    ⚠⚠ **Windows 上的一条残留（本笔记实测出来的，⛔ 别当成 bug 再修一遍）**：⭐ 在替换那一瞬间，
      **读者可能拿到 `PermissionError`（打不开）** —— ⚠ 那是**瞬时的、可重试的**；
      ⭐ 实测量级：写 300 次 / 读 1500 次的并发探针里出现 **36 次**（≈2%）✓
      ⛔ **而这不是退步**：⭐ 修复前读者拿到的是 **`JSONDecodeError`（读到空/半截内容）**，
      ⚠ 那是「**看起来读到了、其实是坏数据**」；修复后是「**干净地打不开**」⇒
      ⭐ 按本仓那条（静默失败比失败更坏）**这次是变好**：坏模式从「坏内容」降级为「响亮地失败」✓
      ⇒ ⭐ **读者的正确姿势 = 失败就重试**（⚠ 而调这个函数的人**不需要**改 ✓）
    """
    try:
        data = {"pid": pid,
                "cmd": " ".join(cmd),
                "started": t0.isoformat(timespec="seconds"),
                "elapsed_sec": round(elapsed if elapsed is not None
                                     else (datetime.now() - t0).total_seconds(), 1),
                "updated": datetime.now().isoformat(timespec="seconds")}
        tmp = HEARTBEAT + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, HEARTBEAT)      # ⭐ 原子替换（⚠ 同目录 ⇒ 同一文件系统 ✓）
    except Exception:
        pass          # ⚠ 心跳写不出去⛔ 不能把流水线带崩（与 log() 同一条规矩）


def _hb_clear() -> None:
    try:
        os.remove(HEARTBEAT)
    except Exception:
        pass


def log(msg: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def is_trading_day() -> bool:
    """交易日判断: 优先 Sina 交易日历, 失败回退 weekday<5 (周六日=非交易日).

    ⚠ **回退是设计如此**（本文件 `:5` 逐字「每步独立 try/except + 写日志」），
    ⛔ **但"静默"不是** —— 回退时**必须留一行日志**，否则「日历取不到 ⇒ 判据降级」
    这件事在日志里**完全不可见**（⚠ 而这条流水线的守卫恰恰是「交易日不许跑」）。
    """
    try:
        from src.data.sources.sina_client import SinaClient
        sc = SinaClient(cache_enabled=True)
        cal = sc.get_trade_calendar()
        today = str(date.today())
        if cal is not None and len(cal) > 0:
            return today in set(cal.iloc[:, 0].astype(str))
        log("⚠ is_trading_day: 交易日历为空 (cal=%s) ⇒ 回退 weekday<5"
            % ("None" if cal is None else "len=0"))
    except Exception as e:
        log("⚠ is_trading_day: 取交易日历失败 %s: %s ⇒ 回退 weekday<5"
            % (type(e).__name__, e))
    return date.today().weekday() < 5


def _run(cmd: list) -> bool:
    """⚠ 长跑重活**没有上界**（⛔ 故意不加 kill 超时 —— 猜的值会杀掉健康的重训）。

    ⭐ 2026-09-27（账本 `117`）：**不加上界，但要【可见】**（⚠ 照咨询到的形状：
    心跳 / 最后活动时间 / 阶段进度 / 子进程树 / **超 N 小时只告警不杀**）。
    ⚠ 为什么必须：原来是 `subprocess.run(...)` 无 timeout ⇒ **子进程一挂，父进程无限静默等待，
    而外面【没有任何东西会响**】—— 这正是本仓「静默失败比失败更坏」的形状。

    ⚠ 本实现顺带解掉一个**缓冲死锁**：`subprocess.run(capture_output=True)` 在超大输出下
    父子可能互相等；改成 `Popen` + **读线程**排空 ⇒ 不会死锁，且尾部输出照样留痕。
    """
    log(f">>> run: {' '.join(cmd)}")
    t0 = datetime.now()
    p = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace")
    lines: list = []

    def _drain():
        try:
            for ln in p.stdout:                      # ⚠ 排空 ⇒ 不会因管道满而死锁
                lines.append(ln.rstrip("\n"))
        except Exception:
            pass

    th = threading.Thread(target=_drain, daemon=True)
    th.start()
    _hb_write(p.pid, cmd, t0)                        # ⭐ 子进程树的第一层：这个 pid 就是子树根
    warned = False
    while True:
        try:
            rc = p.wait(timeout=WATCH_POLL_SEC)
            break
        except subprocess.TimeoutExpired:
            el = (datetime.now() - t0).total_seconds()
            _hb_write(p.pid, cmd, t0, elapsed=el)    # ⭐ 每 60s 刷新「最后活动时间」
            if not warned and el > WATCH_ALERT_H * 3600:
                warned = True
                # ⭐ **只告警，⛔ 不杀**（超时判据是猜的；杀错的代价不可逆）
                log(f"⚠⚠ 长跑告警：pid={p.pid} 已跑 {el/3600:.1f}h > {WATCH_ALERT_H}h"
                    f" —— ⛔ 不杀（可能合法长跑）· 人工判断：{' '.join(cmd)}")
    th.join(timeout=5)
    _hb_clear()
    tail = [x for x in lines if x.strip()][-40:]
    if tail:
        log("--- stdout(tail) ---\n" + "\n".join(tail))
    if rc != 0:
        err = [x for x in lines if x.strip()][-20:]
        log(f"<<< FAIL rc={rc}\n" + ("\n".join(err) if err else ""))
        return False
    log("<<< OK")
    return True


def step_retrain() -> None:
    log("STEP 1/3: full model retrain (daily + minute)")
    _run([PY, os.path.join(ROOT, "retrain_models.py")])


def step_restart_web_server() -> None:
    """STEP 2/3: 重启 web_server (杀掉进程, watchdog 60s 内自动拉起, 加载新模型).

    重训会覆盖 ml_model_real.pt / ml_model_minute.pt, 但运行中的 web_server 在
    内存里还是旧模型(启动时加载), 不会自动重读新 .pt。watchdog 只在 8888 端口
    down 时才拉起, 不会在模型更新后主动重启。故此处杀掉 web_server 进程, 由
    watchdog 自动拉起, 使其加载重训后的新模型。
    """
    log("STEP 2/3: restart web_server (kill process, watchdog auto-restarts with new model)")
    try:
        out = subprocess.run(
            ["netstat", "-ano"], capture_output=True, text=True,
            errors="replace", timeout=60).stdout
        pids = sorted({ln.split()[-1] for ln in out.splitlines()
                       if ":8888" in ln and "LISTENING" in ln})
        if not pids:
            log("STEP 2: no web_server listening on 8888, skip (watchdog will cold-start later)")
            return
        # ⚠⚠ 必须查 returncode：`taskkill` 会**失败**（PID 已消失 / 权限 / 参数被中间层改写），
        #   而"无条件报 killed"会让日志**声称重启成功**、实际 web_server 仍在跑**旧模型** ——
        #   本仓有先例（`taskkill /F /PID` 曾被中间层绞成 `F:/` ⇒ **杀进程根本没发生**，
        #   而当时只能靠事后复查进程表才发现）。⇒ ⛔ 不许把"发出过命令"当成"杀掉了"。
        killed, failed = [], []
        for pid in pids:
            r = subprocess.run(["taskkill", "/F", "/PID", pid],
                               capture_output=True, text=True,
                               errors="replace", timeout=30)
            if r.returncode == 0:
                killed.append(pid)
            else:
                detail = (r.stderr or r.stdout or "").strip().replace("\n", " ")[:160]
                failed.append(f"{pid}(rc={r.returncode}: {detail})")
        if killed:
            log(f"STEP 2: killed web_server PID {killed}, watchdog auto-restarts within ~60s")
        if failed:
            log(f"STEP 2: ⛔ taskkill 失败 {failed}")
            if not killed:
                log("STEP 2: ⛔ 没有任何进程被杀 ⇒ web_server 仍在跑【旧模型】(watchdog 不会救，"
                    "因为它只在端口 down 时才拉起)")
    except Exception as e:
        log(f"STEP 2: restart web_server exception {type(e).__name__}: {e}")


def step_money_flow_backfill() -> None:
    """STEP 0: 新浪资金流周度重跑 — 覆盖本周东财每日数据, 保证重训前全表新浪一致。

    东财每日采集(collect_money_flow.py, datacenter 快照)主力定义与新浪不同,
    一周累积 5 个交易日的东财数据会混入新浪历史表 → 重训特征边界跳变。
    此步在重训前用新浪 lscjfb 全量重跑(INSERT OR REPLACE 幂等), 覆盖近期东财。
    """
    log("STEP 0/3: money flow weekly re-backfill (sina lscjfb, overwrite recent eastmoney days)")
    bf_log = os.path.join(ROOT, "backfill_money_flow_sina.log")
    try:
        with open(bf_log, "ab") as f:
            f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] weekly re-backfill start\n".encode("utf-8"))
            r = subprocess.run(
                [PY, os.path.join(ROOT, "backfill_money_flow_sina.py"), "--clear-progress"],
                cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
        log(f"STEP 0: backfill {'OK' if r.returncode == 0 else f'FAIL rc={r.returncode}'} (see backfill_money_flow_sina.log)")
    except Exception as e:
        log(f"STEP 0: backfill exception {type(e).__name__}: {e}")


def step_data_health() -> None:
    """3 个 DB 各表非零行数 (只读), 供周一核对数据是否新鲜/完整."""
    log("STEP 3/3: data health check (market_data / minute_bars / agent_memory)")
    import sqlite3
    try:
        from src.utils.config_loader import get_data_dir
        data_dir = str(get_data_dir())
    except Exception:
        data_dir = r"<EXCLUDED_DATA_ROOT>"
    dbs = {
        "market_data": os.path.join(data_dir, "database", "market_data.db"),
        "minute_bars": os.path.join(data_dir, "minute_bars.db"),
        "agent_memory": os.path.join(data_dir, "database", "agent_memory.db"),
    }
    for name, path in dbs.items():
        if not os.path.exists(path):
            log(f"  {name}: MISSING ({path})")
            continue
        try:
            conn = sqlite3.connect(path)
            try:
                tables = [r[0] for r in conn.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
                parts = []
                for t in tables:
                    c = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                    if c > 0:
                        parts.append(f"{t}={c}")
                body = ", ".join(parts) if parts else "no non-empty tables"
                log(f"  {name} ({round(os.path.getsize(path) / 1e6, 1)}MB): {body}")
            finally:
                conn.close()
        except Exception as e:
            log(f"  {name}: check FAIL: {e}")


def step_factor_symmetry() -> None:
    """STEP 4/4: 「死」结论 regime 对称性周度复验(盲区②假阴性检测)。

    一次性 #216 升级成周度: 每因子按 MA200 牛熊 + 回撤深度两轴反切, 用 NW t 判「死」结论是否
    regime 对称, 抓出「单 regime 有 alpha 被全样本平均成 0 → 误判死」的假阴性。本地只读计算
    (32 因子重活, 走 subprocess 隔离防 OOM), 产出 docs/dead-factor-regime-symmetry.md +
    周度快照 diff(docs/dead-factor-regime-symmetry.snapshot.json)。
    """
    log("STEP 4/4: dead-factor regime symmetry re-verify (weekly false-negative check)")
    _run([PY, "-m", "scripts._spike_dead_symmetry"])


def main() -> None:
    force = "--force" in sys.argv
    log("=== weekend pipeline start ===")
    if not force and is_trading_day():
        log("today is a trading day — skip (safety). use --force to override.")
        log("=== weekend pipeline end (skipped) ===")
        return
    if "--skip-backfill" not in sys.argv:
        step_money_flow_backfill()
    if "--skip-retrain" not in sys.argv:
        step_retrain()
    if "--skip-restart" not in sys.argv:
        step_restart_web_server()
    step_data_health()
    if "--skip-symmetry" not in sys.argv:
        step_factor_symmetry()
    log("=== weekend pipeline end ===")


if __name__ == "__main__":
    main()
