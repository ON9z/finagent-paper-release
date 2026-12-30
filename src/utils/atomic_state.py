"""状态文件的原子写 / 校验和 / 跨进程锁 / 陈旧临时文件回收（backlog `#7` / `C1`）。

## 为什么要有这个模块，而不是在各处再抄一遍

`C1`（scheduler 状态文件）在 2026-09-20 的 `#81` 里修过一版：临时文件 + `fsync` +
`os.replace`。⚠ 但**同一个类在仓里还有第二处**（`structural_validator._save_state`）：
`open(_STATE_FILE, "w")` 截断写 + `except: pass` + 读侧 `except: return {}`
—— ⭐ 那是 `#81` 修复之前 `scheduler.py` 的**逐字形状**。
只修一处、留另一处 = 把「看得见的噪声」换成「看不见的污染」（准则 17）。
⇒ 抽成一份实现，调用点都走它；再出现第三处时不会各漂各的。

## 向后 / 向前兼容（免得"回滚"变成事故）

v2 的信封是【**平铺**】的：`{...原有键..., "_v": 2, "_checksum": "<sha256>"}`。
⛔ **不是** `{"_v": 2, "data": {...}}` 那种包壳 —— 因为包壳会让**旧代码**在顶层找不到
`_last_run`，于是把整个壳当成 `_last_run` ⇒ ⭐ **回滚即误读**。平铺则：
旧代码照常读到自己要的键（多余键被忽略），新代码多一道 `_checksum` 校验。
⇒ 「无 `_checksum` 视为 v1，首读**接受**」（升级发生在**下一次写**，⛔ 读不改盘）。

## 校验和抓的是 `json.load` 抓不到的那一类

截断 / 半写会被 `json.load` 直接拒掉（`#81` 已覆盖）。但**位翻转**、被别的工具写成
「合法 JSON 但内容不对」、把错的临时文件 `replace` 上去 —— 这些 `json.load`
**全部成功** ⇒ 静默读到错状态。checksum 抓的是这一类。

## ⚠ 一个 Windows 上的硬约束：**锁的必须是旁路文件，不能是状态文件本身**

`os.replace(tmp, path)` 在 Windows 上要替换的目标若**有打开的句柄**会直接失败
（共享冲突）；而且在 POSIX 上 `replace` 换掉的是 inode —— 锁在旧对象上等于没锁。
⇒ 一律锁 `{path}.lock`（旁路），⛔ 绝不锁状态文件本身。已写成测试钉住。
"""
from __future__ import annotations

import contextlib
import glob as _glob
import hashlib
import json
import os
import re
import shutil
import time
from datetime import datetime
from typing import Any, Optional

STATE_V = 2
_V_KEY = "_v"
_CK_KEY = "_checksum"
LOCK_SUFFIX = ".lock"
QUARANTINE_FMT = "%Y%m%d-%H%M%S"


def _canonical(payload: Any) -> str:
    """payload 的**规范序列化** —— checksum 的输入。

    ⚠ 必须与「读回后重新规范化」逐字节一致，否则会**误报 corrupt**。
    为此：键排序 + 紧凑分隔符 + `ensure_ascii=False`（都确定性）。
    ⚠ `default=str` 会把不可序列化的值（如 `tuple`）**先转成字符串再入文件**
    ⇒ ⚠ checksum 必须对**这个字符串形态**求，⛔ 不是对原始 Python 对象求
    （对原始对象求 ⇒ 写时算的是 tuple、读回是 list/str ⇒ 下次读**必误报 corrupt**）。
    """
    return json.dumps(payload, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), default=str)


def checksum_of(payload: Any) -> str:
    return hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()


def write_state(path: str, payload: dict, *, timeout_s: float = 1.0) -> bool:
    """原子写状态文件（tmp + fsync + os.replace），并带 `_v`/`_checksum` 信封。

    返回是否**写成功**（⚠ 写失败意味着"下次启动可能重跑今天的事件"，调用方**必须**告警）。
    """
    path = str(path)
    tmp = f"{path}.tmp{os.getpid()}"      # pid 后缀：防双实例互踩同一 tmp（#76）
    env = dict(payload)
    env[_V_KEY] = STATE_V
    env[_CK_KEY] = checksum_of(payload)   # ⚠ 对【不含信封两键】的 payload 求，读侧同口径
    ok = False
    with state_lock(path, timeout_s=timeout_s):
        try:
            d = os.path.dirname(path)
            if d:
                os.makedirs(d, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(env, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())      # 先落盘再 replace，否则崩溃可能留下空 tmp
            os.replace(tmp, path)
            ok = True
        except Exception:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            raise
    return ok


def read_state(path: str) -> tuple[dict, str]:
    """读状态。返回 `(payload, status)`，status ∈ `{"ok", "missing", "corrupt"}`。

    ⚠ **三种「读不出」必须分开**（`#81` 的核心教训）：
      · `missing` = 文件不存在 = **首次运行**，合法空状态；
      · `corrupt` = 文件在但**解析不了 / 校验不过** ⇒ 状态**未知**，
        ⛔ 不是「今天什么都没跑」（把它当空 ⇒ 冷启动全量补跑，含下单链路）。
    ⚠ `corrupt` 时**不返回**那份可疑数据（返回 `{}`）—— 免得调用方拿它去决策。
    """
    path = str(path)
    if not os.path.exists(path):
        return {}, "missing"
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError(f"状态根节点应为 dict, 实为 {type(data).__name__}")
    except Exception:
        return {}, "corrupt"
    ck = data.pop(_CK_KEY, None)
    data.pop(_V_KEY, None)                # 信封键不暴露给调用方
    if ck is None:
        return data, "ok"                 # v1：无 checksum ⇒ 接受（用户 #7 逐字要求）
    if checksum_of(data) != ck:
        return {}, "corrupt"              # 合法 JSON 但**内容对不上** ⇒ 抓这一类
    return data, "ok"


def quarantine(path: str) -> Optional[str]:
    """把损坏文件**拷贝**一份留证（⛔ 不改动原件）。返回备份路径，失败返回 None。

    ⚠ 用 `copy2` 而非 `rename`：若"损坏"只是杀软/索引器的**瞬时占用**，
    把唯一的状态文件挪走会造成**不必要的状态丢失**（`#81` 已定的策略，沿用）。
    """
    try:
        bad = f"{path}.corrupt-{datetime.now():{QUARANTINE_FMT}}"
        shutil.copy2(path, bad)
        return bad
    except Exception:
        return None


@contextlib.contextmanager
def state_lock(path: str, *, timeout_s: float = 1.0):
    """跨进程互斥锁（`msvcrt.locking`，旁路 `.lock` 文件）。yield 是否真的拿到了锁。

    ## 失败方向：**拿不到锁也照常写**（与 web_server 的单实例锁**相反**）
    web_server 那把锁拿不到 ⇒ **拒绝启动**（宁可 dashboard 挂，也不双实例下单）。
    这把锁拿不到 ⇒ ⛔ **不能阻止写** —— 因为「写不进去」的后果是**状态丢失 ⇒
    下次重启重跑今天的事件（含 postmarket 下单链路）**，比"两个写者交替覆盖"更坏。
    ⇒ 本锁是**尽力而为的串行化**（防交错写），⛔ 不是准入闸门。
    ⚠ 同理，`msvcrt` 不可用（非 Windows）⇒ 直接放行。

    ## 覆盖不到的那件事（⚠ 已报用户，见 `C1` 行的残余）
    本锁让**写**不交错，但**不阻止丢失更新**：两个实例各持自己内存里的 `_last_run`，
    后写覆盖先写。⇒ 要根治得"锁内重读 + 合并"，那是**语义改动**，⛔ 未获授权不动。
    """
    path = str(path)
    lockpath = path + LOCK_SUFFIX
    got = False
    fd = None
    try:
        import msvcrt
    except Exception:
        yield False                       # 非 Windows：机制不可用 ⇒ 放行
        return
    deadline = time.monotonic() + max(0.0, timeout_s)
    while True:
        try:
            fd = os.open(lockpath, os.O_CREAT | os.O_RDWR)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)   # 非阻塞；被占则抛 OSError
            got = True
            break
        except OSError:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
                fd = None
            if time.monotonic() >= deadline:
                break                     # ⚠ 超时 ⇒ 照常走（见 docstring 失败方向）
            time.sleep(0.05)
    try:
        yield got
    finally:
        if fd is not None:
            try:
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            except Exception:
                pass
            try:
                os.close(fd)
            except Exception:
                pass


def _pid_alive(pid: int) -> Optional[bool]:
    """该 pid 是否还活着。**判不了返回 None**（⚠ 调用方必须当"活着"处理）。"""
    try:
        import psutil
        return bool(psutil.pid_exists(int(pid)))
    except Exception:
        return None


def cleanup_stale_tmps(path: str, *, min_age_seconds: float = 3600.0) -> list[str]:
    """回收**陈旧**的 `{path}.tmp<pid>`，返回被删列表。

    ⚠ 用户 `#7` 逐字：「清 `.tmp<pid>` **仅超时且 pid 不存在**」⇒ **两个条件都要**：
      ① `mtime` 早于 `min_age_seconds`；② 该 pid **确认**已不存在（`_pid_alive() is False`）。
    ⭐ **默认拒绝**：两个条件任一不成立就**留着**；尤其 `_pid_alive()` 返回 `None`
      （psutil 不可用 ⇒ 判不了）时**必须留着** —— 否则可能删掉一个**正在写**的临时文件，
      把一个健康的保存变成一次状态丢失。
    ⚠ 为什么需要它：`_save_state` 只在**自己写失败**时删自己的 tmp；进程被 kill/断电时
      留下的 tmp **没有任何人清理** ⇒ **单调累积**（准则 13：只有准入、没有回收）。
    """
    out: list[str] = []
    pat = _glob.escape(str(path)) + ".tmp*"
    for f in _glob.glob(pat):
        m = re.search(r"\.tmp(\d+)$", f)
        if not m:
            continue                       # 后缀不是 pid 的（别的工具留下的）⇒ 不碰
        try:
            age = time.time() - os.path.getmtime(f)
        except OSError:
            continue
        if age < min_age_seconds:
            continue                       # ① 未超时 ⇒ 可能正在被写
        if _pid_alive(int(m.group(1))) is not False:
            continue                       # ② pid 活着 **或判不了** ⇒ 留着
        try:
            os.remove(f)
            out.append(f)
        except OSError:
            pass
    return out
