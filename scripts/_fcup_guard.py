# -*- coding: utf-8 -*-
"""⭐⭐⭐ 期货大赛线 —— **单执行者授权守卫**（⭐ 2026-10-10 建 · 依用户批准）

## ⭐ 为什么（⭐ 一手证据）
⭐ 本线查明：⭐ 账户里有【两方】在下单 —— ⭐ （a）本仓脚本（`cls-`/`A1009-`/`min-*`/`dr-` ✓ 已 grep 证实）
   ⭐ （b）**仓外会话的临时命令**（⭐ 三条腿的开仓 ID `rb-open-1`/`dcev2-*`/`hc1009-*` ⇒ ⭐ 全不在仓内 ✓）
⭐ 而 ⭐ **370 个计划任务全量扫描 ⇒ ⭐ 无一个运行下单脚本** ⇒ ⭐ **下单是手动/会话驱动的** ✓
⇒ ⭐⭐ **所以"防重复执行"只能靠【脚本级守卫 + 约定】** ✓✓（⭐ 计划任务防不住 ✓）

## ⭐ 用法（⭐ 授权执行者必须显式声明）
```
# ⭐ 未声明 ⇒ ⭐ 脚本【拒绝下单】并退出码 3（⛔ 不会发出任何委托）
python -X utf8 scripts/layer1_cycle_v2.py

# ⭐ 授权执行（⭐ 仅在确认自己是【唯一执行者】时用）
FCUP_EXECUTOR_CONFIRMED=1  (PowerShell: $env:FCUP_EXECUTOR_CONFIRMED='1')
python -X utf8 scripts/layer1_cycle_v2.py
```
## ⭐ 设计要点（⭐ 三条）
① ⭐ **默认拒绝**（⭐ 未声明 ⇒ 不下单 ✓）—— ⭐ 失败方向安全 ✓
② ⭐ ⛔ **不影响 `--dry`**（⭐ 干跑不下单 ⇒ ⭐ 无需声明 ✓）
③ ⭐ **声明后写一行审计日志**（⭐ 谁在何时授权 ✓）
"""
from __future__ import annotations

import datetime as dt
import os
import pathlib
import sys

ENV = "FCUP_EXECUTOR_CONFIRMED"
LOG = pathlib.Path(r"C:/Users/<USER>\finagent\logs\tmp\_fcup_executor_auth.log")


def require_executor_confirmation(script: str, dry: bool = False) -> None:
    """⭐ 下单前调用：⭐ 未授权 ⇒ ⭐ 打印拒绝理由并 `sys.exit(3)`（⛔ 不发任何委托）。

    ⭐ `dry=True`（干跑）时【跳过】检查（⭐ 干跑不下单 ✓）。
    """
    if dry:
        return
    if os.environ.get(ENV) == "1":
        try:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a", encoding="utf-8") as f:
                f.write("%s ⭐ 授权执行 %s（⭐ %s=1）\n"
                        % (dt.datetime.now().isoformat(timespec="seconds"), script, ENV))
        except Exception:
            pass
        return
    print("═" * 62)
    print("⛔ **拒绝执行：未声明【唯一执行者】**")
    print("═" * 62)
    print("⚠️⚠️ **如果你是为了【今天的交易】而跑这个脚本 ⇒ 请先读下面三行** ⚠️⚠️")
    print("   ⭐ 这次拒绝意味着：⭐ **今天【没有任何成交】** ⇒ ⭐ 若因此本月不足 10 个")
    print("      有效交易日 ⇒ ⭐⭐ **月榜资格归零**（⭐ 比【多下一单】严重得多 ✓）")
    print("   ⇒ ⭐⭐ **所以：⛔ 不要忽略这条消息就离开** ⇒ ⭐ 请用下面【单入口】重跑 ✓")
    print()
    print("⭐⭐ 推荐（⭐ 交接给任何窗口都适用 · ⭐ 它会自动声明授权）：")
    print("   python -X utf8 scripts/fcup_daily.py --dry       # ⭐ 先干跑看计划")
    print("   python -X utf8 scripts/fcup_daily.py --confirm   # ⭐ 再真跑")
    print()
    print("⭐ 或者手动声明（⭐ 仅在确认自己是当前唯一执行者时）：")
    print("   PowerShell:  $env:%s='1'" % ENV)
    print("   CMD:         set %s=1" % ENV)
    print("⭐ 只想验证逻辑（不下单）：⭐ 加 `--dry` ⇒ ⭐ 无需声明 ✓")
    print("═" * 62)
    # ⭐ 2026-10-10 依顾问意见加：⭐ 拒绝时写【审计日志】，供事后追"哪天被静默拒绝过" ✓
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write("%s ⛔ 拒绝（未授权）%s ⚠️ 若为当日交易 ⇒ 当天可能零成交 ⇒ 注意天数达标 ✓\n"
                    % (dt.datetime.now().isoformat(timespec="seconds"), script))
    except Exception:
        pass
    sys.exit(3)


__all__ = ["require_executor_confirmation", "ENV"]
