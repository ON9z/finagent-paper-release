# -*- coding: utf-8 -*-
"""盘前「重启 + 验收」一体化（把**依赖人记忆**的那一步机器化）。

背景（用户 2026-09-17 评审）:
  `verify_0800_restart.py` 单独存在，但**没人会自动跑它** —— 与
  `backlog_status.py` 未接 SessionStart 之前是同一类问题：**机制依赖人的记忆**。
  本脚本把「停服务 → 等拉起 → 等就绪 → 验收」串成一条命令，人工只需执行一次。

用法:
    python scripts/restart_and_verify.py              # 停 + 等 + 验收（默认）
    python scripts/restart_and_verify.py --dry-run    # 只打印将做什么, 不动进程
    python scripts/restart_and_verify.py --no-kill    # 只验收, 不停服务

⚠ 它会 **taskkill** 监听 8888 的进程。web_server 由 watchdog 自动拉起(见 watchdog.bat)，
  所以正常路径是「kill → watchdog 在 ≤60s 内 start」。若 watchdog 未运行, 脚本会提示。
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
PY = r"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"
PORT = 8888
VERIFY = ROOT / "scripts" / "verify_0800_restart.py"


def _log(m: str) -> None:
    print(f"  {m}", flush=True)


def _pids() -> list[str]:
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             errors="replace", timeout=20).stdout
    except Exception:
        return []
    pids = []
    for ln in out.splitlines():
        if f":{PORT}" in ln and "LISTENING" in ln:
            p = ln.split()[-1]
            if p.isdigit():
                pids.append(p)
    return sorted(set(pids))


def _watchdog_alive(max_age_s: int = 180) -> bool:
    """watchdog 是否活着 —— 用**心跳文件 mtime**, 不用 `tasklist`。

    ⚠ 早先版本用 `tasklist /FI "IMAGENAME eq cmd.exe"` ⇒ **正是我判定不可靠的方法**
    （见记忆 `env-tasklist-unreliable`：本机 tasklist 三次误报「无进程」其实在跑；
      且 cmd.exe 有的是系统/其他工具的，名字匹配毫无区分度）。

    `watchdog.bat` 每轮 `echo heartbeat> .watchdog.lock`（间隔 60s），
    其 `:loop` 顶部的单实例守卫也按 lock 的 mtime(<180s) 判活 ⇒ **mtime 就是权威信号**。
    """
    lock = ROOT / ".watchdog.lock"
    try:
        age = time.time() - lock.stat().st_mtime
        print(f"  (watchdog 心跳 age={age:.0f}s)") if age > 0 else None
        return age <= max_age_s
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-kill", action="store_true")
    ap.add_argument("--wait-ready", type=int, default=90, help="等端口就绪的上限秒数")
    args = ap.parse_args()

    # ⭐⭐ 2026-09-29 加：**把整轮输出落盘**（⚠ 实测发现：本脚本由计划任务
    #   `FinAgent_0800_restart_daily` 起，action 逐字是裸 `python -X utf8 …restart_and_verify.py`
    #   —— **没有任何重定向** ⇒ ⭐ **计划任务的 stdout 默认被丢弃** ⇒
    #   ⚠ **今天 07:50–09:00 之间没有任何 log 被改过**（实测）⇒ ⭐ **它的输出【无处可看】** ✓
    #   ⚠⚠ 而它里面接了两个哨兵（`curriculum_gate` / `freshness_sentinel --strict`）
    #     ⇒ ⭐ **那两个哨兵无论红绿都不可见** —— 这正是本仓已记的
    #     「**告警必须写在写者内部**」（[[work-style-alarm-inside-writer]]）✓
    #   ⭐ 形状：**tee**（⚠ 屏幕照旧，⛔ 不改任何判定；⚠ 落盘失败也不许让本轮失败）
    _tee = None
    try:
        _lp = ROOT / "logs" / ("restart_and_verify_%s.log" % time.strftime("%Y%m%d_%H%M%S"))
        _lp.parent.mkdir(parents=True, exist_ok=True)
        _tee = open(_lp, "w", encoding="utf-8")
        _old = sys.stdout

        class _T:                          # ⭐ 最小 tee：写盘 + 原样透传
            def write(self, s):
                _tee.write(s); _tee.flush(); return _old.write(s)
            def flush(self):
                _tee.flush(); return _old.flush()
        sys.stdout = _T()
        print(f"📄 本轮输出同时落盘：{_lp}")
    except Exception as _e:                # noqa: BLE001  ⚠ 落盘失败不影响本轮
        print(f"⚠ 日志落盘不可用（{type(_e).__name__}: {_e}）—— 继续")

    t0 = time.time()
    print("=" * 74)
    print(f"盘前 重启+验收    {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 74)

    old = _pids()
    _log(f"重启前监听 {PORT} 的 PID: {old or '无'}")

    if args.dry_run:
        _log("[dry-run] 将执行: taskkill /F /PID <old> → 等 watchdog 拉起 → 等就绪 → 验收")
        _log(f"[dry-run] watchdog(cmd.exe) 存活: {_watchdog_alive()}")
        return 0

    if not args.no_kill:
        if not old:
            _log("端口无人监听 ⇒ 无需 kill, 直接等拉起")
        else:
            if not _watchdog_alive():
                _log("⚠ **未检测到 watchdog(cmd.exe)** ⇒ kill 后可能不会自动拉起!")
                _log("  继续将导致服务长期不可用。已中止。请先确认 watchdog 在跑，或用 --no-kill。")
                return 2
            for p in old:
                r = subprocess.run(["taskkill", "/F", "/PID", p],
                                   capture_output=True, text=True, errors="replace")
                _log(f"taskkill {p}: rc={r.returncode} {r.stdout.strip() or r.stderr.strip()}")

        _log(f"等 watchdog 拉起并监听 {PORT}（上限 {args.wait_ready}s）...")
        deadline = time.time() + args.wait_ready
        new: list[str] = []
        while time.time() < deadline:
            time.sleep(5)
            new = _pids()
            if new and new != old:
                _log(f"✅ 已拉起, 新 PID: {new}（用时 {time.time()-t0:.0f}s）")
                break
        else:
            _log(f"❌ {args.wait_ready}s 内未就绪 ⇒ 检查 watchdog.log")
            return 3

    # 就绪后再等 30s：web_server 的 liveness(last_tick) 需要几个 tick 才稳定
    _log("等 30s 让 liveness 稳定 ...")
    time.sleep(30)

    _log("运行验收脚本 ...")
    rc = subprocess.run([PY, "-X", "utf8", str(VERIFY)], cwd=str(ROOT)).returncode
    print("\n" + "=" * 74)
    print(f"总耗时 {time.time()-t0:.0f}s   验收 rc={rc}   "
          + ("✅ 重启+验收通过" if rc == 0 else "❌ 验收未通过, 按 verify 输出的 F1/F2/F3 处置"))
    print("=" * 74)
    print("📌 F4（09-18 14:50 之后）: 另跑 verify 确认 _liquidated_today 已是日期串")

    # ⭐⭐ 2026-09-28 接上「课表 + 到期门」（⚠ 用户点名接入）—— ⛔ 与上面那条**同一个理由**：
    #   本文件 docstring 逐字「把**依赖人记忆**的那一步机器化」⇒ ⚠ 而「**换课表信号没人看**」
    #   与「**到期项没人看**」正是同一类问题（⭐ 本仓实伤：一条判据写得很干净，却因为
    #   「**它到没到期没有任何东西会通知我**」而**连漏 5 次**）。
    #   ⚠ 为什么挂在这里：本脚本 = `FinAgent_0800_restart_daily`（**每日 08:00**）的 ACTION
    #   ⇒ ⭐ **盘前**正是课表/到期门该跑的时刻 ✓（⛔ 不必新建计划任务、⛔ 不必用坏掉的 schtasks）
    #   ⚠⚠ **它不许拖垮部署机制**：本步**只打印**，⛔ 不改上面那个 `rc`、⛔ 不抛异常。
    try:
        print("\n" + "=" * 74)
        _g = subprocess.run([PY, "-X", "utf8", str(ROOT / "scripts" / "curriculum_gate.py")],
                            cwd=str(ROOT))
        print("📅 课表 + 到期门 rc=%d" % _g.returncode
              + "（⚠ rc=1 = 【读不到】，⛔ 不等于「今天没有到期项」；rc=2 = 超预算）")
    except Exception as _e:                                    # noqa: BLE001
        print("⚠ 课表 + 到期门跳过（%s: %s）—— ⛔ 不影响上面的部署验收" % (type(_e).__name__, _e))

    # ⭐⭐ 2026-09-28 接上「数据新鲜度哨兵」—— ⚠ 同一个理由（本文件 docstring：「把**依赖人记忆**的
    #   那一步机器化」），而它解决的是**另一半**：⭐ 有的采集脚本**失败时 `return 0`**
    #   ⇒ 调用它的 `.bat` **分不出成败**（实伤：`etf_premium_daily` 断更 5 天而无人知）。
    #   ⭐ 那一半已在脚本侧改成**非零退出**；⚠ **但 `.bat` 也不看退码** ⇒ 光改脚本仍没人看
    #   ⇒ ⭐ **这一半 = 把「有没有停更」放进一个【每天会被跑、且会被读到】的通道** ✓
    #   ⚠ `--strict` 的退出码是**变化量**语义（⭐ 2026-10-01 订正本行原来的「有 FAIL 或
    #     UNCLASSIFIED 即 rc=1」——那句已过期）：0 = 无 FAIL · 1 = FAIL 集**与上次相同**（已知旧债）
    #     · 3 = FAIL 集**出现新增成员**（⚠ 本仓规矩「未判定 ≠ 通过」仍成立：UNCLASSIFIED 会被
    #     并进那个集合）✓
    #   ⚠⚠ **必须带 `--record-state`**（2026-10-01 补）：哨兵自己**只读**、⛔ 不写基准
    #     （它 docstring 首段逐字「本脚本只读 mode=ro」）⇒ **推进基准是调用方的事** ✓
    #     ⭐ 而本脚本原先**没带**它 ⇒ `logs/freshness_last_fails.json` **永远不存在** ⇒
    #     每次的 FAIL 全被算成「新增」⇒ ⭐ **rc 恒 3 = 这个出口码从来就不是信号**
    #     （⚠ 这就是「把结论放进一个每天会被跑、且会被读到的通道」只做了一半的形状）✓
    #   ⚠⚠ **同样不许它拖垮部署**：本步**只打印**、⛔ 不改上面那个 `rc`、⛔ 不抛。
    try:
        print("\n" + "=" * 74)
        # ⭐ 2026-10-01（账本 `A130`）：加 `--notify` —— ⭐ 本脚本是【每天 08:00】跑的那一个
        #   ⇒ ⭐ 「一天一次」的节流天然成立 ✓ ⚠ 而 `check_pending`（SessionStart 通路）
        #   ⛔ **不许**传它（否则每次开会话都推一遍）✓
        #   ⚠ 仍**只打印 + 不改 rc + 不抛**（⛔ 推送失败不影响部署验收）✓
        _s = subprocess.run([PY, "-X", "utf8", str(ROOT / "scripts" / "freshness_sentinel.py"),
                             "--strict", "--notify", "--record-state"], cwd=str(ROOT))
        print("🩺 数据新鲜度哨兵 rc=%d" % _s.returncode
              + "（⚠ rc=0 无停更 · rc=1 已知旧债 · rc=3 【新增】停摆；⛔ rc≠0 不等于「数据坏了」，详见它自己的输出）")
    except Exception as _e2:                                   # noqa: BLE001
        print("⚠ 数据新鲜度哨兵跳过（%s: %s）—— ⛔ 不影响上面的部署验收" % (type(_e2).__name__, _e2))

    return rc


if __name__ == "__main__":
    sys.exit(main())
