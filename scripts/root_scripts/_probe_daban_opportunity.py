# -*- coding: utf-8 -*-
"""#296 打板机会清单观测器冒烟验证 — 只读 + record-only 落库, 不碰任何执行账本。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")

from src.analysis.short_term_sentiment import (
    daban_opportunity, record_daban_opportunity_observation,
    _latest_limitup_date,
)

d = _latest_limitup_date()
print(f"最新涨停池交易日: {d}")

data = daban_opportunity()
if not data:
    print("无数据(表空/非交易日)")
    sys.exit(0)

print(f"去ST/新股后涨停总数: {data['n_total']}")
print(f"可打板数: {data['n_playable']}")
print()

# 分层核对
from collections import Counter
tier_c = Counter(o["tier"] for o in data["opportunities"])
seal_c = Counter(o["seal_tier"] for o in data["opportunities"])
playable_c = Counter(o["playable"] for o in data["opportunities"])
print(f"封板时间分档: {dict(tier_c)}")
print(f"封单厚度分档: {dict(seal_c)}")
print(f"可打性: {dict(playable_c)}")
print()

print("=== 前 12 可打板标的 ===")
playable = [o for o in data["opportunities"] if o["playable"]]
for o in playable[:12]:
    print(f"  {o['code']} {o['name']:<8s} {o['board']}板 {o['tier']:<3s} "
          f"{o['seal_tier']:<2s}封单 {o['seal_money_yi']}亿 "
          f"预期gap{o['expected_gap_pct']:+.1f}%  [{o['reason']}]")
print()

print("=== 不可打样本(前 5) ===")
not_playable = [o for o in data["opportunities"] if not o["playable"]]
for o in not_playable[:5]:
    print(f"  {o['code']} {o['name']:<8s} {o['board']}板 {o['tier']:<3s} "
          f"[{o['reason']}]")
print()

# 落库验证(record-only 观察层)
ok = record_daban_opportunity_observation()
print(f"落库 observation_daban_opportunity: {'ok' if ok else 'FAIL'}")
