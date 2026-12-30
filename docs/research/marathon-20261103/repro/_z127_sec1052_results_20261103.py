# -*- coding: utf-8 -*-
"""Z127 · 把 §10.49 预注册测量的**结果**写成论文 §10.52。

⚠ **本件在结果产生之前写**（2026-11-03 15:50）：判决映射**逐字来自 §10.49(c) 的预注册文本**，
   写在这里 = 让它不能在看过分词结果之后再挑口径。

## 判决映射（逐字，⛔ 不许改）
    J = |换工具 ∩ 金标| / |换工具 ∪ 金标|
    Jaccard ≥ 0.8 的词数 ≥ 10/13 ⇒ 尺子过严（那 183 道改判）
                          ≤ 6/13 ⇒ 模型错成立
                          7–9    ⇒ 判不了（⛔ 不许二选一）

## 闸
① 输入 JSON 必须存在，且 `prereg_sha16` == 预注册登记值（否则口径被换过）。
② 13 个词**逐个**必须有 `jaccard` 键（⛔ 不许静默丢词）。
③ 判决数必须由**本件从 terms 重算**，且与 JSON 自报的 `n_jaccard_ge_0.8` **一致**
   （准则 32：量到的那一份必须是写下的那一份 —— ⛔ 不用两处各自计算去「预测」它们相等）。
④ 论文里**不得**已有 `## §10.52`（幂等）。
⑤ 追加后 `after - len(old) == len(blob)`（CRLF 记账），且全文孤立 LF 不得增加。
"""
from __future__ import annotations
import datetime, hashlib, importlib.util, json, pathlib, shutil, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
INJSON = SRC / "_z122_run183_20261103.json"
PREREG_SHA16 = "928aa72f1b9c669a"
SELF = pathlib.Path(__file__)


def main() -> int:
    if not INJSON.exists():                                                  # ── 闸①
        print("⛔ 闸① 结果 JSON 不存在：%s" % INJSON, flush=True); return 2
    d = json.loads(INJSON.read_bytes().decode("utf-8"))
    if d.get("prereg_sha16") != PREREG_SHA16:
        print("⛔ 闸① JSON 里的预注册哈希 %r ≠ 登记值 %s"
              % (d.get("prereg_sha16"), PREREG_SHA16), flush=True); return 2
    rows = d.get("terms") or []
    if len(rows) != 13 or any("jaccard" not in r for r in rows):              # ── 闸②
        print("⛔ 闸② 词数 %d / 有 jaccard 的 %d（要求 13/13）"
              % (len(rows), sum(1 for r in rows if "jaccard" in r)), flush=True); return 2

    # ⚠ 修正件 3（与 `_z122` 同一件，2026-11-03 16:1x）：调用失败 ⇒ `jaccard = null`。
    #   ⛔ 不许 `float(None)` 崩掉（那会把「没量到」变成「写不出结果」），也不许当 0 计。
    unj = sum(1 for r in rows if r.get("jaccard") is None)
    hit = sum(1 for r in rows if r.get("jaccard") is not None and float(r["jaccard"]) >= 0.8)
    if hit != int(d.get("n_jaccard_ge_0.8", -1)):                             # ── 闸③
        print("⛔ 闸③ 重算 %d ≠ JSON 自报 %r" % (hit, d.get("n_jaccard_ge_0.8")), flush=True); return 2
    if unj != int(d.get("n_unjudged", -1)):
        print("⛔ 闸③ 判不了的重算 %d ≠ JSON 自报 %r" % (unj, d.get("n_unjudged")), flush=True); return 2
    # ⚠ **作用域订正（2026-11-03 16:1x，仍写在 18:01 那次跑之前）**：
    #   预注册正文（15:40）写的是「≥10/13 ⇒ 那 **183 道**改判」，而那个数是在**覆盖度未知**时写的；
    #   16:0x §10.49(g) 才量出这 13 个词只覆盖 183 道里的 **113 道**。
    #   ⇒ 判决**阈值一个字不改**（≥10/13 · ≤6/13 · 7–9），只把**标签的外延**收回它真能管住的那 113 道；
    #   余下 70 道由第二臂（§10.49(i)）单独判，⛔ 两臂不相加。⛔ 这不是在看到结果之后改口径 ——
    #   覆盖度这个事实在跑之前就已经落盘。
    #   ⚠ 下面两行分开：`verdict` = **预注册正文里那三值标签的原话**（⛔ 一个字不改），
    #   `head` = 这篇论文里实际印出来的**不含外延的**三值；外延由 `verdict_scope` 单独声明。
    verdict = ("尺子过严 —— 那 183 道从「模型错」改判" if hit >= 10
               else "模型错成立" if hit <= 6
               else "判不了（⛔ 不许二选一）")
    head = "尺子过严" if hit >= 10 else ("模型错成立" if hit <= 6 else "判不了")
    # 覆盖度**从产出它的那个函数读**（准则 32），⛔ 不在本件里手写 113/183。
    _s136 = importlib.util.spec_from_file_location(
        "z136", SRC / "_z136_sec1052_representativeness_20261103.py")
    _z136 = importlib.util.module_from_spec(_s136)
    _s136.loader.exec_module(_z136)
    _d136 = _z136.compute()
    _cov = _d136["cover"]["换工具"]
    _all = _d136["modes"]["换工具"]

    layers = [str(x) for x in (d.get("source_layers") or [])]
    old = PAPER.read_bytes()
    if "## §10.52".encode("utf-8") in old:                                   # ── 闸④
        print("⛔ 闸④ 论文里已有 §10.52", flush=True); return 2

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    A = ["", "---", "",
         "## §10.52 §10.49 预注册测量的结果：13 个俗名，两种工具，按代码集合比",
         "",
         "> %s · 执行件 `repro/_z122_run183_20261103.py`（⛔ 零 GPU · 数据库只读 · 走工具自己的三层回落）。" % now,
         "> 预注册正文 sha256[:16] = `%s`，**跑之前**核过；判决阈值一个字没改。" % PREREG_SHA16,
         "> 判决映射写死在 `repro/_z127_sec1052_results_20261103.py` 里，而**该件写于结果产生之前**"
         "（2026-11-03 15:50）⇒ 口径不可能随结果挑。",
         "",
         "| 俗名 | 申万一级 | 换工具可得 | 金标可得 | 来源层 | Jaccard |",
         "|---|---|---:|---:|---|---:|"]
    for r in rows:
        src = ",".join(r.get("alt_sources") or ["<空>"])
        j = ("**判不了**" if r.get("jaccard") is None else "**%.3f**" % float(r["jaccard"]))
        A.append("| %s | %s | %s | %s | %s | %s |"
                 % (r.get("term"), r.get("sw"),
                    r.get("alt_n", "—"), r.get("gold_n", "—"), src, j))
    A += ["",
          "**判决**：Jaccard ≥ 0.8 的词 **%d / 13**（另 **%d** 个调用失败 ⇒ 判不了）⇒ **%s**"
          % (hit, unj, head),
          "",
          "（预注册口径逐字：≥10/13 ⇒ 尺子过严；≤6/13 ⇒ 模型错；7–9 ⇒ 判不了。阈值一个字未改。）",
          "",
          "⚠ **作用域（本段是本条判决的边界，⛔ 不是补充说明）**：预注册正文（15:40）把结论写成"
          "「那 **183 道**改判」，而那个数写在**覆盖度未知**之时；16:0x §10.49(g) 才量出这 13 个词"
          "只覆盖 183 道里的 **%d 道**。⇒ 本条判决**能改判的是这 %d 道**，⛔ 不是 183 道。"
          "剩下 **%d 道**由第二臂（§10.49(i)）单独判，**两个分母 ⛔ 不相加、不相减、不平均**。"
          % (_cov, _cov, _all - _cov),
          "",
          "来源层：%s" % (", ".join(layers) if layers else "<空>")]
    if "问财" not in layers:
        A += ["",
              "⚠ **作用域声明（§10.49(c) 第 2 条，跑之前就写好的）**：本次全部未命中第 1 层 ⇒ "
              "本表只说明**本部署的回落层**把这些俗名映射成了哪批股票；"
              "它**不能**回答「问财原服务会不会返回同一批」。两件事必须分开读，⛔ 不许合并成一句。"]
    A += ["",
          "⚠ **作用域二（§10.49(f) 第 6 条 ②）**：真实题面里的金标调用**很少写 `limit`** —— "
          "全仓 64 个 jsonl 里金标工具为 `query_iwencai_stocks` 的调用中，只有 **9 次**带 `limit`（10/15/20），"
          "其余走默认 `10` ⇒ 那 183 道判的是「**工具名 + query 串**」对不对，"
          "而本表比的是「名称 → **整个行业**」的保真度。**两者不是同一个问题**，"
          "⛔ 本表再高也不能单独推出「改判」。",
          "",
          "⚠ **作用域**：本表证的是这 13 个词的**映射保真度**，⛔ 不是那 183 道逐题的复核结果。"
          "§10.49 把它写成改判依据，前提是这 13 个词是那 183 道的代表性抽样；该前提本身没有被本表检验。",
          ""]
    text = "\n".join(A) + "\n"
    blob = text.replace("\n", "\r\n").encode("utf-8")
    # ⚠ 闸⑤ 必须在**落盘之前**判：先拼出整份新内容、在原地验增量与孤立 LF，
    #   绿了才原子替换（`os.replace`）。⛔ 不用 `open(...,'ab')` 先写后验 ——
    #   那样一旦验红，论文里已经多了一段半成品，而这篇论文的字节数/哈希正被别处引用。
    new_b = old + blob
    lone0 = old.count(b"\n") - old.count(b"\r\n")
    lone = new_b.count(b"\n") - new_b.count(b"\r\n")                         # ── 闸⑤
    if lone != lone0:
        print("⛔ 闸⑤ 孤立 LF %d → %d（变化 %+d）⇒ 一个字都没写"
              % (lone0, lone, lone - lone0), flush=True); return 2
    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(new_b)
    import os
    os.replace(tmp, PAPER)
    after_b = PAPER.read_bytes()
    if len(after_b) - len(old) != len(blob):
        print("⛔ 闸⑤ 增量 %d ≠ 块长 %d" % (len(after_b) - len(old), len(blob)), flush=True); return 2
    print("→ 追加 §10.52：%d → %d B（+%d）· 判决 %d/13 ⇒ %s（作用域 %d/%d 道）"
          % (len(old), len(after_b), len(after_b) - len(old), hit, head, _cov, _all))

    # 复现件同规矩：把**本件自己**搬进 repro/（`.gitignore:163` 把整个 logs/ 排除）。
    dst = DST / SELF.name
    shutil.copyfile(SELF, dst)
    hs = hashlib.sha256(SELF.read_bytes()).hexdigest()
    hd = hashlib.sha256(dst.read_bytes()).hexdigest()
    print("→ repro/%s %s（sha256[:16] = %s）"
          % (SELF.name, "✅ 逐字节一致" if hs == hd else "⛔ 哈希不符", hs[:16]))
    return 0 if hs == hd else 2


if __name__ == "__main__":
    sys.exit(main())
