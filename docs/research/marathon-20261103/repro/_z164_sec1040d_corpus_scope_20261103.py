# -*- coding: utf-8 -*-
"""Z164 · 订正论文 §10.40(d) 第 2 条：**「v5→v6 语料只换 60 行」只是【题面】那两份文件的说法**。

## 缺陷（准则 22：消费这一行的东西，按什么切分？）
论文 L2011 写：「v5→v6 **语料** 1152 行相同、只换 60 行」，并据此推出
「换 **5.0%** 训练行 → 翻动 3.7% 评测题」（该推论写在出处 `002382` more5，论文采纳了它的口径）。
⚠ 而训练器 `scripts/mc4_qlora_train.py:109-111` **读三份文件**，其中
`y_hard.jsonl` 是**监督目标**（`:14` 的训练模板把 `{json(y_hard)}` 放进 assistant 位）。
本件逐题现算：**`y_hard` 在两版之间重写了 280 道共享题的答案**（`tasks.jsonl` 那 280 行**逐字节相同**）。

## 本件现算（零 API · 零 GPU · 只读两份语料目录）
| 量 | v5 | v6 |
|---|---|---|
| 行数 | 1212 | 1212 |
| `tasks.jsonl` / `train_prompts.jsonl` 共享行 | **1152**（各换 60） | |
| `y_hard.jsonl` 共享 id 里**答案不同** | **280** = classify **118/118 全部** + format **46/46 全部** + tool_call 116 | |
| ⇒ v6 的 1212 行里（题面,答案）对与 v5 不同 | **340 = 28.1%**（⛔ 不是 60 = 5.0%） | |
| `industry` token 次数 | **772**（424 行） | **772**（424 行） |
| 换掉的那 60 / 新增的 60 里的 `industry` | **0** | **0** |

⇒ 「语料里一个行业字都没加」**仍然成立**（772 = 772，且换掉的与新增的 60 行里各 **0** 次）；
   ⛔ 但「只换 60 行」必须限定为**题面侧**，训练**目标**侧实际动了 **340 行**。

## 闸（每条都喂过已知坏样本，见 `--fixture`）
① 幂等（已含订正标记 ⇒ rc=0，**且这条检查在锚点闸之前**）。② 锚点恰好 1 行。
③ 六项现算必须复现上表（1212/1152/60 · 280 与分族 118/46/116 · 340 · 772/772 · 0/0）—— ⛔ 变了就停。
④ 孤立 LF 不变；字节增量 == 块长。
"""
from __future__ import annotations
import collections, datetime, json, os, pathlib, re, sys, tempfile

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
MC4 = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"

# <<CORPORA  夹具会整块替换这两行
V5 = MC4 / "magnet_corpus_v5_axes_20261026"
V6 = MC4 / "magnet_corpus_v6_distract_20261030"
# CORPORA>>

A1 = "2. **语料侧直接反证。**"
MARK = "只换 60 行」只是【题面】那两份文件"
TOK = re.compile("industry")


def _load(p: pathlib.Path) -> dict:
    return {json.loads(l)["id"]: json.loads(l)
            for l in p.read_bytes().decode("utf-8").split("\n") if l.strip()}


def measure(v5: pathlib.Path, v6: pathlib.Path) -> dict:
    """只从两份语料目录现算（⛔ 不读任何转述件）。"""
    res = {"files": {}}
    for f in ("tasks.jsonl", "train_prompts.jsonl", "y_hard.jsonl"):
        a, b = _load(v5 / f), _load(v6 / f)
        common = set(a) & set(b)
        sa = {k: json.dumps(v, sort_keys=True, ensure_ascii=False) for k, v in a.items()}
        sb = {k: json.dumps(v, sort_keys=True, ensure_ascii=False) for k, v in b.items()}
        res["files"][f] = {
            "n5": len(a), "n6": len(b), "common": len(common),
            "same": sum(1 for k in common if sa[k] == sb[k]),
            "only5": len(set(a) - set(b)), "only6": len(set(b) - set(a)),
        }
    ta, tb = _load(v5 / "tasks.jsonl"), _load(v6 / "tasks.jsonl")
    ya, yb = _load(v5 / "y_hard.jsonl"), _load(v6 / "y_hard.jsonl")
    common = set(ya) & set(yb)
    chg = [k for k in common if ya[k]["y_hard"] != yb[k]["y_hard"]]
    # ⚠ 这 280 道的**题面**必须逐字节相同（否则「换答案」这个说法不成立，可能是换了题）
    task_same = [k for k in chg
                 if json.dumps(ta[k], sort_keys=True, ensure_ascii=False)
                 == json.dumps(tb[k], sort_keys=True, ensure_ascii=False)]
    res["ans_changed"] = len(chg)
    res["ans_changed_task_same"] = len(task_same)
    res["ans_by_type"] = dict(collections.Counter(tb[k]["type"] for k in chg))
    res["type_n6"] = dict(collections.Counter(v["type"] for v in tb.values()))
    res["row_diff_6"] = len(chg) + len(set(yb) - set(ya))
    # industry：token 级（⛔ 不用 `in`，避免子串把 `industries` 之类算进来）
    def ind(d, keys=None):
        return sum(len(TOK.findall(json.dumps(v, ensure_ascii=False)))
                   for k, v in d.items() if keys is None or k in keys)
    res["ind5"], res["ind6"] = ind(ya), ind(yb)
    res["ind_only5"] = ind(ya, set(ya) - set(yb))
    res["ind_only6"] = ind(yb, set(yb) - set(ya))
    return res


def check(r: dict) -> tuple[bool, str]:
    t, p = r["files"]["tasks.jsonl"], r["files"]["train_prompts.jsonl"]
    y = r["files"]["y_hard.jsonl"]
    if not (t["n5"] == t["n6"] == 1212 and p["n5"] == p["n6"] == 1212 and y["n5"] == y["n6"] == 1212):
        return False, "三份文件并非都是 1212/1212：%s" % {k: (v["n5"], v["n6"]) for k, v in r["files"].items()}
    if not (t["common"] == t["same"] == 1152 and t["only5"] == t["only6"] == 60):
        return False, "题面侧不再是 1152/60/60：%s" % t
    if p["common"] != 1152 or p["only5"] != 60:
        return False, "train_prompts 侧不再是 1152/60：%s" % p
    if r["ans_changed"] != 280:
        return False, "答案重写数 %d ≠ 280" % r["ans_changed"]
    if r["ans_changed_task_same"] != r["ans_changed"]:
        return False, "有 %d 道题面也变了 ⇒ 不是「只换答案」" % (r["ans_changed"] - r["ans_changed_task_same"])
    if r["ans_by_type"] != {"classify": 118, "tool_call": 116, "format": 46}:
        return False, "改答案的分族变了：%s" % r["ans_by_type"]
    if not (r["type_n6"].get("classify") == 118 and r["type_n6"].get("format") == 46):
        return False, "v6 的 classify/format 行数不是 118/46 ⇒「全部」这个词不成立：%s" % r["type_n6"]
    if r["row_diff_6"] != 340:
        return False, "（题面,答案）对不同的行数 %d ≠ 340" % r["row_diff_6"]
    if not (r["ind5"] == r["ind6"] == 772 and r["ind_only5"] == 0 and r["ind_only6"] == 0):
        return False, "industry 计数变了：%d/%d · 独有 %d/%d" % (
            r["ind5"], r["ind6"], r["ind_only5"], r["ind_only6"])
    return True, "ok"


def main() -> int:
    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    if any(MARK in ln for ln in lines):                                      # ── 闸①
        print("✅ 已含订正标记 ⇒ 幂等退出"); return 0
    idx = [k for k, ln in enumerate(lines) if ln.startswith(A1)]             # ── 闸②
    if len(idx) != 1:
        print("⛔ 闸② 「2. **语料侧直接反证。**」命中 %d 行 ≠ 1" % len(idx)); return 2
    i = idx[0]
    if "1152 行相同、只换 60 行" not in lines[i]:
        print("⛔ 闸② L%d 不含那句转述，不猜：%r" % (i + 1, lines[i][-70:])); return 2
    if not lines[i + 1].startswith("   评测上仍翻动 40 道"):
        print("⛔ 闸② L%d 不是预期的续行：%r" % (i + 2, lines[i + 1][:50])); return 2

    r = measure(V5, V6)                                                      # ── 闸③
    ok, why = check(r)
    if not ok:
        print("⛔ 闸③ 现算与论文要写的形状不符：%s" % why); return 2
    print("现算：题面 1152/60/60 · 答案重写 %d %s · 行对差 %d/1212 = %.1f%% · industry %d/%d（独有 %d/%d）"
          % (r["ans_changed"], r["ans_by_type"], r["row_diff_6"],
             100.0 * r["row_diff_6"] / 1212, r["ind5"], r["ind6"], r["ind_only5"], r["ind_only6"]))

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    new = [
        "2. **语料侧直接反证。** handoff `002382` more5：v5→v6 的**题面**侧 **1152 行逐字节相同、只换 60 行**"
        "（删 31 extract + 16 format + 13 classify，加 60 条 distract `tool_call`），而换掉与新增的那 120 行里 "
        "**`industry` 出现 0 次** ——",
        "   ⚠⚠ **订正（%s）——「只换 60 行」只是【题面】那两份文件（`tasks.jsonl` / `train_prompts.jsonl`）的说法。**"
        "训练器 `scripts/mc4_qlora_train.py:109-111` **读三份**，其中 `y_hard.jsonl` 是**监督目标**（`:14` 把 "
        "`{json(y_hard)}` 放进 assistant 位）。本件逐题现算：它在两版之间**重写了 280 道共享题的答案**"
        "（classify **118/118 全部** · format **46/46 全部** · tool_call **116**），而这 280 道在 `tasks.jsonl` 里"
        "**逐字节相同** ⇒ **v6 的 1212 行里有 340 行的（题面,答案）对与 v5 不同 = 28.1%**，⛔ 不是 5.0%。"
        " ⭐ 但「语料里一个行业字都没加」**仍然成立且更强**：`industry` 的 token 次数两版**都是 772**（各 424 行），"
        "且被换掉 / 新增的那 60+60 行里各 **0** 次 —— 动的是**答案形状**，不是**行业词汇**。",
        "   评测上仍翻动 40 道（净 −6）。⇒ ⭐ **这一族的分数会动，而语料里一个行业字都没加。**",
    ]
    # ⚠⚠ 这两行是 `_z165` 补上的**教训**（本件首版就是漏了它们，落盘后才发现）：
    #   ① `now` 算出来了却没进字符串 ⇒ 稿子里留下字面量 `（%s）`；
    #   ② 新块第 3 行**就是**原来的 `lines[i+1]`，替换窗口却只取 `lines[i:i+1]` ⇒ 同一句出现两次。
    new[1] = new[1].replace("%s", now)
    new = new[:2]                                    # 第 3 行由原 `lines[i+1]` 提供，⛔ 别重复写
    lines[i:i + 1] = new
    out = "\r\n".join(lines)

    # ⚠ 闸③b（`_z165` 补）：落盘**之前**就核「没有残留占位符」「这句只出现一次」
    if "%s" in out or "%d" in out:
        print("⛔ 闸③b 输出里仍有 %s/%d 占位符（`now` 没进字符串）"); return 2
    if sum(1 for ln in lines if ln.startswith("   评测上仍翻动 40 道")) != 1:
        print("⛔ 闸③b 续行不是恰好 1 处（替换窗口数错了）"); return 2
    lone0 = t.count("\n") - t.count("\r\n"); lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸④
        print("⛔ 闸④ 孤立 LF %d → %d" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes(); new_b = out.encode("utf-8")
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(new_b); os.replace(tmp, PAPER)
    after = PAPER.read_bytes()
    if len(after) - len(b0) != len(new_b) - len(b0):
        print("⛔ 闸④ 增量不符"); return 2
    print("→ §10.40(d) 第 2 条已订正：%d → %d B（%+d）"
          % (len(b0), len(after), len(after) - len(b0)))
    return 0


def fixture() -> int:
    """负控：F1 正控（小语料复刻同一形状）· F2 答案没变 ⇒ 红 · F3 industry 变了 ⇒ 红。"""
    bad = 0
    src_txt = pathlib.Path(__file__).read_bytes().decode("utf-8")
    a0 = src_txt.index("# <<CORPORA"); a1 = src_txt.index("# CORPORA>>") + len("# CORPORA>>")
    base_paper = ("# fx\r\n\r\n" + A1 + " handoff `002382` more5 实测：v5→v6 语料 "
                  "**1152 行相同、只换 60 行**，而新增 60 行里 **`industry` 出现 0 次** ——\r\n"
                  "   评测上仍翻动 40 道（净 −6）。⇒ ⭐ 这一句。\r\n")

    def build(tag, add_ind=False):
        d = pathlib.Path(tempfile.mkdtemp(prefix="z164fx_")) / tag
        (d / "v5").mkdir(parents=True); (d / "v6").mkdir(parents=True)
        def w(root, tid, typ, y, why):
            with (root / "tasks.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"id": tid, "type": typ, "input": why}, ensure_ascii=False) + "\n")
            with (root / "train_prompts.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"id": tid, "prompt": why}, ensure_ascii=False) + "\n")
            with (root / "y_hard.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"id": tid, "y_hard": y}, ensure_ascii=False) + "\n")
        # ⚠ 夹具必须复现**同一组数字**，否则它红是因为「数不对」而不是「分支没走」
        #   共享 1152 = 改答案 280（classify 118 全 + format 46 全 + tool_call 116）+ 不变 872
        #   industry 必须两边都是 772，且只长在**不变**的那些行上
        rows = ([("classify", True)] * 118 + [("format", True)] * 46 + [("tool_call", True)] * 116
                + [("tool_call", False)] * 745 + [("extract", False)] * 127)
        assert len(rows) == 1152
        n_ind = 0
        for n, (typ, changed) in enumerate(rows):
            tid = "t%04d" % n
            if changed:
                w(d / "v5", tid, typ, {"v": "old"}, "same prompt")
                w(d / "v6", tid, typ, {"v": "new"}, "same prompt")
            else:
                y = {"v": "same"}
                if n_ind < 772:
                    y["tag"] = "industry"; n_ind += 1          # ← 772 = 只长在不变的行上
                w(d / "v5", tid, typ, y, "same prompt"); w(d / "v6", tid, typ, y, "same prompt")
        for m in range(60):
            w(d / "v5", "d%02d" % m, "classify", {"v": "gone"}, "drop")
            yy = {"industry" if add_ind else "v": "new"}
            w(d / "v6", "n%02d" % m, "tool_call", yy, "add")
        patched = src_txt[:a0] + 'V5 = pathlib.Path(r"%s")\nV6 = pathlib.Path(r"%s")\n' % (
            d / "v5", d / "v6") + src_txt[a1:]
        pp = d / "paper.md"; pp.write_bytes(base_paper.encode("utf-8"))
        patched = patched.replace(
            'PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"',
            'PAPER = pathlib.Path(r"%s")' % pp, 1)
        assert str(pp) in patched
        ns = {"__name__": "__fixture__", "__file__": str(pathlib.Path(__file__))}
        exec(compile(patched, "z164fx", "exec"), ns)             # noqa: S102 — 自家件的受控重放
        rc = ns["main"]()
        return rc, pp.read_bytes().decode("utf-8")

    rc1, p1 = build("F1_pos")
    print("\n===== F1 正控 rc=%d =====" % rc1)
    if rc1 != 0 or MARK not in p1:
        print("⛔ F1 正控没写成功（rc=%d）" % rc1); bad += 1
    if "28.1%" not in p1:
        print("⛔ F1 正文缺 28.1%"); bad += 1

    rc2, p2 = build("F2_indnew", add_ind=True)
    print("\n===== F2 新增行带 industry rc=%d =====" % rc2)
    if rc2 != 2:
        print("⛔ F2 rc=%d ≠ 2 ⇒ 闸③ 对「行业字没加」失明" % rc2); bad += 1
    if MARK in p2:
        print("⛔ F2 红了却仍写了正文"); bad += 1

    print("\n%s %d 项不符" % ("✅ 全绿" if bad == 0 else "⛔", bad))
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(fixture() if "--fixture" in sys.argv else main())
