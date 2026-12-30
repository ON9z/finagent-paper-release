# -*- coding: utf-8 -*-
"""MC-4 · **磁铁臂 v3（D2）**判决器 —— 冻结 v2 判决器的**薄重绑**（⛔ 不复写任何公式）。

═══ 它自己的规矩（准则 19）═══
· ⛔ 只读产物；⛔ 不重跑任何模型；⛔ 无开关、无参数（口径由冻结的预注册决定）。
· ⭐ 唯一改动 = 把 `docs/mc4-magnet-v2-verdict.py` 的模块级常量 `MAG_ARM` 重绑到 v3 臂名；
  **其余全部**（轴定义 / 阈值 / 统计量 / 守卫 / 否证 F1–F9 / 判据 B 闸）**原样 import**。
  ⇒ ⭐ 口径**不可能漂**：因为这里一行公式都没有（准则：判据口径只能从产出它的那个函数读）。
· ⚠ v2 判决器自己的横幅会打印「磁铁臂 v2」—— **那是它写死的标题**，本器在前后各打一行
  重绑声明，⛔ 不许把标题当口径。
· rc：与 v2 判决器完全一致（数据齐 ⇒ 0；缺主判数据 ⇒ 2）。

用法：`python -X utf8 docs/mc4-magnet-v3-verdict.py`
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
V2 = ROOT / "docs" / "mc4-magnet-v2-verdict.py"
MAG_ARM_V3 = "distill_v2_magnet_v3_arm_7b"


def _load():
    spec = importlib.util.spec_from_file_location("_mv2v_for_v3", V2)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["_mv2v_for_v3"] = m
    spec.loader.exec_module(m)          # ⚠ 有 `if __name__ == "__main__"` 卫兵 ⇒ 不跑 main()
    return m


def main() -> int:
    m = _load()
    old = m.MAG_ARM
    m.MAG_ARM = MAG_ARM_V3
    print("═" * 78)
    print("⭐ v3(D2) 重绑声明：MAG_ARM  %s → %s" % (old, m.MAG_ARM))
    print("   其余常量（CTRL_ARM/SEEDS/ALPHA/DELTA_WIN/CF_MARGIN/轴/否证）**逐字未动**。")
    print("   预注册 = docs/mc4-magnet-v3-prereg-20261017.md（口径与 v2 逐字相同）。")
    print("═" * 78)
    try:
        rc = m.main()
    finally:
        print("═" * 78)
        print("⭐ 上面正文里凡写「磁铁臂 v2 / magnet_v2」的，本轮**实际臂 = %s**"
              "（该字样是 v2 判决器写死的标题，⛔ 不是本轮口径）。" % MAG_ARM_V3)
        print("═" * 78)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
