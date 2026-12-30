# -*- coding: utf-8 -*-
"""跨轮接手的 **O(1) 锚点** —— 把「读 994 KB 的末尾」换成「读固定指针 + 定长 handoff」。

## 为什么（⚠ 出处：外部顾问 2026-09-29 的 Q3，逐字）
> 「把『读 994 KB 末尾』改成『读固定指针 + 固定 handoff』… **成本 O(1)，不随总轮次增长**」
> 「铁律保留：**旧 994 KB 不删，归档为 `LEGACY`** · 超 4 KB 的 handoff 拆成
>  『handoff + appendix 链接』，**不删内容** · `anchor_append.py` **拒绝超限或缺字段的块**」

⚠ 而**为什么要动它**（我**实测**的数，⛔ 不是估计）：
  `docs/AUTONOMOUS-BRIEF-20260926.md` = **993,873 字节 / 11,940 行 / 190 块**，均块 ~5.2 KB，
  ⚠ **每轮还在涨** ⇒ ⭐ 「读末尾」的成本**单调上升**，而它是**跨轮唯一入口** ✓
  ⇒ 顾问的 ROI 排序里这是**第一**（「它无界增长且是唯一入口」）✓

## ⭐⭐ 编号规则（⭐ 2026-10-04 —— 一次**真实覆盖事故**后订正，⚠ 读这一段再改这个文件）
    · 块号真源 = **`INDEX.jsonl` 里已登记块号的 `max + 1`**。
      ⛔ **不是** `len(handoff/*.md)` —— 后者「删一个块就留洞 ⇒ 个数不变 ⇒ 重号 ⇒ **静默覆盖**
      一块**已提交**的旧块」（⚠ 已真实发生，块 `000473` 被覆盖过，从 git 零 diff 恢复）。
    · 写前**双断言**，撞号 ⇒ **响亮失败（rc=3）**，⛔ **不自动换号**（自动换号=静默继续，
      会让「有人在乱动 `handoff/` 或索引」永远不被发现）：
        ① `INDEX` 空而目录有块 ⇒ 拒（真源会退化成那条老规则）
        ② 目标号的文件已在盘上而 INDEX 不认识 ⇒ 拒（未登记块）
    · ⚠ **操作纪律**：⛔ 别从 `handoff/` 删 `.md`；要撤一个块 ⇒ 原地补一个等长占位块。
    · ⭐ 喂靶：`selftest` 里的 `_selftest_ids()`（控制靶必绿 · 两个冲突靶必红 · 快照靶）。

## 形状（⚠ 旧文件原位不动 ⇒ [[work-style-tier-not-delete]]：分层，⛔ 不是删）
    docs/anchor/
      LATEST                 一行：最新 handoff 的相对路径
      NOW.md                 ≤4 KB：**当前状态**（接手时只读它 + LATEST 指向的那块）
      INDEX.jsonl            每轮一行：round/ts/handoff/bytes/sha8/tags
                             ⚠ `bytes`/`sha8` 的**口径 = 盘上那份的字节**（CRLF），
                               ⛔ 不是 `str.encode()` 的 LF 数 —— 见 `_disk_bytes()`（2026-10-05 修 B2）
      handoff/NNNNNN.md      每轮一块，**有 schema、有上限**
      LEGACY.md              指向旧锚点的**指针**（⛔ 不复制内容、⛔ 不删旧文件）

## 用法
    python -X utf8 scripts/anchor_handoff.py init                 # 建骨架（幂等）
    python -X utf8 scripts/anchor_handoff.py show                 # 接手：读 LATEST + NOW（O(1)）
    python -X utf8 scripts/anchor_handoff.py append --from-file F # 追加一轮（⚠ 会校验）
    python -X utf8 scripts/anchor_handoff.py selftest             # 喂靶自证（含「超限必须拒」）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
A = ROOT / "docs" / "anchor"
LEGACY = ROOT / "docs" / "AUTONOMOUS-BRIEF-20260926.md"
# ⚠ 上限是**判据**，不是摆设：超过就拒（⭐ 否则「O(1)」当场退化成 O(N)）
MAX_BLOCK_BYTES = 4096
MAX_NOW_BYTES = 4096
# ⭐ schema：缺字段一律拒（顾问逐字：「拒绝超限或缺字段的块」）
REQUIRED = ("round", "now", "next", "risks")


def _sha8(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:8]


def _disk_bytes(text: str) -> bytes:
    """⭐ 即将【写到盘上】的那串字节 —— ⚠ 量与写必须【同一个函数】产出。

    ## 为什么有它（2026-10-05 修 B2；外部顾问 2026-10-05 逐字定的形状）
    ⚠ 旧写法：守卫量 `len(text.encode("utf-8"))`（`str` 读进来已过通用换行归一 = **LF**），
      而写盘用 `Path.write_text(text)` —— Windows 上 `newline=None` ⇒ 每个 `\\n` 转成 `\\r\\n`
      ⇒ ⭐ **盘上比守卫量到的多【行数】个字节** ⇒ 「块 ≤ 4096 字节」这条 O(1) 保证**静默漏过**。
    实测（2026-10-05，我本人跑）：**477 个真块里 32 个盘上 > 4096**（超 3–35 字节，
      超出量 == 该块行数）；`INDEX.jsonl` 登记的 `bytes` 也是同一个 LF 口径 ⇒ 与盘上 `st_size` 对不上。

    ⭐ 修法 = **写死 CRLF 并让「量到的」与「写下去的」由构造相等**：
      归一 LF → `encode` → 把 `\\n` 换成 `\\r\\n`。任何平台都产出同一串字节
      （⛔ 不再依赖 `write_text` 的本平台 newline 翻译，那正是「守卫去预测平台」的坏法）。
    ⚠ 副作用（顾问逐字）：`git` 的 `autocrlf`/`eol` 仍会在 `add`/`checkout` 时转换
      ⇒ 本仓已加 `.gitattributes` 把 `docs/anchor/handoff/*.md` 钉成 `eol=crlf`。
    """
    return text.replace("\r\n", "\n").encode("utf-8").replace(b"\n", b"\r\n")


def init() -> int:
    A.mkdir(parents=True, exist_ok=True)
    (A / "handoff").mkdir(exist_ok=True)
    if not (A / "LATEST").exists():
        (A / "LATEST").write_text("handoff/000000.md\n", encoding="utf-8")
    if not (A / "INDEX.jsonl").exists():
        (A / "INDEX.jsonl").write_text("", encoding="utf-8")
    if not (A / "NOW.md").exists():
        (A / "NOW.md").write_text(
            "# 当前状态（⭐ 接手先读这个 + `LATEST` 指向的那一块）\n\n"
            "⚠ 本文件是**定长**的：它只放「现在的状态」，⛔ 不放历史。历史进 `handoff/NNNNNN.md`。\n\n"
            "- 状态：**骨架已建，尚未接入**（⚠ 旧锚点仍在原位，见 `LEGACY.md`）\n"
            "- 下一步：按顾问 Q6 的顺序推进（防幻觉/权威统一 > 减冗余 > 优化 token > 减时间）\n",
            encoding="utf-8", newline="")   # ⭐ NOW.md 口径 = 显式 LF（2026-10-19：与 anchor_now_commit 同一口径）
    if not (A / "LEGACY.md").exists():
        # ⚠ 只放指针：⛔ 不复制、⛔ 不删除旧文件（[[work-style-tier-not-delete]]）
        (A / "LEGACY.md").write_text(
            "# LEGACY —— 旧锚点的**指针**（⚠ 内容不在这里，也**没有被删**）\n\n"
            "旧的跨轮锚点仍在原位：`docs/AUTONOMOUS-BRIEF-20260926.md`\n\n"
            "⚠ **默认不读它**（994 KB / 11,940 行 ⇒ 成本随轮次增长）。需要历史时才按需检索：\n"
            "```\ngrep -nE '^#{1,2} ' docs/AUTONOMOUS-BRIEF-20260926.md   # ⚠ 必须含 h1：顶部「⚡ 三十秒接手」是 # 级\n```\n",
            encoding="utf-8")
    print("  ✅ 骨架就位: %s" % A)
    for f in sorted(A.rglob("*")):
        if f.is_file():
            print("     %-28s %6d 字节" % (f.relative_to(A), len(f.read_bytes())))
    return 0


def show() -> int:
    if not A.exists():
        print("  ⛔ 骨架不存在 ⇒ 先跑 init"); return 1
    latest = (A / "LATEST").read_text(encoding="utf-8").strip()
    p = A / latest
    now = (A / "NOW.md").read_bytes()
    print("=" * 66)
    print("⭐ 接手（O(1)：LATEST + NOW，⛔ 不读 LEGACY）")
    print("=" * 66)
    print("  LATEST = %s（%d 字节）" % (latest, len(p.read_bytes()) if p.exists() else 0))
    print("  NOW.md = %d 字节" % len(now))
    print()
    print(now.decode("utf-8"))
    if p.exists():
        print("-" * 66)
        print(p.read_text(encoding="utf-8"))
    print("=" * 66)
    print("  ⚠ 需要历史 ⇒ %s（⛔ 默认不读）" % (A / "LEGACY.md").name)
    return len(now) + (len(p.read_bytes()) if p.exists() else 0)


TIME_RE = re.compile(r"\b(\d{2}):(\d{2}|\d?[xX]{1,2})\b")


def _round_time_violations(text: str, now=None) -> list[str]:
    """⭐ 校验 `round:` 行里的钟点**是不是真的**（⛔ 不许凭感觉估）。

    ## 为什么在这里（⚠ 2026-09-29 实伤 `W62`）
    ⭐ 我把 **`13:0x` / `13:1x`** 写进了**两个交接块 + 两条提交信息**，而 `date` 实测真值是 **12:55**。
    ⚠⚠ **根因不是懒**（本仓记忆逐字）：**我拿上下文里的【旧 `date` 输出】当【此刻】** ——
      那是「**过期的观测当作现在的**」。
    ⭐ 判据（本仓记忆逐字）：**把 `date` 与那次写入放进【同一个 Bash 调用】** ——
      ⚠「先跑 date」**不够**，它允许中间插入别的调用，**而那正是我犯 4 次的方式**。
    ⇒ ⭐ 所以本函数**用本脚本自己的时钟**（`datetime.now()`）当尺子 ——
      ⚠ **它天然与写入同一次调用**（`append()` 里紧跟其后就 `write_text`）⇒ ⛔ 骗不过 ✓

    ⚠ **只查 `round:` 那一行**（⛔ 不查全文）：⚠ `next:` 里的 `16:33` 之类是**计划时刻**，合法 ✓
    ⚠ `HH:Mx` / `HH:xx` = **占位符**（⚠ 那正是我实伤里的写法）⇒ ⛔ 一律拒（「没去量」不是时刻）
    ⚠ 容差 **10 分钟**（⚠ 本仓实测曾超前 10–20 分钟，我那天是 15–25 分钟 ⇒ 真伤会被抓住）
    """
    import datetime as _dt
    now = now or _dt.datetime.now()
    bad = []
    m = re.search(r"(?m)^\s*round\s*[:：](.*)$", text)
    if not m:
        return bad                      # ⚠ 没有 round 行 ⇒ 交给 REQUIRED 去报「缺字段」
    for hh, mm in TIME_RE.findall(m.group(1)):
        if not mm.isdigit():
            bad.append("⚠ `round:` 里的钟点 `%s:%s` **含占位符 x** ⇒ ⛔ 那不是时刻，是【没去量】"
                       " ⇒ ⭐ 处方：**把 `date` 与这次写入放进【同一个 Bash 调用】**" % (hh, mm))
            continue
        try:
            t = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
        except ValueError:
            bad.append("⚠ `round:` 里的 `%s:%s` 不是合法时刻" % (hh, mm)); continue
        d = abs((now - t).total_seconds()) / 60.0
        if d > 10.0:
            bad.append("⚠ `round:` 写 **%s:%s**，而本脚本此刻（⭐ **与写入同一次调用**）是 **%s**"
                       " ⇒ 差 **%.0f 分钟**（⚠ 我 2026-09-29 犯过 15–25 分钟）"
                       " ⇒ ⭐ 处方：**把 `date` 与这次写入放进同一个 Bash 调用**（⛔ 不是「下次记得」）"
                       % (hh, mm, now.strftime("%H:%M"), d))
    return bad


def _check_block(text: str, now=None) -> list[str]:
    """⭐ 校验：缺字段 / 超限 / **钟点是真的** ⇒ 返回违规清单（⛔ 空清单才放行）。"""
    bad = []
    n = len(_disk_bytes(text))          # ⭐ 量的是【即将写盘】的那串字节（2026-10-05 修 B2）
    if n > MAX_BLOCK_BYTES:
        bad.append("块 %d 字节 > 上限 %d（⭐ 「O(1)」的判据就是这一条）" % (n, MAX_BLOCK_BYTES))
    for k in REQUIRED:
        # ⚠ 认 `key:` 或 `**key**` 两种写法 —— 但**必须能找到**，⛔ 不靠人记
        if not re.search(r"(?m)^\s*(?:[-*]\s*)?(?:\*\*)?%s(?:\*\*)?\s*[:：]" % k, text):
            bad.append("缺字段 %r" % k)
    bad += _round_time_violations(text, now=now)
    return bad


def append(from_file: str) -> int:
    if not A.exists():
        print("  ⛔ 骨架不存在 ⇒ 先跑 init"); return 1
    src = pathlib.Path(from_file)
    if not src.exists():
        print("  ⛔ 找不到 %s" % src); return 1
    text = src.read_text(encoding="utf-8")
    # ⭐⭐ 2026-09-29 —— **`__NOW__` 由【本脚本自己的时钟】替换**（⚠ 不是「下次记得」）
    #   ⚠ 为什么：写钟点这件事我已经犯 **4 次**（最新一次超前 15–25 分钟）⇒
    #     ⭐ 断言只能**抓到**，替换能让它**写不错** ⇒ 直接移除失败模式 ✓
    #   ⚠ 替换与写入在**同一次调用**里（本函数内）⇒ 满足「把 date 与写入放进同一个调用」的原话 ✓
    if "__NOW__" in text:
        text = text.replace("__NOW__", time.strftime("%H:%M"))
    bad = _check_block(text)
    if bad:
        print("  ⛔ **拒绝写入**（⭐ 顾问逐字：「拒绝超限或缺字段的块」）:")
        for b in bad:
            print("       - %s" % b)
        return 2
    # ⭐⭐ 2026-10-04 —— **编号来源订正**（⚠ 一次真实覆盖事故后改的，⛔ 不是优化）
    #   事故：旧的 `n = len(handoff/*.md)` ⇒ **从 handoff/ 删掉任何一个 `.md` 就留一个洞**
    #         ⇒ ⭐ 个数**没变** ⇒ 算出**一个已被占用的号** ⇒ `write_text` **静默覆盖**
    #         了一块**已提交进 git** 的旧块（⚠ 已从 git 恢复，零 diff）。
    #   ✅ 新写法（⭐ 外部顾问 2026-10-04 逐字：「不用 count，也不用目录 max+1；
    #      用**索引里已提交块号**的 max+1」—— ⚠ 目录可被删，索引不会）：
    #        编号真源 = `INDEX.jsonl` 里已登记的块号。
    #   ⭐ 写前**双断言**（⭐ 与编号来源**独立**生效）：撞号 ⇒ **响亮失败**，⛔ 不自动换号
    #      （⚠ 自动换号 = 静默继续，会让「有人乱动目录/索引」永远不被发现）。
    _used = set()
    _idxp = A / "INDEX.jsonl"
    if _idxp.exists():
        for _ln in _idxp.read_text(encoding="utf-8").splitlines():
            _ln = _ln.strip()
            if not _ln:
                continue
            try:
                _r = json.loads(_ln).get("round", "")
            except Exception:
                continue
            if str(_r).isdigit():
                _used.add(int(_r))
    _files = [x for x in (A / "handoff").glob("*.md")]
    # ⭐ 写前**双断言**（⚠ 两条都**可以**被触发 ⇒ 都配了喂靶；⛔ 不写永不红的断言冒充闸）
    #   ① **真源不许退化**：INDEX 空而目录有块 ⇒ 会退回「数目录」那条老规则 ⇒ 拒（= 索引损坏态）
    if not _used and _files:
        print("  ⛔ **拒绝写入**：`INDEX.jsonl` 里没有任何块号，而 `handoff/` 里已有 %d 块"
              % len(_files))
        print("       ⚠ 编号真源会退化成【数目录】（= 造成覆盖事故的那条老规则）⇒ 先修索引再 append")
        return 3
    n = (max(_used) + 1) if _used else 0
    rid = "%06d" % n
    dst = A / "handoff" / ("%s.md" % rid)
    #   ② **未登记块**：该号的文件已在盘上而 INDEX 不知道它 ⇒ 拒（⛔ 不静默覆盖）
    if dst.exists():
        print("  ⛔ **拒绝写入**：`%s` 已存在，而 INDEX 里没有它（= **未登记块**）"
              % (dst.relative_to(ROOT) if str(dst).startswith(str(ROOT)) else dst))
        print("       ⚠ 人工恢复：先判它是保留（补一行 INDEX）还是移除，再 append")
        return 3
    blob = _disk_bytes(text)                       # ⭐ 量与写同一个函数产出（2026-10-05 修 B2）
    dst.write_bytes(blob)
    (A / "LATEST").write_text("handoff/%s.md\n" % rid, encoding="utf-8")
    # ⚠ INDEX 自己**单独显式 LF**（顾问逐字「INDEX.jsonl 单独显式 LF」）：`newline=""` 关掉
    #   Windows 的 \n→\r\n 翻译 ⇒ 它的字节数在任何平台都一样，⛔ 不与 handoff/*.md 的口径混。
    with open(A / "INDEX.jsonl", "a", encoding="utf-8", newline="") as f:
        f.write(json.dumps({"round": rid, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                            "handoff": "handoff/%s.md" % rid,
                            "bytes": len(blob), "sha8": _sha8(blob)},
                           ensure_ascii=False) + "\n")
    print("  ✅ 已追加 %s（%d 字节）· LATEST 已更新 · INDEX 加一行"
          % (dst.relative_to(ROOT) if str(dst).startswith(str(ROOT)) else dst,
             len(blob)))
    return 0


def _dir_hash(root: pathlib.Path) -> str:
    """整个目录（相对路径 + 内容）的指纹 —— ⭐ 用于「快照靶」：拒绝失败前后必须【逐字节不变】。"""
    h = hashlib.sha256()
    for f in sorted(root.rglob("*")):
        if f.is_file():
            h.update(str(f.relative_to(root)).encode())
            h.update(f.read_bytes())
    return h.hexdigest()[:12]


def _selftest_ids() -> int:
    """⭐ 准则 10 —— 拿**已知会覆盖**的样本喂【新编号规则】，证明它真的挡住了。

    ⭐ 四靶（⚠ 全部在 `tempfile` 临时目录里跑，⛔ 不碰真实 `docs/anchor/`）：
      · 控制靶（必须**绿**）：正常追加 ⇒ rc=0 · 新块 ✓ · LATEST ✓ · INDEX +1 行
      · 回归靶（必须**绿**，而**老规则会覆盖**）：删掉一个中间块留洞 ⇒ 新规则跳过洞；
        ⭐ 同时断言【被删洞旁边那块的内容逐字节没变】（= 老规则正是在这里静默覆盖的）
      · 冲突靶①（必须**红**）：INDEX 空而目录有块 ⇒ rc=3（真源退化 ⇒ 拒）
      · 冲突靶②（必须**红**）：盘上有 INDEX 不认识的块 ⇒ rc=3（未登记块 ⇒ 拒）
      ⚠ 后两靶还要过**快照靶**：被拒之后目录指纹必须与拒前【一模一样】。
    """
    import tempfile

    global A
    real_A = A
    fails = 0
    BLK = "round: 1\nnow: x\nnext: y\nrisks: z\n"

    def _seed(root: pathlib.Path, idx_rounds, files) -> pathlib.Path:
        a2 = root / "anchor"
        (a2 / "handoff").mkdir(parents=True, exist_ok=True)
        (a2 / "INDEX.jsonl").write_text(
            "".join(json.dumps({"round": "%06d" % r}) + "\n" for r in idx_rounds),
            encoding="utf-8")
        for f in files:
            (a2 / "handoff" / ("%06d.md" % f)).write_text(
                "round: 9%03d\nnow: x\nnext: y\nrisks: z\n" % f, encoding="utf-8")
        (a2 / "LATEST").write_text(
            "handoff/%06d.md\n" % (files[-1] if files else 0), encoding="utf-8")
        return a2

    def _run(a2: pathlib.Path, blk: str = BLK) -> int:
        global A
        A = a2                                   # ⭐ append 的路径全部从模块级 A 派生
        src = a2.parent / "_blk.md"
        src.write_text(blk, encoding="utf-8")
        return append(str(src))

    try:
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)

            # ---- 靶 1 · 控制靶（必须绿）----
            a2 = _seed(td / "ctl", [0, 1, 2], [0, 1, 2])
            rc = _run(a2)
            n_idx = len((a2 / "INDEX.jsonl").read_text(encoding="utf-8").strip().splitlines())
            good = (rc == 0 and (a2 / "handoff" / "000003.md").exists()
                    and n_idx == 4 and (a2 / "LATEST").read_text(encoding="utf-8").strip()
                    == "handoff/000003.md")
            print("   %s 控制靶：正常追加 ⇒ rc=%d · 000003.md=%s · INDEX=%d 行 · LATEST=%s"
                  % ("✅" if good else "❌", rc, (a2 / "handoff" / "000003.md").exists(), n_idx,
                     (a2 / "LATEST").read_text(encoding="utf-8").strip()))
            fails += 0 if good else 1

            # ---- 靶 2 · 回归靶（必须绿；⚠ 老规则会覆盖）----
            a2 = _seed(td / "reg", [0, 1, 2], [0, 1, 2])
            keep = (a2 / "handoff" / "000002.md").read_bytes()
            (a2 / "handoff" / "000001.md").unlink()          # ⭐ 留一个洞（= 事故的触发条件）
            rc = _run(a2)
            survived = (a2 / "handoff" / "000002.md").read_bytes() == keep
            good = (rc == 0 and (a2 / "handoff" / "000003.md").exists() and survived)
            old_n = len([x for x in (a2 / "handoff").glob("*.md")])   # ⚠ 老公式（仅用于对照打印）
            old_hits = (a2 / "handoff" / ("%06d.md" % old_n)).exists()
            print("   %s 回归靶：删 000001 后追加 ⇒ rc=%d · 新块 000003=%s · "
                  "**000002 内容未变**=%s（⚠ 老公式 `数目录`=%d ⇒ 指向已存在的块=%s）"
                  % ("✅" if good else "❌", rc, (a2 / "handoff" / "000003.md").exists(),
                     survived, old_n, old_hits))
            fails += 0 if good else 1

            # ---- 靶 3 · 冲突靶①（必须红：真源退化）----
            a2 = _seed(td / "ca", [], [0, 1, 2])
            h0 = _dir_hash(a2)
            rc = _run(a2)
            good = (rc == 3 and _dir_hash(a2) == h0)
            print("   %s 冲突靶①：INDEX 空 + 目录有 3 块 ⇒ rc=%d（期望 3）· 目录指纹未变=%s"
                  % ("✅" if good else "❌", rc, _dir_hash(a2) == h0))
            fails += 0 if good else 1

            # ---- 靶 4 · 冲突靶②（必须红：未登记块）----
            a2 = _seed(td / "cb", [0, 1, 2], [0, 1, 2, 3])
            h0 = _dir_hash(a2)
            rc = _run(a2)
            good = (rc == 3 and _dir_hash(a2) == h0)
            print("   %s 冲突靶②：盘上有 INDEX 不认识的 000003 ⇒ rc=%d（期望 3）· 指纹未变=%s"
                  % ("✅" if good else "❌", rc, _dir_hash(a2) == h0))
            fails += 0 if good else 1
    finally:
        A = real_A                                   # ⭐ 无论如何都还原真 A

    print("   编号规则喂靶：%d 项不符（0 = 全过；⭐ 其中 2 项是【必须红】的冲突靶）" % fails)
    return fails


def selftest() -> int:
    """⭐ 准则 10：拿**已知会失败**的样本喂一遍，证明闸真的会红。"""
    import datetime as _dt
    ok = 0
    fails = 0
    NOW = _dt.datetime(2026, 9, 29, 12, 55, 0)      # ⭐ 固定时钟 ⇒ 可复跑（⛔ 不依赖跑的时刻）
    cases = [
        # (名字, 正文, 给闸的「此刻」, 期望红)
        ("好块（字段齐、未超限）", "round: 1\nnow: x\nnext: y\nrisks: z\n", None, False),
        ("⭐ 超限块", "round: 1\nnow: %s\nnext: y\nrisks: z\n" % ("あ" * 2000), None, True),
        ("⭐ 缺字段块", "round: 1\nnow: x\n", None, True),
        ("⭐ 完全空块", "", None, True),
        # ⭐⭐ 时钟断言 —— ⚠ 第 5 条是我 **2026-09-29 的真实实伤**（原文照抄）
        ("⭐⭐ 实伤原样(占位符 13:0x)",
         "round: 2026-09-29 13:0x —— 我凭感觉写\nnow: x\nnext: y\nrisks: z\n", NOW, True),
        ("⭐ 实伤原样(超前 15 分钟)",
         "round: 2026-09-29 13:10 —— 我凭感觉写\nnow: x\nnext: y\nrisks: z\n", NOW, True),
        ("⭐ 正好对（不该误报）",
         "round: 2026-09-29 12:55 —— 对\nnow: x\nnext: y\nrisks: z\n", NOW, False),
        ("⚠ next 里的【计划时刻】不该误报",
         "round: 2026-09-29 12:55 —— 对\nnow: x\nnext: 16:33 核对 · 18:50 再看\nrisks: z\n",
         NOW, False),
    ]
    for name, text, now, want_red in cases:
        bad = _check_block(text, now=now)
        got_red = bool(bad)
        mark = "✅" if got_red == want_red else "❌"
        if got_red == want_red:
            ok += 1
        else:
            fails += 1
        print("   %s %-26s 期望红=%-5s 实测红=%-5s 违规 %d 条"
              % (mark, name, want_red, got_red, len(bad)))
    print("\n   selftest: %d 项不符（0 = 全过）· 其中 %d 项是【必须红】的坏样本"
          % (fails, sum(1 for c in cases if c[3])))
    print("   —— 编号规则（⭐ 2026-10-04 覆盖事故后新增的喂靶）——")
    fails += _selftest_ids()
    return fails


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("init", "show", "append", "selftest"))
    ap.add_argument("--from-file", default="")
    a = ap.parse_args()
    if a.cmd == "init":
        return init()
    if a.cmd == "show":
        return 0 if show() else 1
    if a.cmd == "selftest":
        return selftest()
    if not a.from_file:
        print("  ⛔ append 需要 --from-file"); return 1
    return append(a.from_file)


if __name__ == "__main__":
    raise SystemExit(main())
