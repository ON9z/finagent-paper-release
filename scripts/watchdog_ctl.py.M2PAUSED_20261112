# -*- coding: utf-8 -*-
"""watchdog 控制 / 重启预算（A7 #72）—— 供 watchdog.bat 调用。

## 为什么有这个文件（docs/fix-plan-guardian.md §3 / §4 / §5 / §6）

#72 的真实机制**不是**「单分钟 190 次重启」—— 那次归因已被证伪（`fix-plan-guardian.md` §1：
那 190 行恰落在一次 OS 关机窗口，是控制台/handle 拆除，非稳态问题）。
真实且持久的缺陷 = **重启没有预算**：任何节拍失效都会退化成**热重启**，
而热重启正是 #76「两个 web_server 实例 ⇒ 重复下单」的弹药。

⇒ 本文件提供两件事，并且**必须先于任何其他守护改动落地**（§4 硬约束第 1 条：
「`budget` 必须是所有其他改动之前就活着的安全网」）：

1. `pace <sec>` —— **实测**睡眠真的睡够。
   失败形态是「看起来睡了、其实没睡」：`timeout.exe /t N /nobreak` 在**无控制台 stdin**
   时实测 **0.06s 秒退 / RC=1**，而调用方（.bat）无法从 `timeout` 的返回值可靠区分。
   ⇒ 只有**量出来**才算数；没睡够 ⇒ 返回 1，调用方必须**停机**（`goto pacefail`）
   而不是继续热转。
2. `budget` —— 重启预算。600s 滑窗内 >6 次 ⇒ **退避**（30/60s 阶梯），
   ≥12 次 ⇒ **TRIP**（watchdog 应整体退出、交人工），杜绝无界热重启。

## 退出码（与 `watchdog_probe.py` 的 0/1/2 **不同域**，勿混）

    pace  : 0 = 睡够        1 = 没睡够（停机）
    budget: 0 = ALLOW       10 = BACKOFF <sec>（先退避再重启）  11 = TRIP（拒绝，整体退出）
    status: 0（只读）
    reset : 0（人工恢复路径：TRIP 之后清预算）

`budget` 的 **stdout 恰好一行**、机器可读（`ALLOW` / `BACKOFF 30` / `TRIP`），
供 .bat 的 `for /f "tokens=1,2"` 取用；人类可读的细节走 **stderr** ——
保持「一行一判决」是为了让 .bat 不必解析多行输出（纯 ASCII .bat 不适合解析 JSON，
同 `watchdog_probe.py` 的注释）。

## 状态文件

`.watchdog_state.json`（仓库根，已被 `.gitignore:62` 的 `*_state.json` 覆盖）：
`restart_times` = 滑窗内的重启时刻（epoch 浮点列表）+ `last_budget` 留痕。
**原子写**（tmp + `os.replace`）—— 项目已有一次「状态文件非原子 ⇒ 截断 ⇒ 重启后
幽灵补跑整日」的实伤（#81），此处不重犯。
无锁：watchdog 本身是单实例（`.watchdog.lock` 心跳守卫），无并发写者。

### 读不到状态时怎么办（2026-09-26 补；与写失败同一条原则）

写路径早就声明了原则（见 `cmd_budget` 末尾）：「预算**写不下去**时**绝不能假装
ALLOW**」。读路径此前**没有**遵守同一条原则 —— 文件损坏与文件不存在都落回
`{"restart_times": []}`，而空表 ⇒ 窗内 0 次 ⇒ **ALLOW**，正是这条安全网要拦的那个
动作（接线预备件 `scripts/_watchdog_bat_v2.bat.txt:115` 也逐字写了「an unparseable
budget must never silently degrade into "no budget"」，但它只挡得住**输出不可解析**，
挡不住**输出合法而判决恰好是 ALLOW**）。

⚠⚠ **本仓已有这条三态的权威实现，而这里没有复用它**（2026-09-26 实测）：
`src/utils/atomic_state.py::read_state` 返回 **同一套** `(payload, status)`，
`status` 逐字也是 `"ok" / "missing" / "corrupt"`，并且它对 `missing`/`corrupt` 的**语义
划分与本文件独立收敛到的一致**（该模块 docstring 逐字：「`missing` = 文件不存在 =
**首次运行**，合法空状态；`corrupt` = 文件在但解析不了 ⇒ 状态**未知**」）。
那个模块的自我定位正是「抽成一份实现，调用点都走它；**再出现第三处时不会各漂各的**」
—— 而 `watchdog_ctl._load_state` **就是那第三处**（`#7` / `C1` 两次都漏了它）。
⇒ 本文件**暂不切换**到它，理由是**范围**不是**偏好**：切换要连 `_save_state` 一起换
（写侧加上 `_v`/`_checksum` 信封），而**只换读侧收益为零** —— 本文件写的是 v1（无
checksum），`read_state` 对 v1 一律返回 ok ⇒ 拿不到校验和那一层。整包切换会改**盘上格式**
并在仓库根多出一个旁路 `.lock` 文件（`*_state.json` 盖不住 `.lock`），那是另一次需要
单独裁决的「写面」改动。⇒ 这里保留 stdlib-only 的自足实现（安全网不该依赖 `src` 的
导入链），并把**契约**钉住：`tests/test_watchdog_safe_net_corrupt_state.py` 里有一条
**跨模块词表一致性**断言，防止两处再次各漂各的。

⇒ 今天起区分三种读取结果（`_read_state` 返回 `ok` / `missing` / `corrupt`，
**与 `atomic_state.read_state` 同词表**）：

    ok       —— 正常判决（ALLOW / BACKOFF / TRIP 阶梯）。
    corrupt  —— 文件**在**但读不出/解析不出/形状不对 ⇒ 计数**未知**。
                **绝不允许 ALLOW**，退到 `BACKOFF_LADDER` 末位（= 与写失败同一条降级：
                把无界热转降级为每 60s 一次，⛔ 不 TRIP —— 那会把安全网变成停工）。
                因为 `cmd_budget` 同一次调用就会 `_save_state` 重写一份干净状态，
                所以这是**一次性**降级：下一次调用即恢复正常。
    missing  —— 文件不存在 ⇒ 当作空表（**保持原行为**），但**出声**留痕
                （stderr + `last_budget.state_read`）。理由见下。

⚠ **为什么 `missing` 不 fail-closed**（区分「没有」与「丢了」）：
① 该文件在仓库根且被 `.gitignore` 覆盖 ⇒ **全新 clone / `git clean` 之后必然不存在**
   —— 那是「从来没有记忆」，不是「记忆丢了」；
② `missing` 的暴露量**有界且自愈**：`cmd_budget` 无条件 `_save_state`，本次调用就重新
   装上记忆 ⇒ 最坏情况是窗内前 `MAX_RESTARTS`(6) 次 ALLOW —— **恰好就是设计自己容忍的
   速率**（§6「6/600s」之下不该退避），不是无界热转；
③ 「干净起点」在本文件里**有专门的令牌**：`reset` 写的是**存在且** `last_budget.decision
   == "RESET"` 的文件 ⇒ 所以「文件在 + RESET 标记」才是干净起点，**文件不在不是**。
   而 `missing` 的语义与已提供的人工恢复路径 `reset` 等价（同一权威层级），
   `corrupt` 不等价：损坏是**无声的、非本意的**，所以只有它 fail-closed。

⚠ 建议调用方用 `-X utf8` 起本脚本（与本项目其余 python 调用一致，见 #133）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATE = ROOT / ".watchdog_state.json"

# ── 预算参数（docs/fix-plan-guardian.md §6 风险表：「6/600s → 退避，12/600s → 整体退出」）──
WINDOW_SEC = 600.0          # 滑窗：只看最近 10 分钟的重启
MAX_RESTARTS = 6            # 窗内 >6 次 ⇒ 退避
TRIP_AT = 12                # 窗内 ≥12 次 ⇒ TRIP（watchdog 整体退出）
BACKOFF_LADDER = (30, 60)   # 退避秒数阶梯；越界取末位（不无限增长，避免变成永久停机）

# ── pace 参数 ──
PACE_MIN_RATIO = 0.80       # 实测睡够 ≥80% 才算成功（§6：「<80% 即 return 1」）

EXIT_ALLOW = 0
EXIT_BACKOFF = 10
EXIT_TRIP = 11


def _is_num(v) -> bool:
    """接受 int/float，拒 bool 与字符串形式的数字（守卫猜错缺失值的同族教训：
    判据取**类别**不取字面值 —— 状态文件是外部可改的 JSON，不能假定干净）。"""
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _read_state(path: Path) -> tuple[str, dict]:
    """读状态文件，返回 `(status, st)`；`status ∈ {"ok","missing","corrupt"}`。

    ⛔ 三种结果**必须可区分** —— 旧实现把 `corrupt` 与 `missing` 都折成
    `{"restart_times": []}`，于是「文件损坏」静默地变成「窗内 0 次重启」= ALLOW
    （`read(corrupt) == read(missing)` 是这条缺陷的形状）。

    ⚠ 注意**条目级脏** ≠ **文件级损坏**：`restart_times` 里混进 `"oops"/None/True`
    由 `_is_num` 逐条滤掉（见 `test_budget_ignores_malformed_state_entries`，
    那是**设计**：一个脏条目不该把整个预算废掉）；只有**整份文件**读不出/解不出/
    形状不对（根不是 dict、或 `restart_times` 不是 list）才算 `corrupt`。
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            st = json.load(f)
    except FileNotFoundError:
        return "missing", {"restart_times": []}
    except Exception:                        # noqa: BLE001  解析失败/IO 失败 ⇒ 损坏
        return "corrupt", {"restart_times": []}
    if not isinstance(st, dict):
        return "corrupt", {"restart_times": []}
    if "restart_times" in st and not isinstance(st["restart_times"], list):
        # 形状坏。保留其余键（含 last_budget）供取证 —— 只有计数被作废。
        bad = dict(st)
        bad["restart_times"] = []
        return "corrupt", bad
    st.setdefault("restart_times", [])
    return "ok", st


def _load_state(path: Path) -> dict:
    """兼容壳：只要状态字典。新代码请用 `_read_state`（它给出可区分的三态）。

    ⚠ **保留这个符号是有意的**（⛔ 不是忘了删）：`docs/backlog-master-20260917.md` 的
    `#129` 与 `docs/handoff-20260926/audit-dropped.md` 的「命中 5」都是**按这个名字**
    指认本缺陷的 ⇒ 删掉它会让人按名字 grep 不到、以为「这条已经被删了」。
    ⚠ 但它**是壳不是实现** —— 缺陷的实体已搬到 `_read_state`，改行为请改那里。
    """
    return _read_state(path)[1]


def _save_state(path: Path, st: dict) -> None:
    """原子写：tmp → fsync → os.replace（防截断，见 #81）。"""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _prune(times: list, now: float, window: float) -> list:
    return [t for t in times if 0 <= (now - t) < window]


def cmd_pace(seconds: float) -> int:
    """睡 `seconds`，并**实测**是否真的睡了。0 = 睡够；1 = 没睡够。"""
    t0 = time.monotonic()
    time.sleep(seconds)
    elapsed = time.monotonic() - t0
    need = seconds * PACE_MIN_RATIO
    if elapsed < need:
        sys.stderr.write(
            f"[pace] FAIL: requested {seconds}s, actually slept {elapsed:.3f}s "
            f"(< {need:.3f}s) -- tick lost, refusing to hot-loop\n")
        return 1
    return 0


def cmd_budget(state_path: Path, *, window: float = WINDOW_SEC,
               max_restarts: int = MAX_RESTARTS, trip_at: int = TRIP_AT) -> int:
    """记录一次「即将重启」并判决。返回 EXIT_ALLOW / EXIT_BACKOFF / EXIT_TRIP。

    stdout **恰好一行**：`ALLOW` / `BACKOFF <sec>` / `TRIP`。
    """
    now = time.time()
    status, st = _read_state(state_path)
    raw = st.get("restart_times", [])
    times = _prune([float(t) for t in raw if _is_num(t)], now, window)
    times.append(now)                       # 本次就是一次重启
    n = len(times)

    if status == "corrupt":
        # 状态文件在、但读不出来 ⇒ 窗内计数**未知**。绝不允许 ALLOW（那正好退化成
        # 「无预算」= 热重启）。与下面的**写失败**分支同一条降级、同一个理由：
        # 退到阶梯末位把无界热转降级为每 60s 一次，⛔ 不 TRIP（不把安全网变成停工）。
        # 本次调用会把干净状态写回去 ⇒ 这是**一次性**降级，下次即恢复。
        decision, secs, code = "BACKOFF", BACKOFF_LADDER[-1], EXIT_BACKOFF
        sys.stderr.write(
            f"[budget] WARN: state {state_path} is CORRUPT/unreadable "
            f"(count unknown) -- refusing ALLOW, degrading to max backoff\n")
    elif n >= trip_at:
        decision, secs, code = "TRIP", None, EXIT_TRIP
    elif n > max_restarts:
        secs = BACKOFF_LADDER[min(n - max_restarts - 1, len(BACKOFF_LADDER) - 1)]
        decision, code = "BACKOFF", EXIT_BACKOFF
    else:
        decision, secs, code = "ALLOW", None, EXIT_ALLOW

    if status == "missing":
        # 保持「当作空表」的判决（见模块 docstring「为什么 missing 不 fail-closed」），
        # 但**出声** —— 静默地与正常读取不可区分，正是本条缺陷的形状。
        sys.stderr.write(
            f"[budget] NOTE: no state at {state_path} (treated as empty window; "
            f"fresh start, or `reset`)\n")

    st["restart_times"] = times
    st["last_budget"] = {
        "at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
        "count_in_window": n,
        "window_sec": window,
        "max_restarts": max_restarts,
        "trip_at": trip_at,
        "decision": decision,
        "backoff_sec": secs,
        "state_read": status,            # ok / missing / corrupt —— 留痕，可事后对账
    }
    try:
        _save_state(state_path, st)
    except Exception as e:                   # noqa: BLE001
        # 预算**写不下去**时**绝不能假装 ALLOW** —— 那正好退化成「无预算」= 热重启。
        # 退到阶梯末位：把无界热转降级为每 60s 一次，同时大声留痕（不永久停 watchdog：
        # 单次写失败可能是瞬时磁盘/权限抖动，为此整体退出代价过大）。
        sys.stderr.write(f"[budget] FAIL: cannot persist state {state_path}: {e}\n")
        sys.stderr.write("[budget] 预算不可持久化 ⇒ 降级为最大退避（拒绝 ALLOW）\n")
        print(f"BACKOFF {BACKOFF_LADDER[-1]}")
        return EXIT_BACKOFF

    print(f"BACKOFF {secs}" if decision == "BACKOFF" else decision)
    sys.stderr.write(
        f"[budget] {decision}{'' if secs is None else ' ' + str(secs)} "
        f"count={n}/{window:.0f}s (max={max_restarts}, trip={trip_at})\n")
    return code


def cmd_status(state_path: Path, *, window: float = WINDOW_SEC,
               max_restarts: int = MAX_RESTARTS) -> int:
    """只读：当前窗内重启次数、剩余额度、上次判决。

    ⚠ 退出码**保持 0**（模块 docstring 的退出码表声明的就是 `status: 0（只读）`）；
    可读性走 JSON 的 `state_read` 字段，不另开退出码 —— 不悄悄改契约。
    `state_read=corrupt` 时 `count_in_window` 是**未知**而非 0，勿当 0 读。
    """
    now = time.time()
    status, st = _read_state(state_path)
    raw = st.get("restart_times", [])
    times = _prune([float(t) for t in raw if _is_num(t)], now, window)
    print(json.dumps({
        "state_path": str(state_path),
        "state_exists": state_path.exists(),
        "state_read": status,                # ok / missing / corrupt
        "state_readable": status == "ok",
        "count_in_window": (len(times) if status != "corrupt" else None),
        "window_sec": window,
        "max_restarts": max_restarts,
        # 损坏时**不编造**数字：报 None 而不是 `max_restarts - 0 = 6`
        # （「未知 ⇒ 不是没有」—— 编一个 6 就是同一条缺陷再上一层）。
        "remaining_allow": (max(0, max_restarts - len(times))
                            if status != "corrupt" else None),
        "oldest_in_window": (time.strftime("%Y-%m-%d %H:%M:%S",
                                           time.localtime(min(times)))
                             if (times and status != "corrupt") else None),
        "last_budget": st.get("last_budget"),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_reset(state_path: Path) -> int:
    """人工恢复路径：TRIP 之后由人清空预算（watchdog 会因 TRIP 整体退出）。"""
    _save_state(state_path, {"restart_times": [],
                             "last_budget": {"at": time.strftime("%Y-%m-%d %H:%M:%S"),
                                             "decision": "RESET"}})
    print("RESET")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="watchdog pace / restart-budget control")
    p.add_argument("--state", default=str(DEFAULT_STATE),
                   help=f"预算状态文件（默认 {DEFAULT_STATE}）")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("pace", help="睡 N 秒并实测是否睡够（1 = 没睡够 ⇒ 停机）")
    sp.add_argument("seconds", type=float)

    sub.add_parser("budget", help="记一次重启并判决 ALLOW/BACKOFF/TRIP")
    sub.add_parser("status", help="只读查看当前预算")
    sub.add_parser("reset", help="清空预算（TRIP 后的人工恢复）")

    a = p.parse_args(argv)
    state = Path(a.state)
    if a.cmd == "pace":
        return cmd_pace(a.seconds)
    if a.cmd == "budget":
        return cmd_budget(state)
    if a.cmd == "status":
        return cmd_status(state)
    if a.cmd == "reset":
        return cmd_reset(state)
    return 2


if __name__ == "__main__":
    sys.exit(main())
