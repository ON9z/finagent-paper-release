# -*- coding: utf-8 -*-
"""Z132 · 重写 §10.49(f)：`_z128` 是**唯一正文来源**，论文那一节改为逐字嵌入。

## 为什么要重写（不是美容，是订正）
第一版 §10.49(f) 断言「登记文本的 limit 把判决锁死在 ≤6/13 ⇒ 恒为模型错」。**算术是错的**：
- 登记文本：`query_iwencai_stocks(..., limit=100)` × `get_industry_stocks(industry=...)`（**默认 limit=30**）
  ⇒ `J ≤ 30/N`，`≥0.8` 要求 `N ≤ 37.5` ⇒ 只有 综合19 / 美容护理27 ⇒ 上限 **2/13** ⇒ 恒为「**模型错**」。
- 而**我实跑的 v1** 根本没按登记文本（金标侧写了 200）⇒ `J ≤ 100/N` ⇒ 上限 **8/13** ⇒ 恒为「**判不了**」。
- 第一版把这两件事混成了「上限 6/13」，两个数都不对。

⚠ 教训：这一节最该记的不是「limit 太小」，而是
**我先写了恒假的尺子，随后又没按自己写的那个跑** —— 只有逐行业逐个算上界才看得见。

## 修法
`_z128` 的正文**逐字**嵌进论文（⛔ 不再另行手写一份），避免两处漂移。

## 闸
① `_z128` 必须无孤立 LF。
② §10.49(f) 区域必须**恰好 1 处**，且其后紧邻 `## §10.50 `。
③ `_z122` 里旧哈希必须恰好 1 处。
④ 嵌入后：区域里必须含 `2/13`、`8/13`、`13/13` 三个数（⛔ 缺一个说明嵌错版）。
⑤ 改完 `_z122 --check-only` 与 `_z129` 必须 rc=0。
⑥ 复现件 6 件复制后哈希一致；论文孤立 LF 仍为 0。
"""
from __future__ import annotations
import datetime, hashlib, pathlib, re, shutil, subprocess, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
PY = r"C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe"
AM2 = SRC / "_z128_prereg_amend2_limits_20261103.md"
OLD_TITLE = "### (f) 修正件 2（**跑之前**写）：登记文本里的 limit 会把判决变成常数"   # 已重建过一次，现在是同名替换
NEW_TITLE = "### (f) 修正件 2（**跑之前**写）：登记文本里的 limit 会把判决变成常数"
FILES = ["_z122_run183_20261103.py", "_z127_sec1052_results_20261103.py",
         "_z128_prereg_amend2_limits_20261103.md", "_z129_nc_z122_20261103.py",
         "_z130_sec1049f_amend2_20261103.py", "_z132_sec1049f_v2_20261103.py"]


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    now = datetime.datetime.now().strftime("%H:%M")

    # ── ① _z128 规范化成 CRLF（哈希钉的是**盘上的字节**）
    b = AM2.read_bytes()
    nb = b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    AM2.write_bytes(nb)
    if nb.count(b"\n") - nb.count(b"\r\n") != 0:                               # ── 闸①
        print("⛔ 闸① _z128 仍有孤立 LF"); return 2
    body = nb.decode("utf-8").replace("\r\n", "\n").rstrip("\n")
    new_h = hashlib.sha256(nb).hexdigest()[:16]
    print("① _z128 规范化 %d B · 新哈希 %s" % (len(nb), new_h))

    # ── ③ _z122 换登记哈希
    z122 = SRC / "_z122_run183_20261103.py"
    t = z122.read_bytes().decode("utf-8")
    m = re.findall(r'AMEND2_SHA16 = "([0-9a-f]{16})"', t)
    if len(m) != 1:                                                            # ── 闸③
        print("⛔ 闸③ _z122 里 AMEND2_SHA16 出现 %d 次 ≠ 1" % len(m)); return 2
    z122.write_bytes(t.replace('AMEND2_SHA16 = "%s"' % m[0],
                               'AMEND2_SHA16 = "%s"' % new_h).encode("utf-8"))
    print("③ _z122 登记哈希 %s → %s" % (m[0], new_h))

    # ── ④ _z130 打上「已被取代」的戳（⛔ 不删：它是历史件）
    z130 = SRC / "_z130_sec1049f_amend2_20261103.py"
    t = z130.read_bytes().decode("utf-8")
    if "已被 _z132 取代" not in t:
        t = t.rstrip("\n") + (
            "\n\n# ⚠ 2026-11-03 %s：本件写下的 §10.49(f) **第一版文本是错的** ——\n"
            "#   它把「登记文本 (100,30) ⇒ 上限 2/13」与「v1 实跑 (100,200) ⇒ 上限 8/13」\n"
            "#   混成了「上限 6/13」。⛔ 本件不要再跑；§10.49(f) 的正文由\n"
            "#   `_z132_sec1049f_v2_20261103.py` 从 `_z128` 正文**逐字嵌入**。" % now)
        z130.write_bytes(t.encode("utf-8"))
    print("④ _z130 已标「已被 _z132 取代」")

    # ── ⑤ 重建 §10.49(f)
    paper = PAPER.read_bytes().decode("utf-8")
    i = paper.find(OLD_TITLE)
    j = paper.find("\r\n## §10.50 ", i + 1)
    if i < 0 or j < 0 or paper.count(OLD_TITLE) != 1:                          # ── 闸②
        print("⛔ 闸② §10.49(f) 区域定位失败 i=%d j=%d n=%d"
              % (i, j, paper.count(OLD_TITLE)), flush=True); return 2

    L = [NEW_TITLE, "",
         "> 全文 `repro/_z128_prereg_amend2_limits_20261103.md`（sha256[:16] = `%s`）。" % new_h,
         "> 下面这一节的正文**逐字嵌入**该文件（⛔ 不另写一份，避免两处漂移）。", ""]
    L += body.split("\n")
    L += ["", "**本节引用的复现件（均在 `repro/` 下，逐字节核过）**", "",
          "| 文件 | 作用 | 字节 | sha256[:16] |", "|---|---|---:|---|"]
    DESC = {"_z122_run183_20261103.py": "§10.49 的执行件（limit → 1000）",
            "_z127_sec1052_results_20261103.py": "§10.52 结果成文",
            "_z128_prereg_amend2_limits_20261103.md": "修正件 2 全文（本节正文来源）",
            "_z129_nc_z122_20261103.py": "三条反控 + 一条正控",
            "_z130_sec1049f_amend2_20261103.py": "历史件：§10.49(f) 第一版（⛔ 已取代）",
            "_z132_sec1049f_v2_20261103.py": "本件（用 `_z128` 正文逐字重写本节）"}
    for f in FILES:
        p = SRC / f
        L.append("| `%s` | %s | %d | `%s` |" % (f, DESC[f], p.stat().st_size, sha(p)[:16]))
    block = "\r\n".join(L) + "\r\n"
    paper = paper[:i] + block + paper[j:]
    reg = paper[i:paper.find("\r\n## §10.50 ", i + 1)]
    for tok in ("2/13", "8/13", "13/13"):                                      # ── 闸④
        if tok not in reg:
            print("⛔ 闸④ 嵌入区域里没有 `%s` ⇒ 嵌错版了" % tok, flush=True); return 2
    print("⑤ §10.49(f) 已重建（%d B，含 2/13 · 8/13 · 13/13）" % len(reg.encode()))

    # ── ⑥ 表格行重算（§10.51 的 _z122 行也在这张正则的覆盖内）
    lines = paper.split("\r\n")
    ROW = re.compile(r"^\| `([^`]+)` \|(.*)\| (\d+) \| `([0-9a-f]{16})` \|$")
    touched = {}
    for k, ln in enumerate(lines):
        mm = ROW.match(ln)
        if not mm or mm.group(1) not in FILES:
            continue
        p = SRC / mm.group(1)
        lines[k] = "| `%s` |%s| %d | `%s` |" % (mm.group(1), mm.group(2), p.stat().st_size, sha(p)[:16])
        touched[mm.group(1)] = touched.get(mm.group(1), 0) + 1
    print("⑥ 表行重算：%s" % touched)
    paper = "\r\n".join(lines)

    # ── ⑦ 自证（论文**落盘之前**跑；红了就一个字都不写）
    #   ⚠ 两道闸只读 `_z128` 的哈希与自己的副本，⛔ 不读论文 ⇒ 可以先验后写。
    for label, args in (("_z122 --check-only", ["logs/tmp/_mc4/_z122_run183_20261103.py", "--check-only"]),
                        ("_z129 反控", ["logs/tmp/_mc4/_z129_nc_z122_20261103.py"])):
        r = subprocess.run([PY, "-X", "utf8"] + args, cwd=str(REPO),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print("⑦ %-22s rc=%d %s" % (label, r.returncode, "✅" if r.returncode == 0 else "⛔"))
        if r.returncode != 0:                                                  # ── 闸⑤
            print((r.stdout or "")[-900:], flush=True); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(paper.encode("utf-8"))                                     # 原子替换，⛔ 不留中间态
    import os
    os.replace(tmp, PAPER)
    print("⑦ 论文 %d → %d B（%+d）" % (len(b0), len(paper.encode()), len(paper.encode()) - len(b0)))

    # ── ⑧ 复现件同步
    for f in FILES:
        shutil.copyfile(SRC / f, DST / f)
        if sha(DST / f) != sha(SRC / f):                                       # ── 闸⑥
            print("⛔ 闸⑥ 复制后哈希不符：%s" % f, flush=True); return 2
    a = PAPER.read_bytes()
    print("⑧ repro 6 件同步 ✅ · 论文 %d B · 孤立 LF %d"
          % (len(a), a.count(b"\n") - a.count(b"\r\n")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
