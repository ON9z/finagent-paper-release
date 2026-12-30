# -*- coding: utf-8 -*-
"""**锚点 `NOW.md` 的写入口** —— ⭐ 让「历史 append 进定长容器」这件事**不可能发生**。

## 为什么（⚠ 2026-09-29 实测 + 外部顾问第十/十一轮逐字）
⭐ **实测**：`NOW.md` 一夜从 **394 → 39,537 字节（100 倍）**，⚠ 而它开头逐字写着
「**定长**：只放『现在的状态』，⛔ 不放历史（历史进 `handoff/NNNNNN.md`）」——
⚠ **95% 的体积是 20 个「本轮做了什么」的历史追加块** ✓
⭐ 顾问逐字：
  · ⭐ **「只在读时检查不够。坏写已经发生，可能已经被注入；漏放无痛，闸会偏。必须把检查挂到写路径。」**
  · ⭐ **「正常写入路径不可能 append，绕道必留痕并响亮失败。」**
  · ⭐ 「**调大预算不算修好，算机制变更**」

## 形状（⚠ 顾问给的：草稿 → 检查 → 原子替换 → 拒绝区）
    python -X utf8 scripts/anchor_now_commit.py commit --from-file <草稿.md>
      ⇒ ⭐ **四条检查全过**才 `os.replace` 覆盖 `NOW.md`（⚠ 原子替换）✓
      ⇒ ⚠ **任何一条不过** ⇒ 写进 `docs/anchor/rejected/` + **rc=1 + 响亮**（⛔ 不静默降级）✓
    python -X utf8 scripts/anchor_now_commit.py check --from-file <草稿.md>   # ⚠ 只检查、不写
    python -X utf8 scripts/anchor_now_commit.py selftest                     # ⚠ 拿已知坏样本自证

## ⭐ 四条检查（⚠ 每条都对应一次真实事故）
1. ⭐ **上界**：字节 ≤ `anchor_handoff.MAX_NOW_BYTES`（⚠ 单一下载源，⛔ 不复制那个数）
2. ⭐⭐ **不许有【带日期的块】** —— ⚠ 那是「历史」的形状（🌰 `## ⭐ 03:1x —— …`）
   ⇒ ⭐ **这正是本脚本存在的理由**：⚠ 我昨夜那 20 个块**全部**是这种标题 ✓
3. ⚠ **必有锚**：必须含 `## ⏳ 下一步` 与 `## ⚠ 已知会烂`（⚠ 缺 ⇒ 那是【断路】，⛔ 不是「通过」）
4. ⚠ **控制字节**：⛔ 不含 `<0x20`（除 `\\t\\n\\r`）—— ⚠ 今夜我因 heredoc 把 `0x07` 写进了这个文件 ✓
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import shutil
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
ANCHOR = ROOT / "docs" / "anchor"
NOW = ANCHOR / "NOW.md"
REJECT = ANCHOR / "rejected"
# ⭐⭐ **上界用【白名单】，⛔ 不用「标题含日期」这个代理量**
#   ⚠ 我第一版用的是 DATED_H2（标题含日期 ⇒ 判历史）—— ⚠ **而「## ⏳ 下一步」这一节
#     的标题里恰好带日期** ⇒ ⭐ 它把**锚点小节本身**误杀了 ⇒ ⭐ **代理量双向错**（本仓已记）✓
#   ⇒ ✅ 改成：**只允许出现【这几个已知的锚点小节】；任何别的 `## ` ⇒ 拒绝** ✓
#     ⭐ 这与上面那条 `NEED`（**必须含**）正好是 **下界 / 上界 的对偶** ✓
ALLOWED_H2 = ("## ⏳ 下一步", "## ⚠ 已知会烂")
ANY_H2 = re.compile(r"(?m)^##\s.*$")
NEED = ("## ⏳ 下一步", "## ⚠ 已知会烂")


def _disk_bytes(text: str) -> bytes:
    """⭐ 即将【写到盘上】的那串字节 —— ⚠ 量与写必须【同一个函数】产出（准则 32）。

    ⚠ 2026-10-19 实测事故（我本人踩）：旧写法 `violations()` 量
    `len(text.encode("utf-8"))`（= **LF** 口径），而 `tmp.write_text(text)`
    在本平台（Windows, `newline=None`）把每个 `\\n` 翻成 `\\r\\n`
    ⇒ 草稿量到 **4088**、落盘 **4117**（+29 = 行数），**而 check 打印「四条全过 ✓」**。
    ⇒ NOW.md 当场超上限 4096 被写成 4117 —— 与 `anchor_handoff._disk_bytes()`（2026-10-05 修 B2）
      是**同一个形状**，只是这个兄弟件当时没跟着修。

    ⭐ 本件口径 = **显式 LF**（NOW.md 历史就是 LF；⛔ 不跟随 handoff 块的 CRLF 口径）：
      读（`newline=""`）· 量（本函数）· 写（`write_bytes`）三者同一串字节。
    """
    return text.replace("\r\n", "\n").encode("utf-8")


def _max_bytes() -> int:
    import importlib.util as ilu
    sp = ilu.spec_from_file_location("_ah", ROOT / "scripts" / "anchor_handoff.py")
    mod = ilu.module_from_spec(sp); sp.loader.exec_module(mod)
    return mod.MAX_NOW_BYTES          # ⭐ 单一事实源，⛔ 不复制这个数


def violations(text: str) -> list[str]:
    """⭐ 返回违规清单（⛔ 空清单才放行）。⚠ 纯函数。"""
    bad = []
    n = len(_disk_bytes(text))          # ⭐ 量的是【即将写盘】的那串字节（2026-10-19 修）
    mx = _max_bytes()
    if n > mx:
        bad.append("上界：%d 字节 > %d（超 %d）⇒ ⭐ 处方：把【已完成的块】移进 handoff/NNNNNN.md"
                   "（⚠ 分层，⛔ 不是删）· ⚠ **调大预算不算修好，算机制变更**" % (n, mx, n - mx))
    others = [h.strip() for h in ANY_H2.findall(text)
              if not any(h.startswith(a) for a in ALLOWED_H2)]
    if others:
        bad.append("⭐⭐ **出现了 %d 个【白名单外】的 `## ` 小节**（🌰 %s）⇒ ⚠ 那些是【历史 / 追加】的形状"
                   " ⇒ ⭐ 本容器**只放【现在的状态】**，历史进 `handoff/NNNNNN.md`（⚠ 分层，⛔ 不是删）"
                   " · ⚠ 而「下一步」「已知会烂」这两节是**允许的**（⚠ 它们标题里带日期也允许）"
                   % (len(others), others[0][:44]))
    for k in NEED:
        if k not in text:
            bad.append("⚠ 缺锚点小节 `%s` ⇒ ⚠ 那是**断路**，⛔ 不是「通过」" % k)
    ctl = [hex(b) for b in _disk_bytes(text) if b < 0x20 and b not in (9, 10, 13)]
    if ctl:
        bad.append("⛔ 含控制字节 %s（⚠ 今夜我因 heredoc 把 0x07 写进了这个文件）" % ctl[:5])
    return bad


def _report(bad: list[str], src: str) -> int:
    if not bad:
        print("  ⭐ 四条检查全过 ✓")
        return 0
    print("  ⛔⛔ 拒绝（%d 条）：" % len(bad))
    for b in bad:
        print("     · " + b)
    REJECT.mkdir(parents=True, exist_ok=True)
    dst = REJECT / (pathlib.Path(src).stem + ".rejected.md")
    try:
        shutil.copy2(src, dst)
        print("  ⚠ 已留痕：%s" % dst.relative_to(ROOT))
    except Exception as e:
        print("  ⚠ 留痕失败（%s）—— ⚠ 但**仍然拒绝**" % e)
    return 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("check", "commit", "selftest"))
    ap.add_argument("--from-file")
    a = ap.parse_args()

    if a.cmd == "selftest":
        # ⚠ 拿**已知坏样本**自证（准则 10）
        cases = [
            ("带日期的块", "## ⭐ 03:1x —— 我又追加了一块\n## ⏳ 下一步\nx\n## ⚠ 已知会烂\ny\n", True),
            ("超上界", "## ⏳ 下一步\nx\n## ⚠ 已知会烂\ny\n" + "z" * 5000, True),
            ("缺锚点", "## ⭐ 随便写\nx\n", True),
            ("控制字节", "## ⏳ 下一步\nx\x07y\n## ⚠ 已知会烂\ny\n", True),
            ("⭐ 干净样本", "## ⏳ 下一步\nx\n## ⚠ 已知会烂\ny\n", False),
        ]
        bad = 0
        for name, t, want in cases:
            got = bool(violations(t))
            ok = got == want
            bad += 0 if ok else 1
            print("     %s %-12s 期望红=%-5s 实测红=%-5s" % ("✅" if ok else "⛔", name, want, got))
        print("  ⭐ 自证：%d/%d" % (len(cases) - bad, len(cases)))
        return 1 if bad else 0

    if not a.from_file:
        print("  ⛔ 缺 --from-file"); return 2
    src = pathlib.Path(a.from_file)
    if not src.is_file():
        print("  ⛔ 草稿不存在：%s" % src); return 2
    text = src.read_text(encoding="utf-8", newline="")   # ⭐ 保留原行尾 ⇒ 量与写同一串字节
    bad = violations(text)
    rc = _report(bad, a.from_file)
    if rc or a.cmd == "check":
        return rc
    # ⭐ 原子替换（⚠ 顾问：`now-commit` 通过才 mv 覆盖）
    tmp = NOW.with_suffix(".md.tmp")
    tmp.write_bytes(_disk_bytes(text))     # ⭐ ⛔ 不用 write_text（那会按平台翻 \n→\r\n）
    os.replace(tmp, NOW)          # ⭐ 原子
    print("  ✅ 已原子替换 %s（%d 字节）" % (NOW.relative_to(ROOT), len(NOW.read_bytes())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
