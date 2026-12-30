# -*- coding: utf-8 -*-
"""凭据加载的**唯一入口**（账本 `W10` 的补救件；2026-11-06 用户裁定「允许改机制」后**改为仓根为准**）。

## 当前加载顺序（顺序 = 优先级，⛔ 不可反）

1. **进程环境变量** —— `load_dotenv(override=False)` ⇒ 已在环境里的值**不会被任何文件盖掉**。
2. **仓库根**下的 `.env`，然后同目录的 `.env.local`（`override=True`）。
   ⭐ 「先 `.env`、后 `.env.local` 覆盖」沿用 2026-10-08 的裁定：那是为「空壳态」留的时序保险；
   空壳态当天即回退，但这条顺序**没有代价**，留着防止将来再启用时壳盖住真值。
3. ⚠ **回退**：`secrets_dir()` 下的两份 —— **只在第 2 步一份都没加载到时**才走，
   且用 `override=False`（⛔ 回退件不许盖掉任何已经生效的值）。

## 为什么改成「仓根为准」（2026-11-06 · 用户点名 + 授权改机制）

- `W10`（2026-11-05）把凭据整体搬到 `%LOCALAPPDATA%\\FinAgent\\secrets`，仓根只留「过渡回退」。
  代价是**同一个键有两个家**：改哪一份、哪一份生效，只能靠读代码才知道。
- 2026-11-06 实伤：我只按仓根一条路去读，把「这份文件不在仓根」报成了「凭据丢了」（`key_len=0`）。
  ⚠ 这不是读错文件，是**机制允许同一件事有两种真相**。
- 用户 2026-11-06 明确要求「把 `.env` 放回 `C:/Users/<USER>\\finagent\\.env`」，并说「允许改机制」。

⇒ 目标态：**仓根那份是权威**，仓外那份退为**回退 + 同一个文件的第二个名字**。

⭐ **两个名字指向同一个文件**（NTFS 硬链接 `os.link`，同一个 inode）⇒ **内容不可能分叉**；
   而 `git clean -Xf` 删掉仓根那个名字时，**内容仍在仓外那个名字下** ——
   `W10` 想防的那件事（一条命令删光凭据）**仍然被防着**，⛔ 不是退回旧态。

## 分叉告警（`_warn_if_divergent`）

第 2 步加载成功时，本模块会**再看一眼**回退目录：
- 同一键名在两处**取值不同**（按 sha256 比，⛔ 不比明文）⇒ 打一行「键名 + 哪一处生效」；
- 仓根**缺**而回退件**有**的键名 ⇒ 也打一行（回退件**不会**自动补，因为仓根已经加载了）。
⚠ 硬链接被编辑器「原子保存」（写临时文件 + rename）打断之后，这两行是**第一个信号**。

## 本模块的边界

⛔ **不打印、不返回、不记录任何凭据值**。唯一的输出是**键名**与**路径**：
分叉告警给键名，`load_env()` 返回被加载的**文件路径列表**
（空列表 = 一份都没找到 ⇒ 调用方应当告警）。
"""
from __future__ import annotations

import hashlib
import os
import sys


def _default_secrets_dir() -> str:
    """① 用户级 OS 目录（`%LOCALAPPDATA%\\FinAgent\\secrets`）。

    ⚠ **⛔ 不用盘符**。2026-10-08 的切换咨询（`docs/audit-20261008/deepseek-env-cutover-shape-20261008.md` Q1）
    把「写死 `<EXCLUDED_DATA_ROOT>/secrets`」明确**否掉**了：那是把**部署拓扑**塞进代码 ——
    换机/换盘/数据盘不在时，08:00 无人值守重启会直接缺文件 FATAL。
    ⇒ 路径必须由 **OS 用户边界**推导，⛔ 不由项目数据盘推导。
    """
    base = os.environ.get("LOCALAPPDATA") or os.path.join(
        os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, "FinAgent", "secrets")

# 顺序固定：先 .env、后 .env.local（后者 override）
_FILES = ((".env", False), (".env.local", True))


def secrets_dir() -> str:
    """凭据目录（现在只当**回退**用）。⚠ 环境变量优先，便于沙箱/测试指到别处。"""
    return os.environ.get("FINAGENT_SECRETS_DIR") or _default_secrets_dir()


def _load_from(d: str, *, allow_override: bool = True) -> list[str]:
    """加载目录 `d` 下存在的凭据文件，返回被加载的**路径列表**。

    ⚠ `allow_override=False` 时两处都按 `override=False` 加载 ⇒ 只**补空**、⛔ 不覆盖。
    回退路径必须用它：否则回退件里的 `.env.local`（`override=True`）会把仓根的值盖掉，
    而症状是「改了仓根不生效」—— 正是本模块 2026-11-06 要消灭的那类静默分叉。
    """
    from dotenv import load_dotenv

    got: list[str] = []
    for name, override in _FILES:
        p = os.path.join(d, name)
        if os.path.isfile(p):
            load_dotenv(p, override=override and allow_override)
            got.append(p)
    return got


def _value_digests(p: str) -> dict[str, str]:
    """`键名 -> 取值 sha256 前 16 位`。⛔ 不返回明文、不在任何地方保存明文。

    ⚠ 解析口径必须与 `dotenv` 的常见写法一致（`export ` 前缀、成对引号）——
    否则「同一个值」会被读成两种写法而**假报分叉**。
    """
    out: dict[str, str] = {}
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                k = k.strip()
                if k.startswith("export "):
                    k = k[len("export "):].strip()
                v = v.strip().strip('"').strip("'")
                out[k] = hashlib.sha256(v.encode("utf-8")).hexdigest()[:16]
    except OSError:
        return {}
    return out


def _warn_if_divergent(primary_dir: str, fallback_dir: str) -> list[str]:
    """比较两个目录下同名凭据文件。返回**被报出的键名**（供自证断言）。

    ⚠ 这里只比 `键名` 与 `值的 sha256`：**⛔ 任何分支都不打印值**。
    """
    reported: list[str] = []
    if os.path.abspath(primary_dir) == os.path.abspath(fallback_dir):
        return reported
    for name, _ in _FILES:
        a = os.path.join(primary_dir, name)
        b = os.path.join(fallback_dir, name)
        if not (os.path.isfile(a) and os.path.isfile(b)):
            continue
        va, vb = _value_digests(a), _value_digests(b)
        diff = sorted(k for k in (va.keys() & vb.keys()) if va[k] != vb[k])
        if diff:
            reported += diff
            print("⚠ 凭据分叉（%s）：%s 在两处取值不同 ⇒ 生效的是 %s；回退件 %s 已过期"
                  % (name, ",".join(diff), a, b), file=sys.stderr)
        only_fb = sorted(vb.keys() - va.keys())
        if only_fb:
            reported += only_fb
            print("⚠ 仓根缺键（%s）：%s 只在回退件 %s 里有；⚠ 仓根已加载 ⇒ 回退件**不会**补它们"
                  % (name, ",".join(only_fb), b), file=sys.stderr)
    return reported


def repo_root_of(module_file: str) -> str | None:
    """从某个 `.py` 的 `__file__` 向上找**项目根**（= 含 `.git` 的那一层）。

    ⚠ 锚点是 `.git`，⛔ 不是 `.env` —— 靠「向上找 `.env`」在文件缺失时会**永远找不到**，
    而那种失败是**静默**的（拿空值照跑）。返回 None = 一直找到盘根也没有 `.git`。
    """
    d = os.path.dirname(os.path.abspath(module_file))
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def load_env_for(module_file: str) -> list[str]:
    """CLI / 脚本用的一行式入口：`load_env_for(__file__)`。

    ⭐ 存在的理由：十几处脚本各自写 `os.path.dirname(...)` 的层数，
    而**层数抄错一层就静默拿空值**（本仓 2026-10-16 实伤）。这里由 `.git` 定层数，⛔ 不由人定。
    """
    return load_env(repo_root_of(module_file))


def load_env(repo_root: str | None = None) -> list[str]:
    """按 **仓根 → 仓外回退** 的顺序加载凭据，返回被加载的**文件路径列表**。

    空列表 = 两份都没找到 ⇒ 调用方**应当告警**（⛔ 不要静默照跑）。
    ⛔ 不返回值、不返回键名。
    """
    got = _load_from(repo_root) if repo_root else []
    if got:
        _warn_if_divergent(repo_root, secrets_dir())
        return got
    return _load_from(secrets_dir(), allow_override=False)
