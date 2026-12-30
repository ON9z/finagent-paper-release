# -*- coding: utf-8 -*-
"""Z166 负控：拿已知坏样本喂 `_z166_sec_f1_recipe_20261103.py`，证明闸真的会红。

F1 正控（三 sha 全等 / 三 seed 不同）⇒ rc=0 且新句 1 处
F2 两臂同 seed                              ⇒ 红（闸③）且**一个字节不写**
F3 两臂语料 sha 不同                        ⇒ 红（闸③）且一个字节不写
F4 同一份稿子跑两遍                          ⇒ 第二遍 rc=0、增量 0（幂等）
F5 锚点行被改成两处                          ⇒ 红（闸②）
"""
from __future__ import annotations
import importlib.util, json, pathlib, shutil, sys, tempfile

SRC = pathlib.Path(__file__).with_name("_z166_sec_f1_recipe_20261103.py")
ZHENG = ("**⭐ F1 的收益跨 seed 逐位相同** 正文一句。\r\n"
         + "".join("&#8203;\r\n" for _ in range(3)))


def load():
    spec = importlib.util.spec_from_file_location("z166", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)                                   # noqa: S102（__main__ 保护下不写盘）
    return m


def build(seeds, shas):
    d = pathlib.Path(tempfile.mkdtemp(prefix="z166fx_"))
    arms = []
    for i, (sd, sh) in enumerate(zip(seeds, shas)):
        ad = d / ("arm%d" % i); ad.mkdir()
        man = {"config": {"seed": sd},
               "corpus": "C:/x/magnet_corpus_v6_distract_20261030",
               "corpus_sha256": {"tasks.jsonl": sh}}
        (ad / "TRAIN_MANIFEST.json").write_bytes(json.dumps(man).encode("utf-8"))
        arms.append(("arm%d" % i, ad))
    return d, arms


def case(tag, seeds, shas, paper_body=ZHENG, second_run=False):
    m = load()
    d, arms = build(seeds, shas)
    m.ARMS = arms
    p = d / "paper.md"; p.write_bytes(paper_body.encode("utf-8"))
    m.PAPER = p
    rc1 = m.run(p, "2026-11-03 17:20")
    b1 = p.read_bytes()
    rc2 = m.run(p, "2026-11-03 17:21") if second_run else None
    b2 = p.read_bytes()
    shutil.rmtree(d, ignore_errors=True)
    return rc1, b1, rc2, b2


def main() -> int:
    bad = 0
    A = "ee44603e9304" + "0" * 52
    B = "11" * 32
    C = "22" * 32

    rc, b, _, _ = case("F1", [20261019, 20261020, 20261021], [A, A, A])
    if rc != 0: print("⛔ F1 正控 rc=%d ≠ 0" % rc); bad += 1
    s = b.decode("utf-8")
    if s.count("corpus_sha256['tasks.jsonl']` **全等**") != 1:
        print("⛔ F1 新句不是恰好 1 处"); bad += 1
    if "%s" in s or "2026-11-03 17:20" not in s:
        print("⛔ F1 时间戳/占位符不对"); bad += 1

    rc, b, _, _ = case("F2", [20261019, 20261019, 20261021], [A, A, A])
    if rc != 2: print("⛔ F2 两臂同 seed rc=%d ≠ 2 ⇒ 闸③ 失明" % rc); bad += 1
    if len(b) != len(ZHENG.encode("utf-8")): print("⛔ F2 居然写了字节"); bad += 1

    rc, b, _, _ = case("F3", [1, 2, 3], [A, B, C])
    if rc != 2: print("⛔ F3 语料 sha 不同 rc=%d ≠ 2 ⇒ 闸③ 失明" % rc); bad += 1
    if len(b) != len(ZHENG.encode("utf-8")): print("⛔ F3 居然写了字节"); bad += 1

    rc1, b1, rc2, b2 = case("F4", [1, 2, 3], [A, A, A], second_run=True)
    if rc1 != 0 or rc2 != 0: print("⛔ F4 两次 rc=%s/%s" % (rc1, rc2)); bad += 1
    if len(b1) != len(b2): print("⛔ F4 第二遍改了字节（非幂等）"); bad += 1

    rc, b, _, _ = case("F5", [1, 2, 3], [A, A, A], paper_body=ZHENG + ZHENG)
    if rc != 2: print("⛔ F5 锚点两处 rc=%d ≠ 2 ⇒ 闸② 失明" % rc); bad += 1
    if len(b) != len((ZHENG + ZHENG).encode("utf-8")): print("⛔ F5 居然写了字节"); bad += 1

    print("\n%s %d 项不符" % ("✅ 全绿" if bad == 0 else "⛔", bad))
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
