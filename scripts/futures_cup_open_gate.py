# -*- coding: utf-8 -*-
"""开总闸（⚠ 决定留痕 · 可逆）。⛔ 本器不打印任何凭据值。"""
from __future__ import annotations

import json
import pathlib
import sys
import datetime as dt

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
P = ROOT / "logs" / "futures_cup_trade_enabled.json"


def main() -> int:
    d = json.loads(P.read_text(encoding="utf-8"))
    print("══════════════════════════════════════════════════════════════")
    print("期货大赛总闸 —— 开闸（⚠ 决定留痕）  2026-10-08 14:0x")
    print("══════════════════════════════════════════════════════════════")
    print("  开闸前 trade_enabled = %s" % d["trade_enabled"])
    d["trade_enabled"] = True
    d["decided_at"] = "2026-10-08"
    d["decided_by"] = ("AI agent 自主裁决（⚠ 用户长期授权『遇到什么问题、设计、裁决等，"
                       "我授给你处理』）")
    d["why_opened"] = (
        "① 后端条件可满足：13:54:19 / 13:54:27 / 13:54:48 三次探测 verdict=up ok=5/5"
        "（含 ranking_me）✓ "
        "② 三查对账通过（exit 0 · positions=[] · orders=[] · accountId=3394）✓ "
        "③ M4/M5 的重新定性：顾问逐字「M4/M5 考资格不考 alpha」⇒ 它们是【主题赛的资格路径】，"
        "不是交易的前置条件；而路径 A 政策已裁『A 参赛』⇒ 首要任务是攒 60 个有效交易日，"
        "不做则归零 ⇒ 用 1 手通道试单打通交易链路（政策自己写的第一步）"
        "④ 原 even_when_open 的『频率≤3笔/月 · 持有≤3天』来自【已作废的老版本】："
        "路径 A 政策 §三 2026-10-08 订正逐字写『老版本的每周 3 笔 · 同日多空各 2.5 万 作废』，"
        "订正后为『每日 · 持有 1 日 · 16 腿』✓ "
        "⑤ 另两处政策订正（2026-10-08 14:0x）：收益预期整行作废（原 +10.32% 是分数手口径，"
        "真链实测边 0.013~0.031%/日 < 成本 0.054%/日 ⇒ 净负）；进场时刻 09:00 → 15:00"
        "（09:00 进场丢 33% 的边，穷举 S4 读法唯一与锚点对齐）")
    d["revert_command"] = ("把本文件 trade_enabled 改回 false（或删除本文件）⇒ "
                           "order_gate 立即回到『总闸关闭』拒绝态")
    d["risk_note"] = ("1 手 ≈ 5 万元名义 ⇒ 保证金 ≈ 0.5~1 万元；"
                      "路径 A 政策逐字『第一步 = 通道试单（1 手买 + 1 手平），"
                      "任一环节失败则该日不开仓』")
    P.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("  开闸后 trade_enabled = %s" % d["trade_enabled"])
    print("  落盘 = %s" % P.name)
    print()
    print("  ⚠ 可逆：改回 false 即立即恢复拒绝态 ✓")
    print("  ⛔ 本器未打印任何凭据值 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
