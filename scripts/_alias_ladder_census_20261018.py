# -*- coding: utf-8 -*-
"""别名阶梯三臂的**边际匹配普查** —— 零 GPU，只读 `alias_ladder_corpus/`。

口径唯一来源：`docs/alias-ladder-prereg-20261018.md` §3（11 行断言）。
⛔ 本件不改语料、不训练；任一断言不成立 ⇒ **rc=2，且该臂不许开训**。

它替顾问第 4 条回答一件事：**「行数对齐」不够** ⇒ 必须同时对齐
标签曝光 / 词曝光 / 句式曝光 / 工具曝光 / 参数合法性 / `search_news` 环境 / 实际 loss token / 步数。

用法（⚠ 训练 venv：要 7B tokenizer）：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
      scripts/_alias_ladder_census_20261018.py
退出码：0 = 全部断言成立；2 = 任一不成立（打印是哪一条）。
"""
from __future__ import annotations

import collections
import glob
import json
import os
import pathlib
import sys

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "evals"))
import mc4_qlora_train as T                                     # noqa: E402

L0 = REPO / "logs/tmp/_mc4/magnet_corpus_v2"
OUT = REPO / "logs/tmp/_mc4/alias_ladder_corpus"
# ⚠ 2026-10-21 18:5x：加 `L1p`（位置对照臂，语料 17:49 建、预注册 `docs/l1p-position-control-prereg-20261021.md`）。
#   理由：链的**前置闸**就是本件，而原先它只覆盖三臂 ⇒ L1p 会被**跳过检查直接开训**
#   （「闸绿」≠「被闸检查过」，准则 09）。改动只是**扩成员 + 把三处写死的臂名改成由 ARMS 生成**，
#   ⛔ 不改任何既有断言。
ARMS = ["L1", "L1p", "L2a", "L2b"]
SNAP7B_GLOB = r"D:\hf-cache\hub\models--Qwen--Qwen2.5-7B-Instruct\snapshots\*"

TPL = ["{W}行业有哪些股票？", "列出{W}行业的所有成分股。",
       "{W}板块有哪些A股？", "{W}行业里的股票帮我找一下。"]


def _phrasing(prompt_input: str) -> str:
    """按**句式模板**归类（用词槽替换后比字串，⛔ 不看位置）。"""
    for i, t in enumerate(TPL):
        pre, post = t.split("{W}")
        if prompt_input.startswith(pre) and prompt_input.endswith(post):
            return "P%d" % (i + 1)
    return "?"


def main() -> int:
    fails: list[str] = []
    n_chk = [0]

    def chk(cond, msg):
        n_chk[0] += 1
        if not cond:
            fails.append(msg)
        print("  %s %s" % ("✓" if cond else "⛔", msg))

    base = T.load_corpus(L0)
    cfg = T.CONFIGS["full"]
    print("[配置] full = %s" % {k: cfg[k] for k in sorted(cfg)})
    print("[底座] L0 rows=%d" % len(base))

    arms = {}
    man = {}
    for a in ARMS:
        rows = T.load_corpus(OUT / a)
        inj = [r for r in rows if str(r["id"]).startswith("al_")]
        keep = [r for r in rows if not str(r["id"]).startswith("al_")]
        arms[a] = (rows, inj, keep)
        man[a] = json.loads((OUT / a / "MANIFEST.json").read_text(encoding="utf-8"))

    # ① 行数（⭐ 预算对齐：删除同一组 80 行底座后再加 80 行注入 ⇒ 总行数仍 = 底座行数）
    drop = set(man["L1"]["dropped_base_rows"])
    print("\n[① 行数 · 预算对齐]")
    chk(all(set(man[a]["dropped_base_rows"]) == drop for a in ARMS),
        "%d 臂删除的底座行**同一组**（%d 行：%s … %s）" % (len(ARMS), len(drop), min(drop), max(drop)))
    for a in ARMS:
        chk(len(arms[a][0]) == len(base) and len(arms[a][1]) == 80,
            "%s 总行 %d = 底座 %d（删 %d + 注入 %d）"
            % (a, len(arms[a][0]), len(base), len(drop), len(arms[a][1])))
        chk(len(arms[a][2]) == len(base) - len(drop),
            "%s 保留底座 %d = 底座 %d − 删 %d"
            % (a, len(arms[a][2]), len(base), len(drop)))

    # ② 保留的底座行逐字节不变（题面 + 答案），且被删的正是 MANIFEST 里那 80 行
    print("\n[② 底座行逐字节不变]")
    bmap = {r["id"]: (r["prompt"], json.dumps(r["answer"], sort_keys=True, ensure_ascii=False))
            for r in base}
    for a in ARMS:
        same = all(bmap.get(r["id"]) == (r["prompt"],
                   json.dumps(r["answer"], sort_keys=True, ensure_ascii=False))
                   for r in arms[a][2])
        chk(same, "%s 的 %d 行保留底座与 L0 逐字节相同" % (a, len(arms[a][2])))
        chk(set(bmap) - drop == {r["id"] for r in arms[a][2]},
            "%s 缺的底座行**恰好**是 MANIFEST 里那 %d 行" % (a, len(drop)))

    # ③ 标签曝光 / ④ 词曝光 / ⑤ 句式曝光 / ⑥ 工具曝光 / ⑦ 参数键
    print("\n[③-⑦ 曝光]")
    for a in ARMS:
        inj = arms[a][1]
        lab = collections.Counter(r["answer"]["args"]["industry"] for r in inj)
        word = collections.Counter(r["id"].split("_")[2] for r in inj)
        phr = collections.Counter(_phrasing(r["prompt"].split("\n")[0]) for r in inj)
        tools = collections.Counter(r["answer"]["tool"] for r in inj)
        keyset = {tuple(sorted(r["answer"].get("args", {}))) for r in inj}
        print("  %-4s 标签 %s" % (a, dict(sorted(lab.items()))))
        print("       注入词序号 %s" % dict(sorted(word.items())))
        print("       句式 %s · 工具 %s · 参数键 %s"
              % (dict(sorted(phr.items())), dict(tools), keyset))
        n = len(inj)
        # ⚠ 2026-10-21 18:5x：这三条原来把 `n // len(x)` 当作「各多少」打进消息里 —— 那是**假设均匀之后
        #   算出来的数**，一旦不均匀它就在**报警的同时报出一个假的均分**（负控实测打出「3 个标签各 26」，
        #   真值是 40/39/1）。已改成**原样打印实际的计数值**。
        chk(sum(lab.values()) == n and len(set(lab.values())) == 1,
            "%s 标签曝光均匀（%d 个标签，实际计数 %s）"
            % (a, len(lab), dict(sorted(lab.items()))))
        chk(len(set(word.values())) == 1 and sum(word.values()) == n,
            "%s 每个注入词等量（%d 个词，实际计数 %s）"
            % (a, len(word), dict(sorted(word.items()))))
        chk(len(set(phr.values())) == 1 and sum(phr.values()) == n,
            "%s 四种句式等量（%d 种，实际计数 %s）"
            % (a, len(phr), dict(sorted(phr.items()))))
        chk(set(tools) == {"get_industry_stocks"}, "%s 注入行只用 get_industry_stocks" % a)
        chk(keyset == {("industry",)}, "%s 注入行只带 industry 键" % a)

    # ③b 跨臂：标签计数多重集相等；L1 与 L2a 标签名**完全相同**
    print("\n[③b 跨臂标签对齐]")
    lab = {a: collections.Counter(r["answer"]["args"]["industry"] for r in arms[a][1]) for a in ARMS}
    chk(lab["L1"] == lab["L2a"], "L1 与 L2a 的标签名+计数完全相同 %s" % dict(lab["L1"]))
    chk(sorted(lab["L1"].values()) == sorted(lab["L2b"].values()),
        "L1 与 L2b 的计数多重集相同 %s vs %s" % (sorted(lab["L1"].values()), sorted(lab["L2b"].values())))
    chk(not (set(lab["L2a"]) & set(lab["L2b"])), "L2a 与 L2b 的标签**不相交**")

    # ⑧ 工具总量：query_iwencai_stocks 行数三臂相等（= 底座原值）
    print("\n[⑧ 工具总量]")
    def _tool(r):
        a = r["answer"]
        return a.get("tool", "-") if isinstance(a, dict) else "-"

    kept_tools = collections.Counter(_tool(r) for r in base if r["id"] not in drop)
    for a in ARMS:
        tot = collections.Counter(_tool(r) for r in arms[a][0])
        chk(tot["query_iwencai_stocks"] == kept_tools["query_iwencai_stocks"],
            "%s 的 query_iwencai_stocks 行数 = %d（= 保留底座原值）"
            % (a, kept_tools["query_iwencai_stocks"]))
        chk(tot["get_industry_stocks"] == kept_tools["get_industry_stocks"] + 80,
            "%s 的 get_industry_stocks = %d = 保留底座 + 80"
            % (a, kept_tools["get_industry_stocks"] + 80))

    # ⑨ loss token
    print("\n[⑨ loss token]")
    from transformers import AutoTokenizer                    # noqa: E402
    snaps = [d for d in glob.glob(SNAP7B_GLOB) if os.path.isfile(os.path.join(d, "config.json"))]
    if not snaps:
        fails.append("找不到 7B snapshot ⇒ token 量不出来")
        print("  ⛔ 找不到 7B snapshot：%s" % SNAP7B_GLOB)
        tok = None
    else:
        tok = AutoTokenizer.from_pretrained(sorted(snaps)[-1])

    def loss_tokens(rows):
        out = 0
        for r in rows:
            _, labels = T.encode(tok, r, cfg["seq"])
            out += sum(1 for x in labels if x != -100)
        return out

    if tok is not None:
        lt = {"L0": loss_tokens(base)}
        for a in ARMS:
            lt[a] = loss_tokens(arms[a][0])
        # ⚠ 这一行原来把臂名写死成 L1/L2a/L2b ⇒ 加了 L1p 之后它会**静默不打印** L1p 的 token 数
        #   （而下面两行照样检查它）。已改成由 ARMS 生成。
        print("  loss_tok " + "  ".join("%s=%d" % (k, lt[k]) for k in ["L0"] + ARMS))
        for a in ARMS:
            d = abs(lt[a] - lt["L0"]) / lt["L0"]
            print("  Δ(%s vs L0) = %+.4f%%" % (a, 100 * (lt[a] - lt["L0"]) / lt["L0"]))
            chk(d <= 0.005, "%s 的 loss token 差 ≤ 0.5%%（实测 %.4f%%）" % (a, 100 * d))
        steps = {"L0": (len(base) * cfg["epochs"]) // cfg["grad_accum"]}
        for a in ARMS:
            steps[a] = (len(arms[a][0]) * cfg["epochs"]) // cfg["grad_accum"]
        print("  steps: %s" % steps)
        chk(len(set(steps.values())) == 1, "%d 臂步数全都相等 = %d" % (len(ARMS), steps["L0"]))

    print("\n[结论] %d 条断言 · 不成立 %d 条" % (n_chk[0], len(fails)))
    if fails:
        for f in fails:
            print("  ⛔ %s" % f)
        print("⇒ ⛔ 不许开训")
        return 2
    print("⇒ ✓ %d 臂（%s）可开训（口径见 `docs/alias-ladder-prereg-20261018.md`）"
          % (len(ARMS), " / ".join(ARMS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
