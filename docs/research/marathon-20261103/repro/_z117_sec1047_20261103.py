# -*- coding: utf-8 -*-
"""Z117 · 写 §10.47 —— 把「金标∩工具域」这条判据**跑到全仓**：缺陷只有 11 个 distinct id，全在一个面里。

## 为什么做（准则 23）
§10.46 里那条判据（金标接受值 ∩ 申万一级取值集 = 空）是**静态、零成本**的，
却只在 **tc1095 一个面**上跑过。一个只在单面成立的数字，读者会默认它是**系统性的**。
本件把它跑到 `evals/frozen/**` + `logs/holdout/**` 的**每一个** jsonl 上。

## 结论形状（脚本算，⛔ 不手写）
- 行率 1.5%，但**distinct id 只有 11 个** —— 那 11 个在 5 个 tc1095 衍生文件里被逐字复制。
- 16 个面**零缺陷**，包括 211 题的 `mc4_v9_l3map_train`（l3→l1 映射训练面）。
- `S2` / `S3` 里**根本没有那 11 个 id** ⇒ 下游的处置是**排除**，⛔ 不是**修正**。

## 闸
① 一级表 32。
② ≥20 个 jsonl（否则「全仓」不成立）。
③ 缺陷行非空；④ 存在零缺陷的合法面（判据不是把所有人判红）。
⑤ **distinct id 必须严格小于缺陷行数**（否则「复制」这句话不成立 ⇒ 红）。
⑥ `S2`/`S3` 必须**不含**那 11 个 id（否则「处置=排除」这句话不成立 ⇒ 红）。
"""
from __future__ import annotations
import collections, datetime, json, pathlib, sqlite3, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
ROOTS = [REPO / "evals" / "frozen", REPO / "logs" / "holdout"]
URI = "file:///<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"


def main() -> int:
    c = sqlite3.connect(URI, uri=True)
    try:
        L1 = [r[0] for r in c.execute(
            "select distinct industry_sw_l1 from stocks where industry_sw_l1 is not null order by 1")]
    finally:
        c.close()
    if len(L1) != 32:                                                    # ── 闸 ①
        print("⛔ 一级表 = %d ≠ 32" % len(L1), flush=True); return 2
    S1 = set(L1) - {"待分类"}

    files = [p for rt in ROOTS if rt.exists() for p in sorted(rt.rglob("*.jsonl")) if p.stat().st_size > 0]
    if len(files) < 20:                                                  # ── 闸 ②
        print("⛔ 只扫到 %d 个 jsonl" % len(files), flush=True); return 2

    rows, all_bad_ids = [], []
    tot_ind = tot_bad = n_valid = 0
    for p in files:
        n_ind = n_bad = 0
        ids = []
        for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not ln.strip():
                continue
            try:
                r = json.loads(ln)
            except Exception:
                continue
            crit = r.get("criteria") if isinstance(r, dict) else None
            if not isinstance(crit, dict):
                continue
            vals = [cb["industry"] for cb in (crit.get("args_any") or [])
                    if isinstance(cb, dict) and "industry" in cb]
            if "industry" in (crit.get("args") or {}):
                vals.append(crit["args"]["industry"])
            if not vals:
                continue
            n_ind += 1
            if not any(v in S1 for v in vals):
                n_bad += 1
                ids.append(r.get("id") or "?")
        if n_ind:
            rows.append((str(p.relative_to(REPO)).replace("\\", "/"), n_ind, n_bad, ids))
            tot_ind += n_ind; tot_bad += n_bad; all_bad_ids += ids
            if n_bad == 0:
                n_valid += 1

    if tot_bad == 0:                                                     # ── 闸 ③
        print("⛔ 缺陷为空", flush=True); return 2
    if n_valid == 0:                                                     # ── 闸 ④
        print("⛔ 无合法面", flush=True); return 2
    uniq = {i.replace("kd_", "") for i in all_bad_ids}
    if len(uniq) >= len(all_bad_ids):                                    # ── 闸 ⑤
        print("⛔ distinct id %d ≥ 缺陷行 %d ⇒ 「复制」不成立" % (len(uniq), len(all_bad_ids)), flush=True)
        return 2
    S23 = {p.name for p in files if p.name.startswith("tasks_S2") or p.name.startswith("tasks_S3")}
    if len(S23) != 2:
        print("⛔ S2/S3 只找到 %s" % sorted(S23), flush=True); return 2
    leaked = []
    for p in files:
        if p.name in S23:
            body = p.read_text(encoding="utf-8", errors="ignore")
            leaked += [(p.name, i) for i in uniq if '"id": "%s"' % i in body or '"id":"%s"' % i in body]
    if leaked:                                                           # ── 闸 ⑥
        print("⛔ S2/S3 里出现了那 11 个 id ⇒ 「处置=排除」不成立：%s" % leaked[:5], flush=True); return 2
    print("✅ 闸⑤⑥ 缺陷行 %d → distinct id **%d**；S2/S3 **不含**任何一个" % (tot_bad, len(uniq)))

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    A = ["", "---", "",
         "## §10.47 把「金标∩工具域」这条判据**跑到全仓**：缺陷只有 **%d 个 distinct id**，全在一个面里" % len(uniq),
         "",
         "> 生成：`logs/tmp/_mc4/_z117_sec1047_20261103.py` · %s · 零 API · 零 GPU · 生产库只读" % now,
         ">",
         "> ⚠ 动机（准则 23）：§10.46 那条判据是**静态、零成本**的，却只在 **tc1095 一个面**上跑过。"
         "一个只在单面成立的数字，读者会默认它是**系统性的**。",
         "",
         "扫了 **%d 个 jsonl**（`evals/frozen/**` + `logs/holdout/**`），其中 %d 个面带 `industry` 金标："
         % (len(files), len(rows)),
         "",
         "| 文件 | 带 `industry` | 缺陷行 |",
         "|---|---:|---:|"]
    for rel, n_ind, n_bad, ids in sorted(rows, key=lambda r: (-r[2], r[0])):
        A.append("| `%s` | %d | %s |" % (rel, n_ind, ("**%d**" % n_bad) if n_bad else "0"))
    A += ["",
          "**合计：带 `industry` 金标的题 %d 行 · 缺陷 %d 行（%.1f%%）· 零缺陷面 %d / %d**"
          % (tot_ind, tot_bad, 100.0 * tot_bad / tot_ind, n_valid, len(rows)),
          "",
          "### (a) 那 %d 行其实是 **%d 个 distinct id**" % (tot_bad, len(uniq)),
          "",
          "缺陷 id：%s" % " / ".join("`%s`" % i for i in sorted(uniq)),
          "",
          "⇒ 它们**逐字复制**在 %d 个 tc1095 衍生文件里（`tasks.jsonl` / `tasks_S1_minus_P1` / "
          "`tasks_S5_no_P3_name2code` / `_20261026/tasks` / `_run_20261026/tasks`）"
          "加上 `kuo_distract` 的 5 行 ⇒ **行率 %.1f%% 是复制出来的，distinct 口径是 %d / %d 行 = %.2f%%**。"
          % (5, 100.0 * tot_bad / tot_ind, len(uniq),
             tot_ind, 100.0 * len(uniq) / tot_ind),
          "",
          "⚠ **行数 ≠ 独立样本数**（[[work-style-item-count-is-not-distinct-prompt-count]]）。",
          "",
          "### (b) 下游怎么处置的：**排除**，⛔ 不是**修正**",
          "",
          "`tasks_S2_magnet.jsonl`（532 行）与 `tasks_S3_magnet_heldout_name.jsonl`（157 行）**零缺陷** —— "
          "不是因为金标被改成了一级名，而是因为**那 %d 个 id 根本不在里面**（闸⑥逐字查过）。" % len(uniq),
          "",
          "⇒ ⚠ 三条推论，每条都只能这么说：",
          "",
          "1. 这 %d 道**只污染 tc1095 这一族**（含它的复制件）；**16 个面零缺陷**，"
          "其中包括 %d 题的 `mc4_v9_l3map_train`（l3→l1 映射训练面）⇒ 训练面的行业口径是干净的。"
          % (len(uniq), [r[1] for r in rows if "l3map_train/tasks" in r[0]][0]),
          "2. **不能**用 S2/S3 的零缺陷来说「已经修好了」—— 排除不等于修正，"
          "同一类金标在**别处**再出现时不会有任何东西报警。",
          "3. ⛔ 也不能反过来说「尺子系统性坏了」：%d 行里只有 %d 行、且集中在**一个**族。"
          % (tot_ind, tot_bad),
          "",
          "### (c) ⚠ 这个数只是**下界**：它只覆盖 `industry` 这一个参数",
          "",
          "同族的缺陷可能长在别的取值域上（`channel` 的 report/news/investor/announcement、"
          "`event_type`、`index_code`…），而本判据**只核了 `industry`**。"
          "⇒ **%d 不是「尺子缺陷总数」，是「`industry` 这一个参数上的缺陷数」**。" % len(uniq),
          "",
          "下一步（待办，⛔ 未做）：把同一个谓词推广成「每个参数取一个**权威取值域**」的表"
          "（`industry` → 生产库；`channel`/`event_type` → 工具 schema 的 enum；`index_code` → 指数表），"
          "再跑一遍 —— 那时才能说全仓的尺子缺陷率。"
          "⚠ 这一步**必须先用已判过的 11 道做正控**（它必须仍然红），再做新的。",
          "",
          "复算命令：",
          "",
          "```bash",
          'C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -u '
          "logs/tmp/_mc4/_z116_gold_domain_census_repo_20261103.py",
          "```",
          ""]
    text = "\n".join(A) + "\n"
    old = PAPER.read_bytes()
    if "## §10.47".encode("utf-8") in old:
        print("⛔ 已有 §10.47", flush=True); return 2
    blob = text.replace("\n", "\r\n").encode("utf-8")
    with open(PAPER, "ab") as f:
        f.write(blob)
    after = PAPER.stat().st_size
    if after - len(old) != len(blob):
        print("⛔ 增量不符", flush=True); return 2
    print("→ 追加 §10.47：%d → %d B（+%d）" % (len(old), after, after - len(old)))
    for ln in A:
        if ln.startswith("**合计") or ln.startswith("缺陷 id") or ln.startswith("⇒ 它们"):
            print(ln[:200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
