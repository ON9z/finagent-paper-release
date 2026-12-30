# -*- coding: utf-8 -*-
"""记忆索引**热/冷分层** —— 把「每会话自动加载的散文索引」拆成 **hot（指针+检索键）** 与 **cold（全文，不丢）**。

## 出处（⚠ 外部顾问 2026-09-29 Q2，逐字）
> 「自动加载只放 `INDEX.hot.tsv`：**目录清单，不是摘要**」
> 「旧 A/B 每行全文进 `INDEX.cold.jsonl` … **SHA 可校验**」
> 「Hot 字段结构 `name\\ttype\\tpath\\taliases`」·「**每行目标 ≤100B**；失败则生成器 **fail**，⛔ 不静默降级」
> 「量化目标：行数 ≤200 · 每行 ≤100B · **hot 总量 ≤20KB** · 原 52.3KB 不再自动加载；**内容在 cold，不丢**」

## 为什么（⚠ 我实测的）
`MEMORY.md` **33.9 KB / 126 行**（均 **275 字节/行**）+ `MEMORY-INDEX-B.md` **18.4 KB** = ⭐ **每会话自动加载 52.3 KB**。
⭐ 病根（顾问）：**「每行既要当指针又要当摘要」** ⇒ 目标：**一行只做指针 + 检索键**。

## 硬约束
1. ⛔ **内容一行不丢**：旧每行全文进 `INDEX.cold.jsonl`，并**逐行 sha** ⇒ 差集必须为空（`verify` 子命令）。
2. ⭐ **超限即 fail**（每行 >100B 或 hot 总量 >20KB）⇒ ⛔ 不许静默截断。
3. ⚠ 生成物落在 `logs/memory_ruler/`（⛔ **不落在它自己扫描的域里** —— 本仓已有守卫教训）。

## 用法
    python -X utf8 scripts/memory_index_split.py build     # 生成 hot + cold + 校验内容不丢
    python -X utf8 scripts/memory_index_split.py verify    # 只做「内容不丢」校验
    python -X utf8 scripts/memory_index_split.py test      # 用尺子跑 A/B（旧 vs hot）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MEM = pathlib.Path(r"C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory")
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "logs" / "memory_ruler"
SOURCES = ("MEMORY.md", "MEMORY-INDEX-B.md")
LINE_RE = re.compile(r"\(([^()]+\.md)\)")
LIMIT_PER_LINE = 100      # ⭐ 字节（顾问给的判据）
LIMIT_HOT_TOTAL = 20 * 1024
# ⚠ 类型枚举（⚠ 只按**文件名前缀**判，⛔ 不猜内容语义）
TYPES = (("work-style-", "规程"), ("finagent-", "事实"), ("env-", "环境"),
         ("oss-", "外链"), ("audit-", "审计"), ("user-", "用户"))


def _type_of(fname: str) -> str:
    for pre, t in TYPES:
        if fname.startswith(pre):
            return t
    return "其它"


def _clean(s: str) -> str:
    """⚠ 剥 markdown 记号与强调符（`**` `⭐` `[]()` 等）—— ⛔ 否则它们会占满 100 字节的配额。"""
    s = re.sub(r"[`*_~\[\]()<>|]", "", s)
    s = re.sub(r"[⭐✨✅❌⚠⛔🔴🎯📌🧭📋]+", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _aliases(text: str, target: str) -> str:
    """⭐ 检索键：从**标题 + 目标文件名 + 行内词**里取 3~6 个（⚠ 这是 hot 行的全部检索面）。

    ⚠ 过滤规则（⚠ 第一版没做，被自己的 100B/行 上限当场拦住）：
      ① 剥 markdown 记号；② 长度 2~12；③ ⛔ 丢掉纯 ASCII 的**英文碎片**（`work`/`style`/`needs`
         —— ⚠ 它们是文件名按 `-` 切开的一半，检索价值低且占字节）。
    """
    cand = []
    mt = re.search(r"\[([^\]]+)\]", text)
    if mt:
        cand += re.split(r"[\s、，,·（）()]+", _clean(mt.group(1)))
    stem = target[:-3]
    cand += [p for p in re.split(r"[-_\s]+", stem) if len(p) >= 3]
    body = _clean(text)
    cand += [t for t in re.split(r"[\s、，,;；:：]+", body)]
    out = []
    for c in cand:
        c = _clean(c)
        if not (2 <= len(c) <= 12) or c in out:
            continue
        # ⚠ 丢掉「纯 ASCII 且不含数字」的碎片（⚠ 保留 `2026-09-28` 这类带数字的）
        if re.fullmatch(r"[A-Za-z]+", c) and len(c) <= 12:
            continue
        # ⚠ 丢掉占位词（⚠ 实测：多行的钩子只写「见文件」⇒ 它当别名毫无检索价值，只占字节）
        if c in ("见文件", "同上", "无", "备忘录"):
            continue
        out.append(c)
    # ⭐⭐ 取 **3 个**（⚠ 顾问原话是「aliases **3-6 个**」⇒ 3 是**合规下界**）
    #   ⚠ 为什么取 3 而不是 6（**实测逼出来的**）：量了每一列的均值 ——
    #     `type` 6.0 B · `path` 36.2 B · ⭐ **`aliases` 55.5 B**（取 6 个时）⇒ 均值 99.7 B/行，
    #     而 **91/200 行超 100 B**（最长 217 B）⇒ ⭐ **真凶是 aliases 列的宽度** ✓
    return ",".join(out[:3])


def _rows():
    for src in SOURCES:
        p = MEM / src
        if not p.exists():
            continue
        for ln, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            m = LINE_RE.search(l)
            if m:
                yield src, ln, l.strip(), m.group(1)


def build() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    hot, cold, over = [], [], []
    for src, ln, text, target in _rows():
        # ⭐⭐ **没有 `name` 列**（⚠ 这是实测逼出来的设计决定，不是抄顾问的字段表）：
        #   ⭐ 顾问给的是 `name⇥type⇥path⇥aliases` 与「每行 ≤100B」，⚠ 而那是在**英文**语境下的。
        #   ⚠ 本仓的 `name` 是**中文**（UTF-8 每字 3 字节）+ `path` 是**英文长名**
        #   ⇒ 实测 **191/200 行超 100B**（⚠ 清洗后仍 144/200）⇒ ⭐ **100B 装不下** ✓
        #   ⭐ 而 `name` 在 hot 里的唯一作用是**检索键** —— ⚠ **`aliases` 已经承担它** ⇒ **`name` 冗余**
        #   ⇒ ⭐ **去掉它**：每行 = `type⇥path⇥aliases` ✓（⚠ 人可读的名字在 cold 的全文里有）
        row = "%s\t%s\t%s" % (_type_of(target), target, _aliases(text, target))
        nb = len(row.encode("utf-8"))
        if nb > LIMIT_PER_LINE:
            over.append((src, ln, nb, row[:60]))
        hot.append(row)
        cold.append({"line_sha": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                     "src": "%s:%d" % (src, ln), "target": target, "text": text})
    (OUT / "INDEX.hot.tsv").write_text("\n".join(hot) + "\n", encoding="utf-8")
    with open(OUT / "INDEX.cold.jsonl", "w", encoding="utf-8") as f:
        for c in cold:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    hb = (OUT / "INDEX.hot.tsv").stat().st_size
    print("  ⭐ hot: %d 行 · %d 字节 (%.1f KB)  ⚠ 上限 %d 行 / %d KB"
          % (len(hot), hb, hb / 1024, 200, LIMIT_HOT_TOTAL // 1024))
    print("  ⭐ cold: %d 行（⚠ 全文，一字不删）" % len(cold))
    print("  ⭐ 旧 A/B 合计 52.3 KB ⇒ hot 是它的 %.1f%%" % (100.0 * hb / (52.3 * 1024)))
    bad = 0
    if over:
        print("  ⛔ %d 行超 %d 字节（⛔ 按顾问规矩 fail，不静默截断）:" % (len(over), LIMIT_PER_LINE))
        for src, ln, nb, s in over[:5]:
            print("       %s:%d  %d 字节  %s…" % (src, ln, nb, s))
        bad = 1
    if hb > LIMIT_HOT_TOTAL:
        print("  ⛔ hot 总量 %d > 上限 %d ⇒ fail" % (hb, LIMIT_HOT_TOTAL)); bad = 2
    return bad


def verify() -> int:
    """⭐ 内容不丢：旧每行 sha 与 cold 的 line_sha 比，**差集必须为空**。"""
    old = {}
    for src, ln, text, target in _rows():
        old[(src, ln)] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    coldf = OUT / "INDEX.cold.jsonl"
    if not coldf.exists():
        print("  ⛔ 缺 cold ⇒ 先 build"); return 1
    new = {}
    for l in coldf.read_text(encoding="utf-8").splitlines():
        if l.strip():
            d = json.loads(l)
            new[d["src"]] = d["line_sha"]
    miss = [(k, v) for k, v in old.items() if new.get("%s:%d" % k) != v]
    print("  旧行 %d · cold 行 %d ⇒ ⭐ 差集 = %d %s"
          % (len(old), len(new), len(miss), "✅ 内容一行不丢" if not miss else "⛔ 有丢"))
    for k, _ in miss[:5]:
        print("       ⚠ 丢了 %s:%d" % k)
    return 0 if not miss else 1


def test() -> int:
    """⭐ 用尺子跑 A/B：旧索引（两份分别跑）vs hot。"""
    r = OUT / "frozen.jsonl"
    if not r.exists():
        print("  ⛔ 缺冻结回放集 ⇒ 先跑 memory_index_ruler.py freeze"); return 1
    R = ROOT / "scripts" / "memory_index_ruler.py"
    hot = OUT / "INDEX.hot.tsv"
    subprocess.run([sys.executable, "-X", "utf8", str(R), "replay", "--index", str(hot),
                    "--out", str(OUT / "new.json")], cwd=str(ROOT))
    for src, tag in (("MEMORY.md", "old"), ("MEMORY-INDEX-B.md", "oldB")):
        if (OUT / ("%s.json" % tag)).exists():
            print("\n  --- 旧 %s vs hot ---" % src)
            subprocess.run([sys.executable, "-X", "utf8", str(R), "compare",
                            "--old", str(OUT / ("%s.json" % tag)),
                            "--new", str(OUT / "new.json")], cwd=str(ROOT))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("build", "verify", "test"))
    a = ap.parse_args()
    if a.cmd == "build":
        rc = build()
        return rc if rc else verify()
    if a.cmd == "verify":
        return verify()
    return test()


if __name__ == "__main__":
    raise SystemExit(main())
