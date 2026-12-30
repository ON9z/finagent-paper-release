# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问（2026-10-08）：「方向反」类因子该怎么处置 + 本地模型 0 消费者的活路。

⚠ 提问已抽象化（⛔ 不含凭据）。
⚠ 触发：本仓明规「凡我自己定的实现形状/口径边界/按推荐动手，动手前先问」。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-direction-class-20261008.md"

Q = """你是资深量化研究审计顾问。⚠ 只回答我问的，⛔ 不要复述背景、⛔ 不要客套。

## 事实（全部一手实测，分母已给）

**A. 系统设计（现状）**
- 因子回测有 11 道判决闸；其中一道是**单边**的：`test超额>0 且 |t|>=2`。
- **方向是【事前】定的**：一张登记表给每个因子写死 high/low，是整套设计里**唯一 a-priori 的部分**；
  一份 OOS 审计逐字写「0 强OOS、0 弱OOS」「没有任何一个因子的『活』结论经得起独立样本外检验」。
- 因子库源码逐字写：「三类死法（**方向反** / **接近** / **窄而真**）的**未来用法完全不同**，
  二值 `dead` 会把它们抹平；① **方向反**（7 个）…**必须单独计价**，不是『无用』」
  「若这批因子有价值，价值在『**反向/回避**』侧」。
- ⚠ 但该分类**只存在于散文注释里**，字段结构是 6 个键、**没有任何机读的类别字段**；
  实测 48 条描述里只有 **2 条**提到「反向/反号」。

**B. 我今天的实测（同一个因子，同一份数据，只改方向）**
| 臂 | test 超额/期 | t | 动态成本后 net_t | Deflated Sharpe(去膨胀,T=45) |
|---|---|---|---|---|
| 原方向 | **−0.004153** | −2.959 | −4.181 | 1.3e−07 |
| 翻转后 | **+0.001492** | **+1.126** | −1.193 | **0.163** |
- 两臂**都 FAIL**；翻转后**失败闸数 3 → 5**（`|t|` 2.96→1.13）。
- ⚠ 注意：翻转**不是取负**。`excess = 多头组合收益 − 全宇宙等权均值`，
  所以「反向」是**另一个组合**（底十分位），不是原组合的镜像 ⇒ 幅度只回收约 **36%**。
- ⚠ **n = 1**：这是该流水里**唯一一个**显著反向的候选。

**C. 外部文献（我检索到的）**
- Benjamini–Yekutieli (2005) 方向 FDR：正确做法是**用双侧 p 做 BH，再用统计量的符号宣布方向**；
  ⛔ 而**按方向分两路各跑一次 FDR（split-tails）会把全零错误率翻倍（趋近 2q）**，除非把水平减半。
- Harvey–Liu–Zhu (2016)：因子动物园下新因子门槛 **t > 3.0**。
- 一份**预注册**的因子动物园审计（SSRN）：事前冻结验证设计（年度切分 / NW t / BH(0.10) 认证门 /
  四桶账本 / 三种校准世界下的定量预测）；实测**符号反转**的 null 份额 ≈ **39%**（一个库）/ **22%**（另一个）。
- RFS 稳健性指南：⛔「子样本符号反转只在脚注里提一句、不解释」被列为**反面模式**。

**D. 本地模型那半（另一条线）**
- 一个 3B 本地模型已部署、评测器已支持它（离线可跑）。基线：本地 24/32 vs 云 31/32。
- 路由层已落地，但**没有任何任务指向本地**，默认档是云端旗舰。
- 一位顾问已裁：**现在训练 = 机制自我服务**（格式层上界 ≈ 2 题、语义层不可蒸馏、无消费者），
  并给了**反例**：「若路由加入『云超时/限流/成本阈值触发切本地』，且写库仍走校验+死信，
  那么本地模型服务的是可用性/成本目的，**不算自我服务**」。

## 请裁四件（⚠ 每条：结论 + 一句话理由 + 一个可执行动作）

**Q1.** 「方向反」这一类，**该不该**从散文变成**机读分类**？若该，**谁**是它的消费者
（⛔ 不许答「先登记着」——那等于零消费者）？给**一个具体的落点**。

**Q2.** 把「反向候选」当**新的事前假设**重新登记、重测：⚠ 这**要不要**计入多重检验的 T？
按上面 B-Y 的 split-tails 结论，**怎么计**才不把全零错误率翻倍？给一个**具体数字方案**
（现在 T = 45，反向后是否 46？还是别的）。

**Q3.** ⭐⭐ 我的 n=1 实测说「**翻转救不活**」（3→5 闸失败）。⚠ 这**支持**还是**反对** Q2 的做法？
⚠ 会不会因为 n=1 就**不该**用它支撑任何类结论？⛔ 请直接说我该把这一个数据点写成什么。

**Q4.** 本地模型：除了「云端不可用/限流/超预算 ⇒ 切本地」，还有**别的真消费者**形状吗？
⚠ 若**一个都没有**，请直说「保持 0 消费者、不训」，并给我**向用户交代的一句话**。

## 输出要求
⭐ 每问先结论、再一次理由、再一个动作。⚠ 全文 ≤900 字。⛔ 不要复述我的数据。
"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))
    if not c or ch.get("finish_reason") == "length":
        print("⛔ 空/截断")
        return 2
    OUT.write_text(
        "# DeepSeek 顾问（2026-10-08）：「方向反」类处置 + 本地模型 0 消费者的活路\n\n"
        "## 我的提问（全文）\n\n" + Q + "\n\n### 结论（`content`）\n\n" + c +
        "\n\n### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
