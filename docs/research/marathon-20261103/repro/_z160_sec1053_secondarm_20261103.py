# -*- coding: utf-8 -*-
"""Z160 · 把 §10.49(i) 预注册的**第二臂**（70 道 / 17 对）的结果写成论文 **§10.53**。

⚠ **本件在结果产生之前写**（2026-11-03 16:4x）：判决映射**逐字来自预注册件**
   `docs/research/marathon-20261103/PREREG-183-EXPANSION-20261103.md` §3：
       ≥ 14 / 17 ⇒ 尺子过严（那 70 道改判）
       ≤  7 / 17 ⇒ 模型错成立
       8 – 13    ⇒ 判不了（⛔ 不许二选一）
   ⇒ 写在这里 = 让它不能在看过分词结果之后再挑口径。

## 为什么必须是**独立小节**，⛔ 不是 §10.52 的续段
预注册 §5 第 1 条：「两臂**分开报**：13 词臂（113 道）· 本臂（70 道）。⛔ 不加总、⛔ 不平均、
⛔ 不合并分子分母。」⇒ 写进同一节再分两段，读者会（且有权）把它们读成同一个分母。

## 闸
① 结果 JSON 存在，且 `prereg_sha16` == 登记值（否则口径被换过）。
② 论**已经**有 `## §10.52`（顺序：13 词臂在前），且**还没**有 `## §10.53`（幂等）。
③ 17 个词**逐个**必须有 `jaccard` 键（⛔ 不许静默丢词 —— 丢一个 = 那几道题没被量而表面像跑完了）。
④ 判决数由**本件从 terms 重算**，且与 JSON 自报的 `n_jaccard_ge_0.8` / `n_unjudged` 一致（准则 32）。
⑤ 对象自证：调 `_z142.self_check_object()`（**同一个产出者**）重算「不属于 13 词的换工具错题」，
   必须恰 17 对 / 70 道且与 JSON 的 `items_covered` 相等 —— ⛔ 不在这里另写一份枚举去「预测」它们相等。
⑥ 追加前后孤立 LF 不变；落盘后字节增量 == 块长。
"""
from __future__ import annotations
import datetime, hashlib, importlib.util, json, os, pathlib, shutil, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
INJSON = SRC / "_z142_run183_rest_20261103.json"
J13 = SRC / "_z122_run183_20261103.json"
PREREG_SHA16 = "e903a7a0ff60ce17"
SELF = pathlib.Path(__file__)


def arm13_verdict(d: dict) -> str:
    """13 词臂的三值，映射与 §10.49(c) 逐字相同（10/13 · 6/13）。"""
    hit = int(d.get("n_jaccard_ge_0.8", -1))
    return "尺子过严" if hit >= 10 else ("模型错成立" if hit <= 6 else "判不了")


def main() -> int:
    if not INJSON.exists():                                                  # ── 闸①
        print("⛔ 闸① 结果 JSON 不存在：%s" % INJSON, flush=True); return 2
    d = json.loads(INJSON.read_bytes().decode("utf-8"))
    if d.get("prereg_sha16") != PREREG_SHA16:
        print("⛔ 闸① JSON 里的预注册哈希 %r ≠ 登记值 %s"
              % (d.get("prereg_sha16"), PREREG_SHA16), flush=True); return 2
    rows = d.get("terms") or []
    if len(rows) != 17 or any("jaccard" not in r for r in rows):              # ── 闸③
        print("⛔ 闸③ 词数 %d / 有 jaccard 的 %d（要求 17/17）"
              % (len(rows), sum(1 for r in rows if "jaccard" in r)), flush=True); return 2

    # 调用失败 ⇒ `jaccard = null`（预注册 §6 第 2 条）：⛔ 不许 `float(None)` 崩、也不许当 0 计。
    unj = sum(1 for r in rows if r.get("jaccard") is None)
    hit = sum(1 for r in rows if r.get("jaccard") is not None and float(r["jaccard"]) >= 0.8)
    if hit != int(d.get("n_jaccard_ge_0.8", -1)):                            # ── 闸④
        print("⛔ 闸④ 重算 %d ≠ JSON 自报 %r" % (hit, d.get("n_jaccard_ge_0.8")), flush=True); return 2
    if unj != int(d.get("n_unjudged", -1)):
        print("⛔ 闸④ 判不了的重算 %d ≠ JSON 自报 %r" % (unj, d.get("n_unjudged")), flush=True); return 2

    s142 = importlib.util.spec_from_file_location(
        "z142", SRC / "_z142_run183_rest_20261103.py")
    z142 = importlib.util.module_from_spec(s142); s142.loader.exec_module(z142)
    pairs, n_items = z142.self_check_object()                                # ── 闸⑤
    terms = {tuple(x) for x in z142.TERMS}
    if (len(pairs), n_items, pairs) != (17, 70, terms):
        print("⛔ 闸⑤ 对象重算 %d 对 / %d 道，⛔ 期望 17 对 / 70 道（且与 TERMS 集合相等）"
              % (len(pairs), n_items), flush=True); return 2
    if int(d.get("items_covered", -1)) != n_items:
        print("⛔ 闸⑤ JSON 自报覆盖率 %r 道 ≠ 同一个产出者重算的 %d 道"
              % (d.get("items_covered"), n_items), flush=True); return 2

    verdict = ("尺子过严（那 70 道改判）" if hit >= 14
               else "模型错成立" if hit <= 7 else "判不了")
    # ⚠ `head17` 是**不带外延的**三值（与 `arm13_verdict()` 同一把尺子）——
    #   两臂判「方向是否相反」必须比这一层，⛔ 不能拿 `verdict`（带「（那 70 道改判）」）去比，
    #   否则「尺子过严」与「尺子过严（那 70 道改判）」会被当成两个不同的判决
    #   ⇒ 同向永远被误判成「方向相反」（本件 16:4x 由 F1 夹具当场抓到，准则 10）。
    head17 = "尺子过严" if hit >= 14 else ("模型错成立" if hit <= 7 else "判不了")
    layers = [str(x) for x in (d.get("source_layers") or [])]

    old = PAPER.read_bytes()
    if "## §10.53".encode("utf-8") in old:                                   # ── 闸②
        print("⛔ 闸② 论文里已有 §10.53", flush=True); return 2
    if "## §10.52".encode("utf-8") not in old:
        print("⛔ 闸② 论文里**还没有** §10.52 ⇒ 顺序反了（13 词臂必须在先）", flush=True); return 2

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    A = ["", "---", "",
         "## §10.53 第二臂：剩下那 70 道（17 对俗名）—— **与 θ 的 113 道是两个分母**",
         "",
         "> %s · 执行件 `repro/_z142_run183_rest_20261103.py`（⛔ 零 GPU · 数据库只读 · 走工具自己的三层回落）。" % now,
         "> 预注册正文 `docs/research/marathon-20261103/PREREG-183-EXPANSION-20261103.md` "
         "sha256[:16] = `%s`，**跑之前**核过；判决阈值一个字没改。" % PREREG_SHA16,
         "> 判决映射写死在 `repro/_z160_sec1053_secondarm_20261103.py` 里，而**该件写于结果产生之前**"
         "（2026-11-03 16:4x）⇒ 口径不可能随结果挑。",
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
          "**判决**：Jaccard ≥ 0.8 的词 **%d / 17**（另 **%d** 个调用失败 ⇒ 判不了）⇒ **%s**"
          % (hit, unj, verdict),
          "",
          "（预注册口径逐字：≥14/17 ⇒ 尺子过严；≤7/17 ⇒ 模型错；8–13 ⇒ 判不了。"
          "换算来自 10/13 = 0.76923 × 17 = 13.08 与 6/13 = 0.46154 × 17 = 7.85，"
          "取整方向**对判决更严**，⛔ 不在边界上抹平。阈值一个字未改。）",
          "",
          "⚠ **两个分母（本小节存在的唯一理由）**：§10.52 = 13 个词 → **113 道**；"
          "本节 = 17 对 → **70 道**；两者相加 = 183 道**只是那道题的入口数**，"
          "⛔ 不许把两个 J 分布、两个命中率、两个判决**加总 / 平均 / 合并分子分母**（预注册 §5 第 1 条）。",
          "",
          "⚠ **作用域**：本表证的是这 17 对的**映射保真度**，⛔ 不是那 70 道逐题的复核结果；"
          "⛔ 不推广到另外 **9 个**在这三种失败方式下没有一条「换工具」错题的俗名（预注册 §5 第 3 条）。",
          ""]
    if unj > 2:
        A += ["⚠ **预注册 §6 第 2 条的为假条件已触发**：17 个词里 **%d** 个调用失败（> 2）⇒ "
              "该词的 J 是空集比值，⛔ 不许当成 0 计进「模型错」那一侧；本节的判决只在**能判的那 %d 个词**上成立。"
              % (unj, 17 - unj), ""]
    if "问财" not in layers:
        A += ["⚠ **作用域降级（预注册 §4）**：17 个词的甲侧**一次都没命中第 1 层（问财）** ⇒ "
              "本臂判决只对**本部署的回落层**成立，⛔ 不许写成「任何部署下都成立」。", ""]
    if J13.exists():
        v13 = arm13_verdict(json.loads(J13.read_bytes().decode("utf-8")))
        if v13 != "判不了" and head17 != "判不了" and v13 != head17:
            A += ["⚠⚠ **预注册 §6 第 1 条已触发：两臂方向相反**（§10.52 = **%s**，本节 = **%s**）⇒ "
                  "两臂合起来**也不能**说「183 道整体如何」—— 那是**两个总体**，⛔ 不是同一总体的两块样本。"
                  % (v13, verdict), ""]
        else:
            A += ["⚠ 两臂判决（供并读，⛔ 不合并）：§10.52 = **%s** · 本节 = **%s**。" % (v13, verdict), ""]
    A += ["来源层：%s" % (", ".join(layers) if layers else "<空>"), ""]

    text = "\n".join(A) + "\n"
    blob = text.replace("\n", "\r\n").encode("utf-8")
    new_b = old + blob
    lone0 = old.count(b"\n") - old.count(b"\r\n")
    lone = new_b.count(b"\n") - new_b.count(b"\r\n")                         # ── 闸⑥
    if lone != lone0:
        print("⛔ 闸⑥ 孤立 LF %d → %d（变化 %+d）⇒ 一个字都没写"
              % (lone0, lone, lone - lone0), flush=True); return 2
    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(new_b)
    os.replace(tmp, PAPER)
    after_b = PAPER.read_bytes()
    if len(after_b) - len(old) != len(blob):
        print("⛔ 闸⑥ 增量 %d ≠ 块长 %d" % (len(after_b) - len(old), len(blob)), flush=True); return 2
    print("→ 追加 §10.53：%d → %d B（+%d）· 判决 %d/17 ⇒ %s（对象 %d 道 · 判不了 %d）"
          % (len(old), len(after_b), len(after_b) - len(old), hit, verdict, n_items, unj))

    dst = DST / SELF.name
    shutil.copyfile(SELF, dst)
    hs = hashlib.sha256(SELF.read_bytes()).hexdigest()
    hd = hashlib.sha256(dst.read_bytes()).hexdigest()
    print("→ repro/%s %s（sha256[:16] = %s）"
          % (SELF.name, "✅ 逐字节一致" if hs == hd else "⛔ 哈希不符", hs[:16]))
    return 0 if hs == hd else 2


if __name__ == "__main__":
    sys.exit(main())
