# -*- coding: utf-8 -*-
"""**闸 B（v3/v5 训练清单）** —— PREREG §36.7 / §36.8 那七条的确定性实现。

⭐ 为什么要有它（准则：数值与闸门判定必须由确定性工具执行）：
  §36.8 把三个语料 sha **预先算好并写死**了（用训练器自己的哈希函数，先在 v2 三份件上
  复算 3/3 与 744 清单相同才敢当预测）。但那三条一直是**我人读 `TRAIN_MANIFEST.json` 比对**——
  人读 == 没有闸。本脚本把它变成 rc。

⚠ 口径（§36.8 记过的实现事实）：
  清单里的 sha 是 `read_text()` **归一后文本**的哈希（v2 件是 CRLF），⛔ 不是盘上字节。
  ⇒ 本脚本**不自己算任何哈希**（准则 32：量到的那份 == 写下的那份 —— 那就让生产者算，
  这里只做**常量比对**）。因此「两份件同错」这个盲区在这里**不存在但也不被覆盖**：
  它比的是「训练器吃进去的是什么」vs「预注册说它该吃到什么」。

判据（任一红 ⇒ rc=2，⛔ 不许打印「可以判了」）：
  M1 `corpus_sha256` 存在，且含三份件（缺 ⇒ §36.7 判「语料到底换没换」不了）
  M2 `tasks.jsonl` != **v2** 的 sha（相等 ⇒ **处理臂无处理**，判决无意义）
  M3 `y_hard.jsonl` == `84c5d630…`（标签**没动**）
  M4 `train_prompts.jsonl` == `7bb34f99…`
  M5 `n_train` == 1212
  M6 `total_opt_steps` == 227
  M7 `adapter_bytes` > 0
  （`resumed` / `seed` / `config_name` 只**打印**，不设判据 —— 它们不是本轮的前置条件）

用法:
    python -X utf8 scripts/_gate_b_manifest_20261027.py --selftest
    python -X utf8 scripts/_gate_b_manifest_20261027.py \
        --manifest logs/tmp/_mc4/arms_v3_20261026/s20261019/TRAIN_MANIFEST.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

EXPECT_TASKS_V3 = "a7ba1b3d90652756542cfca41203d505871b59114b0159fa676edeebf551dfb5"
V2_TASKS = "2c612c945600572dc1b3db1e2a43667191d4252541cdc5e06becfbf0a458e5f4"
EXPECT_Y_HARD = "84c5d630e3c3f0b078d91323312fcb8c195d1be4fe9c8938688b7dbb602d89fc"
EXPECT_TRAIN_PROMPTS = "7bb34f99c84ed25a3c67e3365e842c52d142d10e3c4d6830c2e26bf9ae0a0fee"
EXPECT_N_TRAIN = 1212
EXPECT_STEPS = 227

# ⭐ v5（`--mode v5`）—— ⚠⚠ **这三条不是「预测它该是什么」，是「锁住它现在是什么」**。
#   2026-10-27 03:2x 用训练器自己的哈希函数（`mc4_qlora_train.py:_sha` + `read_text()`）当场算出，
#   同一口径在 v2/v3 上逐字复现了已登记的常量（第 4 次自证）⇒ 口径可信。
#   ⚠ 它挡的是「v5 训练前语料被**重新生成/改动**」⇒ 那时闸红是对的，⛔ 不是误杀。
#   ⛔⛔ 关键事实（差点让我把 v5 亲手停掉）：v5 的 **`y_hard` ≠ v2/v3 的 84c5d630…**，是**设计如此**
#     —— `_gen_corpus_v5_axes_20261026.py` 文件头写着「按 107 道 K 层亏损题四轴分解重造语料」
#     （`SRC` = v3），金标必须能从 DB / 工具 schema 导出 ⇒ **标签必然变**。
#     我第一版在 v5 模式下照抄了 v3 的 M3 ⇒ v5 一启动就会 die。
EXPECT_TASKS_V5 = "68752dfbed4ee20070afa68b79d5fbf0f2c5aa687bf842f739fcbecab1d81e19"
EXPECT_Y_HARD_V5 = "ecc64b1e81cdc700cf50722c38f6705c60d572f8925b63f556d60f6cbf9fb321"
EXPECT_TRAIN_PROMPTS_V5 = "478879c8adc1376b058d27e76e9883841405735d7593a3b5a78ecfee4a091983"


def check(mf: dict, mode: str = "v3") -> tuple[list[str], list[str]]:
    """七条。返回 (fails, notes)。抽成纯函数是为了能喂已知坏样本（准则 10）。

    `mode="v3"`（默认）：三条 sha 与**预注册常量**逐字比对（§36.8）。
    `mode="v5"`：三条 sha 与 `EXPECT_*_V5` 逐字比对 —— ⚠ 那是**语料锁**（锁住 2026-10-27 03:2x
      盘上那一份），⛔ 不是「预测它该是什么」。⚠ v5 的 `y_hard` **与 v2/v3 不同是设计如此**。
    """
    fails: list[str] = []
    notes: list[str] = []

    # M1
    cs = mf.get("corpus_sha256")
    if not isinstance(cs, dict):
        fails.append("M1 corpus_sha256=%r（不是字典；§36.7 的「语料到底换没换」判不了）" % (cs,))
        cs = {}
    else:
        miss = [k for k in ("tasks.jsonl", "y_hard.jsonl", "train_prompts.jsonl") if k not in cs]
        if miss:
            fails.append("M1 corpus_sha256 缺键 %r（有 %r）" % (miss, sorted(cs)))

    # M2 —— 这一条是「处理臂**有**处理」的正向要求，⛔ 反了就是恒真
    got_tasks = cs.get("tasks.jsonl")
    if got_tasks is not None:
        if mode == "v5":
            # ⚠ 先给「吃错成 v2/v3」一个**自己的**措辞（否则只是「≠ 锁」一句，读不出病因）
            if got_tasks == V2_TASKS:
                fails.append("M2 tasks.jsonl == v2 语料 ⇒ **处理臂无处理**")
            elif got_tasks == EXPECT_TASKS_V3:
                fails.append("M2 tasks.jsonl == v3 语料 ⇒ **v5 的处理没生效**（语料锁是 %s…）"
                             % EXPECT_TASKS_V5[:12])
            elif got_tasks != EXPECT_TASKS_V5:
                fails.append("M2 tasks.jsonl=%s… ≠ 语料锁 %s…（v5 语料被重新生成/改动过）"
                             % (str(got_tasks)[:12], EXPECT_TASKS_V5[:12]))
            else:
                notes.append("M2 tasks.jsonl == 语料锁 %s…（≠ v2 %s… · ≠ v3 %s…）✓"
                             % (EXPECT_TASKS_V5[:12], V2_TASKS[:12], EXPECT_TASKS_V3[:12]))
        elif got_tasks == V2_TASKS:
            fails.append("M2 tasks.jsonl == v2 语料 ⇒ **处理臂无处理**，判决无意义")
        elif got_tasks != EXPECT_TASKS_V3:
            fails.append("M2 tasks.jsonl=%s… ≠ 预测 %s…（且 ≠ v2）⇒ 语料不是预注册那一份"
                         % (str(got_tasks)[:12], EXPECT_TASKS_V3[:12]))
        else:
            notes.append("M2 tasks.jsonl == 预测 %s…（≠ v2）✓" % EXPECT_TASKS_V3[:12])

    # M3 / M4
    got_y = cs.get("y_hard.jsonl")
    want_y = EXPECT_Y_HARD_V5 if mode == "v5" else EXPECT_Y_HARD
    if got_y is not None and got_y != want_y:
        extra = ""
        if mode == "v5" and got_y == EXPECT_Y_HARD:
            extra = "（== v2/v3 的标签 ⇒ v5 的语料重建没生效）"
        fails.append("M3 y_hard.jsonl=%s… ≠ %s…（标签被动了）%s"
                     % (str(got_y)[:12], want_y[:12], extra))
    got_p = cs.get("train_prompts.jsonl")
    want_p = EXPECT_TRAIN_PROMPTS_V5 if mode == "v5" else EXPECT_TRAIN_PROMPTS
    if got_p is not None and got_p != want_p:
        fails.append("M4 train_prompts.jsonl=%s… ≠ %s…" % (str(got_p)[:12], want_p[:12]))

    # M5 / M6
    if mf.get("n_train") != EXPECT_N_TRAIN:
        fails.append("M5 n_train=%r ≠ %d" % (mf.get("n_train"), EXPECT_N_TRAIN))
    if mf.get("total_opt_steps") != EXPECT_STEPS:
        fails.append("M6 total_opt_steps=%r ≠ %d" % (mf.get("total_opt_steps"), EXPECT_STEPS))

    # M7
    ab = mf.get("adapter_bytes")
    if not isinstance(ab, int) or ab <= 0:
        fails.append("M7 adapter_bytes=%r（不是正整数 ⇒ 没有 adapter）" % (ab,))

    notes.append("（只打印，不判）resumed=%r seed=%r config_name=%r"
                 % (mf.get("resumed"), mf.get("seed"), mf.get("config_name")))
    return fails, notes


def _good() -> dict:
    return {
        "corpus": "logs/tmp/_mc4/magnet_corpus_v3_contract_20261026",
        "corpus_sha256": {"tasks.jsonl": EXPECT_TASKS_V3,
                          "y_hard.jsonl": EXPECT_Y_HARD,
                          "train_prompts.jsonl": EXPECT_TRAIN_PROMPTS},
        "n_train": EXPECT_N_TRAIN, "total_opt_steps": EXPECT_STEPS,
        "adapter_bytes": 161533192, "resumed": False, "seed": 20261019, "config_name": "full",
    }


def selftest() -> int:
    """⭐ 每条判据至少喂一个**已知会红**的样本，并喂一个**已知会绿**的（准则 10）。"""
    def mut(**kw):
        d = _good()
        for k, v in kw.items():
            if k == "_sha_drop":
                d["corpus_sha256"].pop(v, None)
            elif k == "_sha_set":
                d["corpus_sha256"][v[0]] = v[1]
            else:
                d[k] = v
        return d

    cases = [
        ("全好", _good(), False),
        ("M1 整个 corpus_sha256 缺席", mut(corpus_sha256=None), True),
        ("M1 少 y_hard 键", mut(_sha_drop="y_hard.jsonl"), True),
        # ⛔ 关键：训练器吃了 v2 语料（= 处理臂无处理）⇒ 必须红
        ("M2 tasks == v2（无处理）", mut(_sha_set=("tasks.jsonl", V2_TASKS)), True),
        ("M2 tasks 是别的第三份", mut(_sha_set=("tasks.jsonl", "f" * 64)), True),
        ("M3 标签被改", mut(_sha_set=("y_hard.jsonl", "0" * 64)), True),
        ("M4 prompts 变了", mut(_sha_set=("train_prompts.jsonl", "0" * 64)), True),
        ("M5 n_train=1211", mut(n_train=1211), True),
        ("M6 steps=681（把 3 epoch 当成 total）", mut(total_opt_steps=681), True),
        ("M7 无 adapter", mut(adapter_bytes=0), True),
        ("M7 adapter_bytes 是字符串", mut(adapter_bytes="161533192"), True),
    ]

    # ⭐ v5 模式（`--mode v5`）单独一组：三条 sha 比的是 **v5 语料锁**。
    #   ⚠ 必须**两个方向**都喂（准则 05）：只喂「等于 v2 要红」会漏掉「随便第三份就绿」这个放松方向。
    #   ⚠⚠ 底座必须是 **v5-绿**（三条都用 v5 锁）。用 `_good()`（v3 常量）当底座，
    #        在 v5 模式下 M2/M3/M4 本就红 ⇒ M5/M7 会被盖住，**等于没验**
    #        （[[work-style-fed-target-must-isolate-the-assertion]]）。下面断言「只剩 1 条红」把它钉死。

    def mut5(**kw):
        d = _good()
        d["corpus_sha256"] = {"tasks.jsonl": EXPECT_TASKS_V5,
                              "y_hard.jsonl": EXPECT_Y_HARD_V5,
                              "train_prompts.jsonl": EXPECT_TRAIN_PROMPTS_V5}
        for k, v in kw.items():
            if k == "_sha_set":
                d["corpus_sha256"][v[0]] = v[1]
            else:
                d[k] = v
        return d

    v5cases = [
        ("v5 全好（三条都 == 语料锁）", mut5(), False),
        ("v5 M2 == v2（无处理）", mut5(_sha_set=("tasks.jsonl", V2_TASKS)), True),
        ("v5 M2 == v3（v5 处理没生效）", mut5(_sha_set=("tasks.jsonl", EXPECT_TASKS_V3)), True),
        ("v5 M2 是第四份（语料被重生成）", mut5(_sha_set=("tasks.jsonl", "3" * 64)), True),
        # ⛔ 这条是**这次差点杀掉 v5 的那个 bug** 的回归锁：v5 的 y_hard == v2/v3 的常量
        #   曾经被当成「对的」⇒ 正解是**红**（说明 v5 语料重建没生效）。
        ("v5 M3 == v2/v3 的标签（重建没生效）", mut5(_sha_set=("y_hard.jsonl", EXPECT_Y_HARD)), True),
        ("v5 M3 标签是别的", mut5(_sha_set=("y_hard.jsonl", "0" * 64)), True),
        ("v5 M4 prompts 变了", mut5(_sha_set=("train_prompts.jsonl", "0" * 64)), True),
        ("v5 M5 n_train=1211", mut5(n_train=1211), True),
        ("v5 M7 无 adapter", mut5(adapter_bytes=0), True),
    ]

    ok = True
    n_red = 0
    for name, mf, want_fail in cases:
        fails, _ = check(mf)
        got = bool(fails)
        good = got == want_fail
        ok = ok and good
        n_red += 1 if want_fail else 0
        print("%s %-34s 期望%s ⇒ %s（%d 条红%s）"
              % ("✓" if good else "🔴", name, "红" if want_fail else "绿",
                 "红" if got else "绿", len(fails),
                 "；" + fails[0] if fails else ""))
    for name, mf, want_fail in v5cases:
        fails, _ = check(mf, mode="v5")
        got = bool(fails)
        # ⭐ 隔离断言：期望红的那几条**必须恰好 1 条红** —— 2 条红说明别的判据也在响，
        #   我就分不清「红的到底是我想证的那一条」。全好那条必须 0 条。
        iso = (len(fails) == 1) if want_fail else (len(fails) == 0)
        good = (got == want_fail) and iso
        ok = ok and good
        n_red += 1 if want_fail else 0
        print("%s %-34s 期望%s ⇒ %s（%d 条红%s）%s"
              % ("✓" if good else "🔴", name, "红" if want_fail else "绿",
                 "红" if got else "绿", len(fails),
                 "；" + fails[0] if fails else "",
                 "" if iso else "  ⚠ 不隔离"))
    n_all = len(cases) + len(v5cases)
    print("\nSELFTEST %s %d/%d（其中 %d 例是期望红；v3 模式 %d 例 + v5 模式 %d 例）"
          % ("PASS" if ok else "FAIL", n_all, n_all, n_red, len(cases), len(v5cases)))
    return 0 if ok else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="")
    ap.add_argument("--mode", choices=("v3", "v5"), default="v3",
                    help="v3=三条 sha 与预注册常量逐字比对；v5=必须≠v2且≠v3（弱判据，见 docstring）")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.manifest:
        print("⛔ 需要 --manifest 或 --selftest")
        return 2
    p = pathlib.Path(a.manifest)
    if not p.exists():
        print("⛔ 缺清单 %s ⇒ 判不了（⛔ 不把「没有」读成「通过」）" % p)
        return 2
    mf = json.loads(p.read_text(encoding="utf-8"))
    fails, notes = check(mf, mode=a.mode)
    print("清单 = %s（mode=%s）" % (p, a.mode))
    print("corpus = %r" % (mf.get("corpus"),))
    for n in notes:
        print("  · " + n)
    if fails:
        print("\n⛔ 闸 B 判不了（%d 条红）：" % len(fails))
        for f in fails:
            print("  · " + f)
        return 2
    print("\n✅ 闸 B 七条全过（mode=%s）⇒ 这一份清单训练的就是预注册那一份 %s 语料。"
          % (a.mode, a.mode))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
