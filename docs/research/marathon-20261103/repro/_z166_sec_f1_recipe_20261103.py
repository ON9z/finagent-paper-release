# -*- coding: utf-8 -*-
"""Z166 · 把 §2.2 的「同配方三 seed」从【按目录名】升级成【按字节实测】。

## 为什么
论文 L154 写「三个同配方 seed」。⚠「同配方」此前**没有一处**给出证据 ——
它是从语料目录名读出来的（准则 29：判据粒度不得粗于事实粒度）。
本件现读三臂各自的 `TRAIN_MANIFEST.json`，只认两样字节事实：
  · `corpus_sha256['tasks.jsonl']`（三臂全等 ⇒ 同一份语料）
  · `config.seed`（三臂互不相同 ⇒ 是三个 seed）
⇒ 断言成立才写；不成立 ⇒ 一个字不写（闸①）。

## 准则 32：量到的那一份 == 写下的那一份
句子里的 sha16 / seed / 三元组**全部来自同一个 `measure()` 的返回值**，
由它格式化进句子；⛔ 不另抄一份字面量。

## 落盘前的机械闸（`work-style-replace-window-vs-block-length` 的教训）
① 幂等：句子里已有的标记出现 ⇒ rc=0（在锚点闸之前）。
② 锚点：目标行以固定前缀开头，且**不含**新句标记。
③ 事实：measure() 的两条断言必须成立。
④ 写后：无 %s/%d 残留 · 新句恰好 1 处 · 孤立 LF 不变 · 增量 == 写入字节数。
"""
from __future__ import annotations
import datetime, io, json, os, pathlib, re, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
ARM = REPO / "logs" / "tmp" / "_mc4"

ANCHOR = "**⭐ F1 的收益跨 seed 逐位相同**"
MARK = "三臂 `TRAIN_MANIFEST` 的 `corpus_sha256['tasks.jsonl']` **全等**"
ARMS = [
    ("v6 seed19", ARM / "arms_v6_20261030" / "s20261019"),
    ("v6_r2 seed20", ARM / "arms_v6_r2_20261031" / "s20261020"),
    ("v6n3 seed21", ARM / "arms_v6_n3_20261101" / "s20261021"),
]
PLACEHOLDER = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def measure():
    out = []
    for tag, d in ARMS:
        m = json.loads((d / "TRAIN_MANIFEST.json").read_bytes().decode("utf-8"))
        out.append({"tag": tag, "seed": m["config"]["seed"],
                    "sha": m["corpus_sha256"]["tasks.jsonl"],
                    "corpus": m["corpus"].split("/")[-1].split("\\")[-1]})
    return out


def sentence(rows, now: str) -> str:
    shas = {r["sha"] for r in rows}
    seeds = [r["seed"] for r in rows]
    assert len(shas) == 1, "三臂语料 sha 不全等 ⇒ ⛔ 不许写「同配方」"
    assert len(set(seeds)) == 3, "三臂 seed 有重复 ⇒ ⛔ 不许写「三 seed」"
    assert len({r["corpus"] for r in rows}) == 1, "三臂语料目录名不同 ⇒ 先查清楚"
    return (
        " ⚠「同配方」⛔ 不是按目录名说的：%s，"
        "且三臂目录名同为 `%s`；`config.seed` 分别是 **%d / %d / %d**"
        "（逐臂现读 manifest，%s）。"
        % (MARK, rows[0]["corpus"], seeds[0], seeds[1], seeds[2], now)
    )


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    if any(MARK in ln for ln in lines):                                     # 闸①
        print("✅ 已存在该句 ⇒ 幂等退出"); return 0
    hit = [k for k, ln in enumerate(lines) if ln.startswith(ANCHOR)]         # 闸②
    if len(hit) != 1:
        print("⛔ 闸② 锚点行 %d 处 ≠ 1" % len(hit)); return 2
    k = hit[0]
    try:                                                                    # 闸③
        rows = measure()
        add = sentence(rows, now)
    except AssertionError as e:
        print("⛔ 闸③ %s ⇒ 一个字不写" % e); return 2
    lines[k] = lines[k] + add
    out = "\r\n".join(lines)
    if PLACEHOLDER.search(out):                                             # 闸④
        print("⛔ 闸④ 有 %s/%d 残留"); return 2
    if sum(1 for ln in lines if MARK in ln) != 1:
        print("⛔ 闸④ 新句不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸④ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(add.encode("utf-8")):
        print("⛔ 闸④ 增量 %d ≠ 写入字节 %d" % (len(b1) - len(b0), len(add.encode("utf-8"))))
        return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    after = path.read_bytes()
    print("→ 写入：%d → %d B（%+d）· 三臂 sha16 %s · seeds %s"
          % (len(b0), len(after), len(after) - len(b0), rows[0]["sha"][:16],
             [r["seed"] for r in rows]))
    return 0


if __name__ == "__main__":
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
