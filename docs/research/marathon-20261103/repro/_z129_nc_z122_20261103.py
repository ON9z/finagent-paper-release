# -*- coding: utf-8 -*-
"""Z129 · 对 Z122 的闸做**反向自证**（准则 10：拿已知会失败的样本喂一遍，证明它真的会红）。

三条反控，⛔ 都不碰原件（全部在 `_nc_z122/` 里对副本做）：
  NC1 代码把 ALT_LIMIT 改回 100（修正件仍写 1000）⇒ 闸③b 必须红（代码 ≠ 文档）
  NC2 登记哈希改成 0000000000000000            ⇒ 闸③a 必须红（前置条件被改过）
  NC3 造一份「合法的修正件 3」把两个 limit 都写成 100、哈希也对上
      ⇒ 闸③a/③b 绿，但 ⚠ **闸④b 必须红**（最大行业 410 > limit 100）
      —— 这条证明④b不是恒绿：它恰好在「截断又回来了」那个输入上红。

每条都同时报 rc 与命中哪一行；rc 必须 ≠ 0。
"""
from __future__ import annotations
import hashlib, pathlib, re, shutil, subprocess, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
NC = SRC / "_nc_z122"
PY = r"C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe"
Z122 = SRC / "_z122_run183_20261103.py"
AM2 = SRC / "_z128_prereg_amend2_limits_20261103.md"


def run(p: pathlib.Path) -> tuple[int, str]:
    r = subprocess.run([PY, "-X", "utf8", str(p), "--check-only"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    NC.mkdir(exist_ok=True)
    base = Z122.read_bytes().decode("utf-8")
    # ⚠ 旧的登记哈希**从被改的那份文件里读**，⛔ 不写死 —— 否则修正件一改，这条反控就锚空了（而它不会报错）
    _old = re.search(r'AMEND2_SHA16 = "([0-9a-f]{16})"', base).group(1)
    src_am2 = AM2.read_bytes().decode("utf-8")
    fails = []

    # ── NC1：代码改回 100，文档仍写 1000
    p1 = NC / "nc1_code_back_to_100.py"
    t1 = base.replace("ALT_LIMIT = 1000", "ALT_LIMIT = 100")
    assert t1 != base, "NC1 锚点没命中"
    p1.write_text(t1, encoding="utf-8", newline="\n")
    rc1, o1 = run(p1)
    hit1 = "闸③ 代码 ALT_LIMIT=100" in o1
    print("[NC1] rc=%d 命中③b=%s" % (rc1, hit1))
    print("      " + (o1.strip().splitlines() or [""])[0][:150])
    if rc1 == 0 or not hit1:
        fails.append("NC1")

    # ── NC2：登记哈希改错
    p2 = NC / "nc2_bad_hash.py"
    t2 = base.replace('AMEND2_SHA16 = "%s"' % _old, 'AMEND2_SHA16 = "0000000000000000"')
    assert t2 != base, "NC2 锚点没命中"
    p2.write_text(t2, encoding="utf-8", newline="\n")
    rc2, o2 = run(p2)
    hit2 = "闸③ 修正件 2 的 sha256" in o2
    print("[NC2] rc=%d 命中③a=%s" % (rc2, hit2))
    print("      " + (o2.strip().splitlines() or [""])[0][:150])
    if rc2 == 0 or not hit2:
        fails.append("NC2")

    # ── NC3：一份「合法但 limit=100」的修正件 3 ⇒ ③a/③b 绿，④b 红
    am3 = SRC / "_nc_z122" / "_nc3_amend_limits_100.md"
    t3a = src_am2.replace("ALT_LIMIT = 1000", "ALT_LIMIT = 100").replace(
        "GOLD_LIMIT = 1000", "GOLD_LIMIT = 100")
    assert t3a != src_am2, "NC3 修正件锚点没命中"
    am3.write_bytes(t3a.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
    h3 = hashlib.sha256(am3.read_bytes()).hexdigest()[:16]
    p3 = NC / "nc3_limit_100_but_hash_ok.py"
    t3 = (base
          .replace("ALT_LIMIT = 1000", "ALT_LIMIT = 100")
          .replace("GOLD_LIMIT = 1000", "GOLD_LIMIT = 100")
          .replace('AMEND2_SHA16 = "%s"' % _old, 'AMEND2_SHA16 = "%s"' % h3)
          .replace('REPO / "logs" / "tmp" / "_mc4" / "_z128_prereg_amend2_limits_20261103.md"',
                   'REPO / "logs" / "tmp" / "_mc4" / "_nc_z122" / "_nc3_amend_limits_100.md"'))
    p3.write_text(t3, encoding="utf-8", newline="\n")
    rc3, o3 = run(p3)
    ok3a = "✅ 闸③" in o3
    hit3 = "闸④b" in o3
    print("[NC3] rc=%d ③绿=%s 命中④b=%s" % (rc3, ok3a, hit3))
    print("      " + (o3.strip().splitlines() or [""])[-1][:150])
    if rc3 == 0 or not hit3 or not ok3a:
        fails.append("NC3")

    # ── 正控：原件必须仍然全绿（否则上面三条红可能是别的原因）
    rc0, o0 = run(Z122)
    print("[正控] 原件 rc=%d" % rc0)
    if rc0 != 0:
        fails.append("正控")
        print("      " + o0.strip()[:200])

    print("\n%s" % ("✅ 四条全过（3 红 + 1 绿）" if not fails else "⛔ 失败：%s" % fails))
    return 0 if not fails else 2


if __name__ == "__main__":
    sys.exit(main())
