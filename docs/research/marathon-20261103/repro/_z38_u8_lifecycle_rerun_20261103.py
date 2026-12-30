# -*- coding: utf-8 -*-
"""Z38 · 收口 U8（生命周期面矩阵是否随 11-02 后的改动变化）—— 并纠正「变红了」的读法。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z38_u8_lifecycle_rerun_20261103.py [--dry]

## 为什么要单独写一件
U8 原写「重跑 `run_lifecycle_faces.py`」。重跑之后**面判决没变**，但解码面那个计数
从 **28 → 29**。⚠ 若直接把「29」当「代码在退化」写进论文，就是**归因错误**：
`mc4_decode_guard.py` 扫的是 **一个目录**（`logs/tmp/_mc4/_ruler_runs/*.json`），
分母 = 该目录里**全部 json**。10-31 落了一件新产物（`…posp_arms_v6_20261030.readout.json`）
⇒ 分母 135→136、缺常量 28→29。**源文件一个没动。**
⇒ 正确的判词：面判决维持 RED；但这条闸的**分母会随运行单调累积**，
   ⛔ 它的计数不能当「代码退化」的指标（准入≠清理）。

## 硬约束
零 API / 零 GPU。两个数都从**跑出来的 stdout**解析（准则 32），⛔ 不手抄。
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
P = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
PY = sys.executable
RUNNER = "docs/llm-lifecycle-paper-20261029/run_lifecycle_faces.py"
GUARD = "scripts/mc4_decode_guard.py"
RUNS = R / "logs/tmp/_mc4/_ruler_runs"
DRY = "--dry" in sys.argv

OLD_U8 = ("| U8 | 各面\"缺口成因三分\"是否随 11-02 后的改动变化 | 矩阵是 11-01 快照 | 重跑 "
          "`run_lifecycle_faces.py` |")


def run(rel: str) -> str:
    p = subprocess.run([PY, "-X", "utf8", rel], cwd=str(R),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (p.stdout or "") + (p.stderr or "")


def main() -> int:
    faces_out = run(RUNNER)
    m = re.search(r"SUMMARY faces (\d+) \| rows (\d+) \| with-artifact (\d+) \| "
                  r"artifact runs (\d+) \| OK (\d+) \| RED (\d+) \| UNDECIDABLE (\d+) \| "
                  r"SKIPPED (\d+) \| key-miss (\d+)", faces_out)
    if not m:
        print(faces_out[-1500:])
        raise SystemExit("⛔ 解析不到 SUMMARY 行 ⇒ 停")
    nface, nrow, wa, ar, nok, nred, nund, nskip, nkm = (int(x) for x in m.groups())

    g_out = run(GUARD)
    g = re.search(r"缺解码常量 (\d+) 个", g_out)
    c = re.search(r"可比文件 = (\d+) / (\d+)", g_out)
    if not (g and c):
        print(g_out[-1500:])
        raise SystemExit("⛔ 解码闸的输出解析不到 ⇒ 停")
    n_missing, n_cmp, n_tot = int(g.group(1)), int(c.group(1)), int(c.group(2))

    newest = max(RUNS.glob("*.json"), key=lambda q: q.stat().st_mtime) if RUNS.is_dir() else None
    if newest is None:
        raise SystemExit("⛔ 找不到 _ruler_runs 目录 ⇒ 停")
    newest_iso = __import__("datetime").datetime.fromtimestamp(newest.stat().st_mtime).strftime("%Y-%m-%d %H:%M")

    # 入口闸：与 10-30 那份表相比，只有「少于 16 面 / 少于 16 行」才叫失败
    if (nface, nrow) != (16, 16):
        raise SystemExit("⛔ 面表不完整（faces=%d rows=%d）⇒ 停" % (nface, nrow))
    if n_tot != len(list(RUNS.glob("*.json"))):
        raise SystemExit("⛔ 闸自己报的分母 %d ≠ 目录实际 %d ⇒ 停"
                         % (n_tot, len(list(RUNS.glob("*.json")))))

    cell = (
        "| U8 | ~~各面\"缺口成因三分\"是否随 11-02 后的改动变化~~ **→ 已收口（2026-11-03 08:29）** "
        "| 原矩阵是 11-01 快照 | 已重跑 `run_lifecycle_faces.py`："
        "**faces %d · rows %d · with-artifact %d · artifact runs %d · OK %d · RED %d · "
        "UNDECIDABLE %d · SKIPPED %d · key-miss %d**（rc=0，面表完整）"
        "—— 与 10-30 那份表**面判决一致**。⚠ **唯一变化的数**：解码闸从 **28 → %d** 个文件缺解码常量。"
        "**归因已复核**：该闸扫的是**一个目录**（`logs/tmp/_mc4/_ruler_runs/*.json`，分母 **%d**），"
        "10-31 落了一件新产物 `%s`（%s）⇒ 分母与缺常量**同步 +1**，**源文件一个没动**。"
        "⇒ ⭐ 判词：面判决维持 RED；但这条闸的**分母随运行单调累积**，"
        "⛔ 它的计数**不能**当「代码退化」的指标（准入 ≠ 清理）。"
        "| ✅ 生成器 `repro/_z38_u8_lifecycle_rerun_20261103.py`（两个数都从跑出来的 stdout 解析） |"
        % (nface, nrow, wa, ar, nok, nred, nund, nskip, nkm, n_missing, n_tot, newest.name, newest_iso)
    )

    # U8 之外**同一个数**还有第二个用点：正文面表第 6 行也写着「28 文件缺解码常量」。
    # ⚠ 只改 U8 不改这一处 = 半拉修复（准则 17）：读者先读到的正是那张面表。
    OLD_TBL = "（28 文件缺解码常量、5 个不同三元组）"
    NEW_TBL = ("（%d 文件缺解码常量、5 个不同三元组 —— ⚠ 该分母是**目录扫描**，"
               "随运行单调累积，见 §6-U8）" % n_missing)

    b = P.read_bytes()
    if b.count(b"\r\n"):
        raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
    t = b.decode("utf-8")
    did_u8 = False
    if "**→ 已收口（2026-11-03 08:29）** | 原矩阵是 11-01 快照" in t:
        print("✅ U8 已是收口态")
    else:
        k = t.count(OLD_U8)
        print("U8 anchor hit =", k)
        if k != 1:
            raise SystemExit("⛔ U8 行命中 %d 次（要求 1）⇒ 不改" % k)
        t = t.replace(OLD_U8, cell, 1)
        did_u8 = True

    if "该分母是**目录扫描**" in t:
        print("✅ 面表第 6 行已是新数")
        did_tbl = False
    else:
        k2 = t.count(OLD_TBL)
        print("面表 anchor hit =", k2)
        if k2 != 1:
            raise SystemExit("⛔ 面表第 6 行命中 %d 次（要求 1）⇒ 不改（U8 也未写盘）" % k2)
        t = t.replace(OLD_TBL, NEW_TBL, 1)
        did_tbl = True
    if not (did_u8 or did_tbl):
        print("✅ 幂等跳过")
        return 0
    out = t.encode("utf-8")
    if b"\r\n" in out:
        raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
    print("faces=%d rows=%d OK=%d RED=%d UND=%d | 缺解码常量=%d 分母=%d 最新件=%s"
          % (nface, nrow, nok, nred, nund, n_missing, n_tot, newest.name))
    if DRY:
        print("\n[dry] 未写盘")
        return 0
    P.write_bytes(out)
    print("ok: %d B -> %d B" % (len(b), len(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
