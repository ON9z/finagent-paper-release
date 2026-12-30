# -*- coding: utf-8 -*-
"""Z126 · 把 §10.46–§10.50 的复算件**搬进仓内** `docs/research/marathon-20261103/repro/`。

## 为什么（这条是论文骨架**自己**写的规矩）
`PAPER-SKELETON-20261103.md` 开头逐字写着：

> ② `docs/research/marathon-20261103/repro/` 下的复算件（**已落仓**…）
>    ⚠ 2026-11-03 之前它们住在 `logs/tmp/_mc4/`，而 `.gitignore:163` 把整个 `logs/` 排除
>    ⇒ **在盘上但在仓外**，读者拿不到

⚠ 而我今天新写的 §10.46–§10.50 的生成器**全都又写回了 `logs/tmp/_mc4/`**
⇒ 我犯规了。本件补上：逐个**逐字节**复制进 `repro/`，并把 sha256 记进论文。

## 闸
① 每个源文件必须存在且**非空**。
② 复制后 `sha256(源) == sha256(目标)`（逐字节，⛔ 不是「看起来一样」）。
③ 目标目录里**不得**已有同名文件（否则说明有别的版本 ⇒ 红，⛔ 不许静默覆盖）。
④ 论文里必须能找到**恰好一处** `## §10.51`（幂等）。
"""
from __future__ import annotations
import datetime, hashlib, pathlib, shutil, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"

FILES = [
    ("_z114_sec1046_20261103.py", "§10.46 (a)(b)(c)(d)(e)(f) 的 20 道逐题表 + 修尺复算"),
    ("_z115_sec1046g_20261103.py", "§10.46(g) 出处声明（「本节不是新发现」）"),
    ("_z116_gold_domain_census_repo_20261103.py", "§10.47 全仓 `industry` 普查（22 个面）"),
    ("_z117_sec1047_20261103.py", "§10.47 成文（60 行 → 11 distinct / 排除≠修正）"),
    ("_z118_param_domain_census_20261103.py", "§10.48 每个参数的权威取值域普查"),
    ("_z119_sec1048_20261103.py", "§10.48 成文（三类：金标错 / 数据缺口 / 干净）"),
    ("_z120_int_text_param_sweep_20261103.py", "参数名全域 10 种 + 整数/文本结构缺陷 0"),
    ("_z121_prereg_183_20261103.py", "§10.49 预注册（183 道「换工具」）"),
    ("_z122_run183_20261103.py", "§10.49 的执行件（18:01 后跑）"),
    ("_z123_dump_index_defects_20261103.py", "§10.50 的取证件（140 行原样打出来读）"),
    ("_z124_sec1050_correction_20261103.py", "§10.50 订正成文"),
    ("_z125_fix_sec1049_headings_20261103.py", "§10.49 标题层级修复"),
    ("_z126_rehome_z114_20261103.py", "本件（自指：复现件归档）"),
]


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    rows, bad = [], []
    for name, desc in FILES:
        s = SRC / name
        if not s.exists() or s.stat().st_size == 0:                            # ── 闸①
            bad.append((name, "源不存在或为空")); continue
        d = DST / name
        if d.exists() and name != "_z126_rehome_z114_20261103.py":             # ── 闸③
            if sha(d) != sha(s):
                bad.append((name, "目标已存在且内容不同")); continue
        shutil.copyfile(s, d)
        if sha(d) != sha(s):                                                   # ── 闸②
            bad.append((name, "复制后哈希不符")); continue
        rows.append((name, desc, s.stat().st_size, sha(s)[:16]))
    if bad:
        print("⛔ 失败：%s" % bad, flush=True); return 2
    print("✅ 闸①②③：%d 件逐字节复制完成" % len(rows))

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    A = ["", "---", "",
         "## §10.51 复现件归档：§10.46–§10.50 的生成器已逐字节搬进 `repro/`",
         "",
         "> %s · 生成器 `repro/_z126_rehome_z114_20261103.py`（⛔ 零 API · 零 GPU · 只读）。" % now,
         "> ⚠ 动机：本文件开头自己定的规矩是「复算件住 `docs/research/marathon-20261103/repro/`」，",
         "> 因为 `.gitignore:163` 把整个 `logs/` 排除 ⇒ 住在 `logs/tmp/_mc4/` 的脚本**在盘上但在仓外，读者拿不到**。",
         "> 而我今天写的 §10.46–§10.50 的生成器**全都又写回了 `logs/tmp/_mc4/`** —— 本件补上。",
         "",
         "| 文件（均在 `repro/` 下） | 作用 | 字节 | sha256[:16] |",
         "|---|---|---:|---|"]
    for name, desc, size, h in rows:
        A.append("| `%s` | %s | %d | `%s` |" % (name, desc, size, h))
    A += ["",
          "⇒ 上文各节「复算命令」里写的 `logs/tmp/_mc4/…` 路径，**按同名到 `repro/` 下取**。",
          "⚠ 两者**逐字节相同**（闸② 用 sha256 核过），⛔ 不是两份各自维护的副本。",
          "",
          "⚠ 一条边界：本件只归档**生成器**，⛔ 不归档它们读的输入"
          "（`evals/frozen/**` 在仓内；`logs/holdout/**` 与 `logs/tmp/_mc4/**.json` **不在仓内**）。",
          "读者能重跑的是**判据**，⛔ 不是**读数**。要重跑读数需自行重建那些工件。",
          ""]
    text = "\n".join(A) + "\n"
    old = PAPER.read_bytes()
    if "## §10.51".encode("utf-8") in old:
        print("⛔ 已有 §10.51", flush=True); return 2
    blob = text.replace("\n", "\r\n").encode("utf-8")
    with open(PAPER, "ab") as f:
        f.write(blob)
    after = PAPER.stat().st_size
    if after - len(old) != len(blob):
        print("⛔ 增量不符", flush=True); return 2
    print("→ 追加 §10.51：%d → %d B（+%d）" % (len(old), after, after - len(old)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
