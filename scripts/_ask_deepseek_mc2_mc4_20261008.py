# -*- coding: utf-8 -*-
"""问 DeepSeek（第五轮 · 一次性问三件）：
  A. 杠杆甲（你第四轮裁的「先修 tools_hint 出 v2」）**已落地并实测** —— 结果**与你的前提相反**（本地 −8）。
  B. MC-2 的落点实测：你要的「45 家族 BH」**今天没有数据通路**。请裁形状。
  C. MC-1 的持久化：`factor_registry` 无 direction_class 列，而「权限/schema」在冻结面里仍冻。请裁落点。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值（准则：dump 整个对象 = dump 里面的凭据）。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第五轮）。你第四轮裁了两件事：Q2「甲先做（改 tools_hint 出尺子 v2），重记基线，
再量本地原 17 条还剩几条真格式/契约缺口，之后才决定乙」；Q5「MC-2 先落地，MC-1 后落地」。
我照做了：**甲已落地并跑完**。而结果**与你的前提相反**。下面全部可复核（命令/文件/行号都在）。

═══ A. 杠杆甲的结果（实测 · 两模型 · 各 203 题）═══
尺子 v2 = tools_hint() 增渲每个参数的 type + description（允许取值正住在 description 里，见 registry.py:135）。
题集**逐字节未动**（三份 jsonl sha 相同）⇒ 变的只有【尺】，⛔ 不是【题】。

  provider    v1 尺    v2 尺    净     修好                              弄坏
  deepseek    192      197     +5    ex16,tc17,tc32,tc33,tc34           0 条
  ollama      164      156     **−8**  tc15,tc17,tc19                    11 条(tc05,tc07,tc10,tc12,tc13,tc27,tc29,tc43,tc47,tc48,tc53)

⚠ 噪声带已量：**同一把尺(v2)跑两次，逐题 0 翻转**（156 vs 156）⇒ −8 是**真差异**，⛔ 不是运行抖动。
（来源：logs/tmp/_fz_baseline.txt · _fz_v2_baseline.txt · _fz_v2_ollama_rerun.txt；已回填进 evals/frozen/tool_contract_v2/MANIFEST.json）

**机制（在数据里看得见）**：本地模型把**渲染出来的字面整块**抄成键名 ——
  v1（只渲参数名）： `{"tool": "search_news", "args": {"keyword*: "固态电池", ...`
  v2（渲到 description）： `{"tool": "search_news", "args": {"keyword*:string（固态电池）", ...`
⇒ ⭐ **渲染越详细，弱模型可抄的字面越长**。这不是「本地缺能力」，是**渲染方式对弱模型的副作用**。

⇒ **你第四轮 Q2 的前提「tc32/33/34 = 题面缺口 ⇒ 修好本地就过」，对【云端】成立（三条全修、零损坏），
   对【本地】被证伪（三条仍红，且新弄坏 11 条）。**

═══ B. MC-2 的落点实测（源码级）═══
冻结面②原文逐字：「判决闸由**单边**（`te_ex>0 且 |t|>=2`）改为 **双侧 BH(q=0.10) + 按符号宣布方向**；
  须**拿已知样本喂靶**证明新闸该红时红、该绿时绿。」
我读到的现实：
 · 闸①（factor_backtester.py:1139）= `te_ex > 0 and abs(te_t) >= 2` —— 单边，就是你点名要改的那条。
 · 闸⑤（:1152）= `置换p<0.05` —— 而**那个 p 本来就是双侧**（`_permutation_pvalue` `:1517` = `if abs(pm.mean()) >= abs(obs_mean)`）。
 · `bh_adjust(pvalues, alpha=0.05)` **已存在**（backtest_overfit.py:108）。
 · `family_wise.py` 做跨因子 BH，但**明文排除基础库**（`:187` 逐字「28 因子基础库/param_tuner 的置换 p 尚未入注册表」）。
 · 全仓**没有任何**全量 sweep 把基础库的 `p_value_permuted` 批量持久化（全仓扫过；全量循环 `scripts/reverify_nw_t.py:210`
   只记 NW-t，⛔ 不记 p）。
 · 唯一带基础库 p 的产物 = `reverify_factors.json`（14 因子 × 3 horizon，42 行里 20 行有 `p_perm`）—— **零运行期消费者**
   （仓内 `docs/anchor/handoff/000240.md:15` 逐字：「机读生死簿 `reverify_factors.json` **仍无运行期消费者**」）。
 · 而 `bh_adjust` 的 **docstring 自己**写着：「生产注册表当前 **0 行带 p**（17 行中唯一带 p 的是 composite，已剔除）
   ⇒ 对现行判决 0 翻转，属**潜伏**缺陷」。
⇒ ⭐ **「45 家族 BH」今天没有数据通路** —— 家族里的 45 个 p，**没有一个地方在算、也没有一个地方在存**。
   它和你裁过的 NARROW→observing 桥同族：**零对象**。

═══ C. MC-1 的持久化（卡在冻结点上）═══
你裁的 MC-1 权威源 = 「MC-2 扩展后的 `factor_registry.record_verdict()` **机读记录**」。
实测 `factor_registry` 建表（src/agent/factor_registry.py:184）只有 5 列：
    factor / state / since / note / updated_at
⇒ 要存 `direction_class` **必须加列**；而冻结面逐字列着「仍冻/仍红：本清单之外的机制改动 · 其它生产库 ·
   `slices.json` 文件本身 · **权限/schema**」。
   而 MC-1 获批的冻结面①原文是落在 **`factor_library.FACTORS[*]`（代码）**，⛔ 不是数据库列。
⇒ ⭐ 你裁的形状与用户的冻结面**在落点上不一致**：你的版本需要一次生产库 schema 改动。

═══ 请你裁（⛔ 请各选一个，不要视情况）═══
Q1（甲的结果是否改你的判断）：甲实测**本地 −8 / 云端 +5**。你第四轮的前提对本地被证伪。
    ⇒ (a) **回滚甲**（v2 作废，回到 v1 尺，乙按 v1 基线跑）；
       (b) **保留甲**，但乙的目标基线与绿线**按 v2 重算**（请点名：本地基线 = 156 还是 164？目标集怎么定？）；
       (c) 别的（请点名）。
Q2（MC-2 形状）：你要的「45 家族 BH」没有数据通路。⇒
    (a) MC-2 **只做本地那条**：闸①由单边改**双侧**（`abs(te_t)>=2`，去掉 `te_ex>0`）**+ 按符号宣布方向**，
        BH(q=0.10) 部分**明确记为未做/零对象**（因其无数据通路），⛔ 不自建 sweep；
    (b) MC-2 **连管线一起做**：另建「基础库全量 sweep + p 持久化 + 家族 BH 判决 pass」（= 新机制，超出「改一条闸」）；
    (c) 别的（请点名）。
Q3（MC-1 持久化 vs schema 冻）：⇒
    (a) 请**用户**裁一次 schema 例外（加一列），我再动；
    (b) **换落点**：`direction_class` 存进 `factor_hypotheses.metrics` 那个 **JSON 列**（列已存在 ⇒ ⛔ 不动 schema），
        并把 `direction_class(name)` 的权威源定为「该因子最近一条带 p 的 metrics」—— 即**放宽**你第四轮的
        「消费者不直接读 factor_hypotheses」；
    (c) 别的（请点名）。
"""


def _key() -> str:
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    for ln in env.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if ln.startswith("DEEPSEEK_API_KEY"):
            k = ln.split("=", 1)[1].strip().strip('"').strip("'")
            print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
            return k
    return ""


def main() -> int:
    key = _key()
    if not key:
        print("no key")
        return 2
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({
            "model": "deepseek-v4-flash",
            "messages": [{"role": "user", "content": Q}],
            "temperature": 0,
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read().decode("utf-8"))
    ch = body["choices"][0]["message"]
    c = ch.get("content") or ""
    rc = ch.get("reasoning_content") or ""
    fin = body["choices"][0].get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if len(c) < 400 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008"
           / "deepseek-mc2-mc4-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第五轮（甲的结果 + MC-2 形状 + MC-1 持久化）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc2_mc4_20261008.py`（⛔ 未含任何凭据）。\n"
        "> A 杠杆甲实测：deepseek +5（弄坏 0）、ollama **−8**（弄坏 11），同尺重复 0 翻转 ⇒ 非抖动；\n"
        "> B MC-2 的「45 家族 BH」无数据通路（family_wise 明文排除基础库；基础库 p 无持久化）；\n"
        "> C MC-1 要存 direction_class 需给 factor_registry 加列 ⇒ 撞「权限/schema 仍冻」。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
