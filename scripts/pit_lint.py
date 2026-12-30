#!/usr/bin/env python
"""PIT 口径 lint(#317 P5): 禁止盘后事件信号日期前视(side="left"), 强制统一 _available_date helper。

背景: #317 发现分析师/户数家族用 searchsorted side="left" 把盘后事件映射到「同日」, 比龙虎榜/增减持/
基本面快 1 天(1 天前视)。已统一为 factor_backtester._available_date(side="right"=盘后→次日)。
本脚本是「独立入口」: 每次改因子回测/加载代码后跑一遍, 抓:
  ERROR — searchsorted 里出现 side="left" / side='left'(盘后事件信号日期前视, 禁止)。
  WARN  — 自实现 PIT「次日」映射: searchsorted 用 side="right" 且非 _available_date 自身、非 as-of join(-1):
          自实现 PIT「次日」映射, 应改调 _available_date(单一事实源)。
  INFO  — searchsorted 用 side="right" - 1 = as-of join「最新 avail ≤ date」, 合法(非 PIT 次日)。

用法: python scripts/pit_lint.py [--root src scripts]
退出码: 有 ERROR → 1; 只有 WARN → 0(仍打印)。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(r"C:/Users/<USER>\finagent")

RE_SS = re.compile(r"searchsorted\(")
RE_SIDE_LEFT = re.compile(r"side\s*=\s*['\"]left['\"]")
RE_SIDE_RIGHT = re.compile(r"side\s*=\s*['\"]right['\"]")


def scan(paths):
    errors, warns, infos, allowed = [], [], [], []
    for p in paths:
        for f in sorted(p.rglob("*.py")):
            try:
                lines = f.read_text(encoding="utf-8").splitlines()
            except Exception:
                continue
            for i, ln in enumerate(lines, 1):
                if not RE_SS.search(ln):
                    continue
                if RE_SIDE_LEFT.search(ln):
                    errors.append((str(f), i, ln.strip()))
                elif RE_SIDE_RIGHT.search(ln):
                    # _available_date 自身定义行含参数名 event_dates → 排除
                    if "event_dates" in ln:
                        continue
                    # as-of join: side="right") - 1 → 「最新 avail ≤ date」, 合法
                    if " - 1" in ln or "- 1" in ln:
                        infos.append((str(f), i, ln.strip()))
                    # 行内带 # pit-lint: 已知例外已核 = 独立 throwaway 脚本自实现次日映射已人核正确, 不报 WARN
                    elif "pit-lint:" in ln:
                        allowed.append((str(f), i, ln.strip()))
                    else:
                        warns.append((str(f), i, ln.strip()))
    return errors, warns, infos, allowed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", nargs="+", default=["src", "scripts"],
                    help="相对仓库根的扫描目录")
    args = ap.parse_args()
    paths = [ROOT / r for r in args.root if (ROOT / r).exists()]

    errors, warns, infos, allowed = scan(paths)

    print("=== PIT lint(#317 P5) ===")
    if errors:
        print(f"\n[ERROR] {len(errors)} 处 side='left'(盘后事件信号日期前视, 禁止):")
        for f, i, txt in errors:
            print(f"  {f}:{i}: {txt}")
    else:
        print("\n[ERROR] 0 处 side='left' ✓")
    if warns:
        print(f"\n[WARN] {len(warns)} 处自实现 PIT「次日」映射(应改调 _available_date):")
        for f, i, txt in warns:
            print(f"  {f}:{i}: {txt}")
    else:
        print("[WARN] 0 处自实现 ✓")
    if infos:
        print(f"\n[INFO] {len(infos)} 处 as-of join(side='right'-1, 合法非 PIT 次日):")
        for f, i, txt in infos:
            print(f"  {f}:{i}: {txt}")
    if allowed:
        print(f"\n[已核例外] {len(allowed)} 处自实现次日映射已人工核对 side=right 正确(独立脚本不 import 重依赖):")
        for f, i, txt in allowed:
            print(f"  {f}:{i}: {txt}")

    print(f"\n汇总: ERROR={len(errors)} WARN={len(warns)} INFO={len(infos)} 已核例外={len(allowed)}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
