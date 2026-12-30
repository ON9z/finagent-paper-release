# -*- coding: utf-8 -*-
"""MC-4 · **磁铁臂 P1（等剂量安慰剂）**判决器 —— 冻结 v2 判决器的**薄重绑**（⛔ 不复写任何公式）。

═══ 它自己的规矩（准则 19）═══
· ⛔ 只读产物；⛔ 不重跑任何模型；⛔ 无开关、无参数（口径由冻结的预注册决定）。
· ⭐ 唯一改动 = 把 `docs/mc4-magnet-v2-verdict.py` 的模块级常量 `MAG_ARM` 重绑到 P1 臂名；
  **其余全部**（轴定义 / 阈值 / 统计量 / 守卫 / 否证 / 判据 B 闸）**原样 import**。
  ⇒ ⭐ 口径**不可能漂**：这里一行公式都没有。
· ⚠ v2 判决器自己的横幅会打印「磁铁臂 v2」—— **那是它写死的标题**，本器在前后各打一行
  重绑声明，⛔ 不许把标题当口径。
· ⚠ 本器打印的 **判据 A（WIN/LOSE）不是本臂的判决量**：P1 问的是「剂量能否复现 F4 的越线」，
  判决规则在 `docs/mc4-magnet-p1-prereg-20261017.md` §4（R1 + D1 + D2 三件）。
  本器在这里的作用是**原样给出 R1（cf5/6/7 合并那一行）**，⛔ 不另算一遍。
· rc：与 v2 判决器完全一致（数据齐 ⇒ 0；缺主判数据 ⇒ 2）。

用法：`python -X utf8 docs/mc4-magnet-p1-verdict.py`
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
V2 = ROOT / "docs" / "mc4-magnet-v2-verdict.py"
MAG_ARM_P1 = "distill_v2_magnet_p1_arm_7b"


def _load():
    spec = importlib.util.spec_from_file_location("_mv2v_for_p1", V2)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["_mv2v_for_p1"] = m
    spec.loader.exec_module(m)          # ⚠ 有 `if __name__ == "__main__"` 卫兵 ⇒ 不跑 main()
    return m


def main() -> int:
    m = _load()
    old = m.MAG_ARM
    m.MAG_ARM = MAG_ARM_P1
    print("═" * 78)
    print("⭐ P1（等剂量安慰剂）重绑声明：MAG_ARM  %s → %s" % (old, m.MAG_ARM))
    print("   其余常量（CTRL_ARM/SEEDS/ALPHA/DELTA_WIN/CF_MARGIN/轴/否证）**逐字未动**。")
    print("   预注册 = docs/mc4-magnet-p1-prereg-20261017.md（口径与 v2 判决器逐字相同）。")
    print("   ⚠ 本器只交 R1（cf5/6/7 合并那一行）；P1 的判决规则见预注册 §4。")
    print("═" * 78)
    try:
        rc = m.main()
    finally:
        print("═" * 78)
        print("⭐ 上面正文里凡写「磁铁臂 v2 / magnet_v2」的，本轮**实际臂 = %s**"
              "（该字样是 v2 判决器写死的标题，⛔ 不是本轮口径）。" % MAG_ARM_P1)
        print("═" * 78)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
