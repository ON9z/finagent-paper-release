# -*- coding: utf-8 -*-
"""⭐⭐ 期货大赛【KILL SWITCH】—— 一键停手 + 撤全部挂单 + 可选平仓。

## 为什么它必须存在（⚠ 且必须在【出事之前】就建好）
⚠ 本仓有明文教训：**闸门/急停类装置如果在需要它的那一刻才写，就一定来不及。**
⭐ 而这条赛道有三个「需要它」的真实场景：
1. ⚠ **账户回撤触 3%** ⇒ 政策 D1 逐字：**当月空仓**，⛔ 不许翻本
2. ⚠ **撞 100 笔/日委托上限**或**行为异常**（⚠ 如重复下单）
3. ⚠ **凭证/授权需要紧急撤销** ⇒ `panda mandate revoke`（官方：立即生效）

## ⛔ 三级动作（⚠ 由**破坏性从小到大**排序，⛔ 默认只做最轻的一级）
| 级别 | 动作 | 可逆性 |
|---|---|---|
| `--level 1` | **停手**：写本地 `HALT` 文件 ⇒ 之后 `futures_cup_order_gate.py` 一律拒绝 | ✅ 完全可逆 |
| `--level 2` | **撤全部挂单**：`panda cancel-all` | ⚠ 撤单不可逆，但**不产生新风险** |
| `--level 3` | **平全部仓**：`panda close-all` ⇒ ⚠ **把浮亏变实亏** | ⛔ 最重，须 `--confirm CLOSE-ALL` |
| `--revoke` | **紧急撤销交易授权**：`panda mandate revoke` ⇒ ⛔ 之后**所有**交易都做不了 | ⛔ 需重新授权 |

## 用法
    python -X utf8 scripts/futures_cup_kill.py --level 1                 # 停手（默认，最安全）
    python -X utf8 scripts/futures_cup_kill.py --level 2
    python -X utf8 scripts/futures_cup_kill.py --level 3 --confirm CLOSE-ALL
    python -X utf8 scripts/futures_cup_kill.py --revoke
    python -X utf8 scripts/futures_cup_kill.py --resume                  # 解除停手

⚠ 每次动作都**追加落盘** `logs/futures_cup_halt.jsonl`（⭐ 事后可核"谁在什么时候停的"）✓
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
HALT = ROOT / "logs" / "futures_cup_HALT"
LOG = ROOT / "logs" / "futures_cup_halt.jsonl"


def _log(rec: dict) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _panda(args: list, timeout: int = 90):
    return subprocess.run([PANDA, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, choices=[1, 2, 3], default=0)
    ap.add_argument("--confirm", default="", help="level 3 必须逐字 CLOSE-ALL")
    ap.add_argument("--revoke", action="store_true", help="⚠ 紧急撤销交易授权")
    ap.add_argument("--resume", action="store_true", help="解除停手")
    ap.add_argument("--reason", default="（未写理由）")
    a = ap.parse_args()

    if a.resume:
        if HALT.exists():
            HALT.unlink()
            _log({"ts": dt.datetime.now().isoformat(), "action": "resume", "reason": a.reason})
            print("✅ 已解除停手（删除 %s）" % HALT.name)
        else:
            print("ℹ 本来就没有停手标记")
        return 0

    if not (a.level or a.revoke):
        print("⛔ 必须选一个动作：--level 1|2|3 或 --revoke（⛔ 不默认做任何有破坏性的事）")
        print("   ⭐ 最轻的一级 = --level 1（写本地停手标记，完全可逆）")
        return 2

    if HALT.exists() and a.level == 1:
        print("ℹ 已是停手状态（%s 存在）" % HALT.name)
    if a.level == 1:
        HALT.parent.mkdir(parents=True, exist_ok=True)
        HALT.write_text("halted at %s\nreason: %s\n"
                        % (dt.datetime.now().isoformat(), a.reason), encoding="utf-8")
        _log({"ts": dt.datetime.now().isoformat(), "action": "level1_halt", "reason": a.reason})
        print("✅ 级别 1：已停手 ⇒ ⭐ 之后 futures_cup_order_gate.py 会一律拒绝")
        print("   ⚠ 解除：python -X utf8 scripts/futures_cup_kill.py --resume")
        return 0

    if a.level == 2:
        print("⚠ 级别 2：撤全部挂单 ⇒ panda cancel-all")
        # ⚠⚠ 2026-10-07 对照 `--help` 后修正（照实记）：
        #   `cancel-all` 的幂等参数是 **`--client-request-id`**（批次幂等号），
        #   ⛔ **不是** `--client-order-id`（那是 `order` 子命令的）✓
        #   ⭐ 教训重申：**参数名一律从 `--help` 读，⛔ 不从记忆写** ✓
        crid = "kill2-" + dt.datetime.now().strftime("%Y%m%d%H%M%S")
        p = _panda(["cancel-all", "--client-request-id", crid, "--json", "--yes"])
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        _log({"ts": dt.datetime.now().isoformat(), "action": "level2_cancel_all",
              "reason": a.reason, "rc": p.returncode, "out": out[:500]})
        print("   rc=%d  %s" % (p.returncode, out[:300]))
        return 0 if p.returncode == 0 else 1

    if a.level == 3:
        if a.confirm != "CLOSE-ALL":
            print("⛔ 级别 3 会**把浮亏变实亏** ⇒ 必须逐字 --confirm CLOSE-ALL 才执行")
            return 2
        print("⛔ 级别 3：平全部仓 ⇒ panda close-all")
        crid = "kill3-" + dt.datetime.now().strftime("%Y%m%d%H%M%S")
        p = _panda(["close-all", "--client-request-id", crid, "--json", "--yes"])
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        _log({"ts": dt.datetime.now().isoformat(), "action": "level3_close_all",
              "reason": a.reason, "rc": p.returncode, "out": out[:500]})
        print("   rc=%d  %s" % (p.returncode, out[:300]))
        return 0 if p.returncode == 0 else 1

    if a.revoke:
        print("⛔ 紧急撤销交易授权 ⇒ panda mandate revoke（⚠ 之后所有交易都做不了）")
        p = _panda(["mandate", "revoke", "--json"])
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        _log({"ts": dt.datetime.now().isoformat(), "action": "revoke_mandate",
              "reason": a.reason, "rc": p.returncode, "out": out[:500]})
        print("   rc=%d  %s" % (p.returncode, out[:300]))
        return 0 if p.returncode == 0 else 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
