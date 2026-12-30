# -*- coding: utf-8 -*-
"""MC-4 蒸馏 v2 【唯一官方入口】—— pilot 跑之前必须先过这一关。

⭐ 为什么存在（顾问第 28 轮 附 D，逐字）：
    「蒸馏 v2 用 doc + `.sha256` 作为『记录』可以；但作为『机制』不够。
      **若 gate/run 不读这个 hash，它就不在自动通路上**。和 Q1 一样，要么让官方入口校验它，
      要么它只是说明文，不是冻结。」
⇒ 本脚本 = 那个「读 hash 的官方入口」。pilot 运行器**必须**先调它，⛔ 不许绕过。

判据（双向）：
    · 冻结件被改一个字节 ⇒ **rc=2**，⛔ 不许开跑（喂靶记录见 `docs/mc4-method-update-20261010.md` §9/§10）
    · 冻结件与旁挂一致 ⇒ rc=0，并打印冻结的硬门 G1–G5 与停手条件（供操作者照着执行）

⛔ 本脚本**不执行**任何训练 / 老师调用 —— 它只当闸门与说明书。
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_FROZEN = ROOT / "docs" / "mc4-distill-v2-frozen-20261010.md"
DEFAULT_SIDECAR = ROOT / "docs" / "mc4-distill-v2-frozen-20261010.sha256"
REQUIRED_GATES = ("G1", "G2", "G3", "G4", "G5")


def main() -> int:
    ap = argparse.ArgumentParser()
    # ⚠ --frozen/--sidecar 只为【自证】而存在：拿一个被改过的**副本**喂闸门，
    #   ⛔ 绝不原地改真的冻结件（改在任意一点被打断都留下原状）。
    ap.add_argument("--frozen", default=str(DEFAULT_FROZEN))
    ap.add_argument("--sidecar", default=str(DEFAULT_SIDECAR))
    a = ap.parse_args()
    FROZEN, SIDECAR = pathlib.Path(a.frozen), pathlib.Path(a.sidecar)

    print("=" * 74)
    print("MC-4 蒸馏 v2 —— pilot 前置闸门")
    print("=" * 74)
    if not FROZEN.exists():
        print(f"⛔ 冻结件不存在：{FROZEN}"); return 2
    if not SIDECAR.exists():
        print(f"⛔ 旁挂哈希不存在：{SIDECAR} ⇒ 无法证明它没被改过"); return 2

    want = SIDECAR.read_text(encoding="utf-8").split()[0].strip().lower()
    got = hashlib.sha256(FROZEN.read_bytes()).hexdigest()
    print(f"冻结件 : {FROZEN.name}")
    print(f"旁挂   : {want}")
    print(f"实测   : {got}")
    if want != got:
        print("⛔ 哈希不符 ⇒ **rc=2，pilot 不许开跑**（冻结件在跑之前被改过：要么是误改，"
              "要么是事后调参）")
        return 2
    print("✅ 冻结件与旁挂一致")

    body = FROZEN.read_text(encoding="utf-8")
    missing = [g for g in REQUIRED_GATES if f"| {g} |" not in body]
    if missing:
        print(f"⛔ 冻结件里找不到硬门 {missing} ⇒ rc=2（这一版冻结件不完整）")
        return 2
    print(f"✅ 硬门 {', '.join(REQUIRED_GATES)} 均在件内")
    for key in ("## 3. 冻结的停手条件", "## 4. 冻结的老师预算口径"):
        if key not in body:
            print(f"⛔ 冻结件缺小节 {key!r} ⇒ rc=2"); return 2
    print("✅ 停手条件 / 老师预算 两节均在")
    print("\n⚠ 判据提醒（⛔ 不是建议，是硬门 —— 顾问第 27/28 轮）：")
    print("   · 只加 canonical 等价的【表面变体】= 不发新单元 ⇒ 生成件与 mine/local_test 的")
    print("     (skeleton, 签名) 交集必须 = 0，且 new_units > 0，否则【停】")
    print("   · pilot 有效通过率 < 80% ⇒ 【停】· criteria 自证非 100% ⇒ 【停】")
    print("   · ⛔ 老师调用 300+ 是**上界不是目标**；重问已有问题 = 废动作")
    return 0


if __name__ == "__main__":
    sys.exit(main())
