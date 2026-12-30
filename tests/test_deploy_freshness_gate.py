# -*- coding: utf-8 -*-
"""部署新鲜度那道**硬门**（`check_pending.py --require-fresh`）—— 双向喂靶。

## 为什么是这条（2026-09-30 立；形状由外部复核给）

本仓早已有**检测器**（`check_deploy_staleness`，量「跑着的 web_server 进程启动时刻 vs
最新 `src/` 的 mtime」），⭐ 而它**只打印**，⛔ 不改退出码 —— `check_pending.py:1045` 逐字：
「⚠ 为何**不改退出码**…要不要升级成阻断闸, **归用户裁** —— 这里只做**报告**」✓

⭐⭐ 外部复核给的判据（逐字）：
> 「⭐ 现状『检测器已在通路上』**≠ 够**；**通路只保证【看到】，闸门才保证【不能继续跑旧码】**」✓

⇒ ⭐ 故本笔加 `--require-fresh`：⭐ **不新鲜 / 无法判定 ⇒ `exit 2`** ✓
⚠ 三态一律**不许当通过**：⭐ **取不到时刻 ⇒ `check_deploy_staleness` 返回 >0** ⇒ 同样阻断
（**UNKNOWN ≠ OK**）✓

## ⚠⚠ 接线现状（⛔ 别把它读成"已生效"）

⭐ **本开关【尚未】接进会话入口** —— ⚠ 因为接的那一刻若状态是 `STALE`，**每个新会话都会被挡住**。
⭐ **正确顺序 = 先让它绿一次**（证明重启真能修好）⇒ **再接入口** ✓
⇒ ⛔ 所以**本次只做到"门存在且双向可翻"**；**接线是下一步**，⚠ 且它**有前置条件** ✓

## ⚠ 一条与它相邻、⛔ 不可混同的东西

· `watchdog.bat` 的 `Server DOWN` 路径 = **进程级重启**（`:53` `start /min "" "%PYTHON%" -m src.web_server`）
  ⇒ ⭐ **它会重新 import `.py`，即它【是】一次部署**（⭐ 实测占 302 次重启的 263 次 = 87%）✓
· ⛔ **但那是【靠故障部署】** ⇒ ⭐ 「`Server DOWN` 仍是故障，`DEPLOY_STALE` 才是部署」——
  ⛔ **本仓不允许把「重启」当成修复**（它会**暂时治好**一个正在崩的进程 = 本仓最怕的
  「**看起来在工作**」）✓
"""
from __future__ import annotations

import subprocess
import sys
import pathlib
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PY = sys.executable

# ⭐ 本仓既有口径：别的测试调子进程一律带 `timeout=`（`test_prereg_due_sentinel_is_wired:93` 120 ·
#   `test_ledger_tools_are_wired:66` 120 · `test_mairui_pool_collectors:433` 120 · `test_defect_claim_gate:43` 120）。
#   ⚠ 本文件此前是**唯一的例外**（实测 2026-10-05：全仓 grep `timeout=` 于 tests/ 下无本文件）。
#   ⚠ 实测本文件 4 次调用合计 **2.06 s**：最慢一次 1.69 s = `--force-start-epoch 0` **不带**
#     `--require-fresh`（那次跑满全套诊断）；其余 3 次带 `--require-fresh` 的都在 0.05–0.20 s 短路返回。
#   ⇒ 120 s 有 ~70× 余量 ⇒ ⛔ 不会把正常慢机判红。
TIMEOUT_S = 120


def _rc(*args: str, timeout: float = TIMEOUT_S) -> int:
    """⭐ 只取退出码（⛔ 不解析人读输出 —— 本仓明训：别 parse human output）。

    ⚠ **为什么必须带 `timeout`**：本文件在 `.githooks/pre-commit` 的常跑名单里 ⇒
      `check_pending.py`（或它拉起的 git / netstat / powershell 子进程）**挂住一次**，
      ⛔ 就是**整套 pytest 永久挂起且不报错** —— 本仓最怕的「看起来在工作」形状。
      ⭐ 加了它，同一场景变成**响亮失败**（报出是哪条命令、卡了多久）。
    ⚠ 边界（⛔ 不假装它是万能的）：`subprocess.run` 超时杀的是**直接子进程**，
      而它自己再拉起的**孙进程**可能逃逸（本仓记过这个形状）⇒ 本守卫治的是
      「我这边不再无限等」，⛔ 不是「保证把所有孙进程收干净」。
    """
    try:
        return subprocess.run([PY, "-X", "utf8", "scripts/check_pending.py", *args],
                              cwd=str(ROOT), capture_output=True, timeout=timeout).returncode
    except subprocess.TimeoutExpired as e:
        raise AssertionError(
            "⛔ check_pending.py 在 %g s 内没有返回 ⇒ **挂住**"
            "（⚠ 不是「通过」—— 本仓三态：**没跑到 ≠ 通过**）\n"
            "   命令：python -X utf8 scripts/check_pending.py %s\n"
            "   ⭐ 这正是不带 timeout 时的真故障形状：整套 pytest 会**永久挂起且不报错**。"
            % (timeout, " ".join(args))) from e


def test_gate_blocks_on_known_bad_and_passes_on_known_good():
    """⭐ 双向喂靶：**既喂已知该红的，也喂已知该绿的**（⚠ 只喂一侧等于没喂）。"""
    # ⭐ 已知该红：把进程启动时刻强行设为 1970 ⇒ 必然「旧代码」
    assert _rc("--require-fresh", "--force-start-epoch", "0") == 2, \
        "⛔ 已知坏样本没被拦住 ⇒ 这道门是恒绿的（= 没有门）"
    # ⭐ 已知该绿：设为未来 ⇒ 必然「新鲜」
    assert _rc("--require-fresh", "--force-start-epoch", str(int(time.time()) + 3600)) == 0, \
        "⛔ 已知好样本被拦 ⇒ 这道门是恒红的（= 会把人训练去绕它）"


def test_bad_flag_value_blocks_loudly():
    """⚠ 参数写坏 ⇒ ⛔ 不许静默当通过（本仓三态原则：**没跑到 ≠ 通过**）。"""
    assert _rc("--require-fresh", "--force-start-epoch", "not-an-int") == 2


def test_plain_mode_still_reports_only():
    """⭐ 反向：**不带开关**时 ⛔ 不许改变退出码 —— 那条裁决（要不要阻断）归用户，
    ⚠ 本笔只是把开关**显式化**，⛔ 不是偷偷改掉默认行为。"""
    assert _rc("--force-start-epoch", "0") == 0, \
        "⛔ 不带 --require-fresh 时不该阻断 —— 否则是偷偷改了没人签字的默认行为"


def test_a_hung_check_pending_fails_loudly_instead_of_hanging_the_suite():
    """⭐ 喂靶（准则 10）：给一个**必然不够**的预算 ⇒ 必须**响亮失败**，⛔ 不是挂住。

    ⚠ 已知坏样本 = `--force-start-epoch 0`（不带 `--require-fresh`，**实测 1.69 s**）配 0.001 s 预算
      ⇒ 它**必然**超时 ⇒ 走的正是本文件新增的那条 `TimeoutExpired` 分支。
    ⚠ 「没跑到 ≠ 通过」：本测试要的是**红的、且是这一条**，⛔ 不是「没报错就算过」。
    """
    with pytest.raises(AssertionError, match="挂住"):
        _rc("--force-start-epoch", "0", timeout=0.001)


def test_the_timeout_budget_stays_in_a_sane_band():
    """⚠ 防「把红改绿」（准则 05 的放松方向）：预算被调到无穷 ≈ 这条守卫不存在。

    实测本文件最慢一次调用 = **1.69 s** ⇒ 120 s 有 ~70× 余量；⛔ 若有人为了消红把它调到
    99999，那等同于删掉这条守卫 —— 这条断言让那个动作**变红**。
    """
    assert 5 <= TIMEOUT_S <= 600, \
        "⛔ 超时预算跑出合理带 ⇒ 要么等于没有这条守卫，要么会误杀慢机（实测最慢 1.69 s）"
