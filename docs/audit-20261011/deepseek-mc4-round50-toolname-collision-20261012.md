# DeepSeek 咨询（2026-10-12）MC-4 第五十轮：`iwencai_news` 命中率 0 的根因 = 题面候选工具名的挤占

> ⚠ 触发：用户长期授权「蒸馏、训练模型一定要做、一定要成功、长期做且不断进步（利用一切手段进行研究、我全部同意、无需询问）」；本轮 = §19 实测「换名即 9/9+5/5、换描述无效、且换名净 0」之后，**要裁合法修法的形状**（决策五步第 4 步：问外部）。
> ⚠ 结论**未落地** —— 本页只是提问与答复，落地另记。

- 时间：2026-10-12 10:32:59
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，3281 字符

---

## Q1 判决：不是修好判别能力，是任务简化

**唯一判决**：删/换名让 `iwencai_news` 从 0/5 到 5/5，属于**把需要判别的候选冲突从任务里拿掉**，不是模型学会「问财」这条线索。

**当场可算判据**：  
只跑原候选集 `C0={search_iwencai, search_news, get_recent_news...}` 的 `iwencai_news` 5 行：

```text
A0 = Acc_iwencai(C0)
A1 = Acc_iwencai(C1)   # C1: 删除或改名 search_news
Net = [Acc_iwencai(C1)-Acc_iwencai(C0)] + [Acc_news_days(C1)-Acc_news_days(C0)]
```

判决规则：

```text
若 A0 ≥ 0.8 且 Net > 0        -> 修好判别能力
若 A0 不升，且提升只出现在 search_news 被移走/改名后 -> 任务简化
若 Net ≤ 0                    -> 纯候选搬家，不是修好
```

事实对应：`A0=0`，`Net=(1-0)+(0-1)=0`。所以判**任务简化**。

---

## Q2 唯一裁决：C，产品侧候选名唯一化 / 改语义

**不选 A**：两段路由要改 `build_prompt` 或评测流程，`evals/run.py` 字节冻结，不可落地。  
**不选 B**：约束解码依赖上游分类，3B 上游判定会引入级联误差；且当前事实是工具名先验直接压制，约束层仍要面对同一名字先验。  
**选 C**：只改活 registry 的 `name` 字段，事实已证明名字是决定量，描述无效。

### 落地形状

改文件：活 registry 源，例如 `registry.json` 或 `tools/registry.py` 里的 `TOOLS` 条目。

改字段：

```json
{
  "name": "news_feed",
  "description": "按关键词搜索最近新闻。",
  "parameters": {"keyword": "str*", "days": "int", "limit": "int"},
  "aliases": ["search_news"]
}
```

关键点：

1. `search_news` 条目只改 `name`：`search_news -> news_feed`。  
   `description` 逐字不动，因为改描述实测无效。
2. `aliases=["search_news"]` 只给执行层用，**不得进入 `tools_hint()` 渲染**。
3. 同步改 `news_days` 族 gold：

```json
"gold": {"tool": "news_feed", "args": {"keyword": "X", "days": N}}
```

4. `search_iwencai` 的 `name`、`parameters`、`channel='news'` 不动，继续作为问财新闻唯一入口。
5. 清空/重启 `tools_hint()` 缓存，否则评测仍读旧 registry。

必须保持冻结：

```text
evals/run.py 字节
build_prompt 渲染逻辑
cf4..cf7 判分逻辑
WIN 阈值 +1.5pp
search_iwencai 的名字与参数
```

是否必须重训：**不必须**。  
事实 (c)(d) 已在无训练下让 `iwencai_news` 恢复 5/5。`news_days` 那 5 条在换名后 0/5 是因为 gold 仍指向 `search_news`；把 gold 同步为 `news_feed` 即可，不需要重训。只有同步 gold 后 `news_days` 仍不恢复，才补 20 行校准样本；这不是首选前提。

---

## Q3 判据：一个数分开「问财线索」和「候选名先验」

用同一个适配器，同一 `iwencai_news` 5 行，只改 registry 中 `search_news` 的 `name`：

```bash
python evals/run.py --adapter v3 --suite iwencai_news --registry registry_orig --json > c0.json
python evals/run.py --adapter v3 --suite iwencai_news --registry registry_news_feed --json > c1.json
```

算：

```text
A0 = Acc_iwencai(registry_orig)                 # 候选含 search_news
A1 = Acc_iwencai(registry_news_feed)            # search_news 改名 news_feed
Delta_name = A1 - A0
```

预测：

```text
若「模型学会用问财线索」为真，且「候选名有没有 search_news 决定」为假：
    A0 = 1.000
    A1 = 1.000
    Delta_name = 0.000

若「问财线索无关，只是候选名里有没有 search_news」为真：
    A0 = 0.000
    A1 = 1.000
    Delta_name = +1.000
```

分界数就是 `Delta_name`。  
若实测 `Delta_name=+1.000`，则后一句成立：模型没有用「问财」线索，决定性量是候选名里是否暴露 `search_news`。

---

## Q4 唯一下一步 + stop_when

**下一步动作**：执行 Q2 的 C 落地，只做两件事：

1. 活 registry：`search_news.name -> news_feed`，`description` 不动，`aliases` 不进 hint。
2. 评测数据：`news_days.gold.tool: search_news -> news_feed`，`gold.args` 不动。

然后跑冻结裁决尺：

```bash
python evals/run.py --adapter v3 --registry registry_news_feed --suite cf4 --suite cf5 --suite cf6 --suite cf7 --json
```

**stop_when**：

```text
MacroAcc(t) = mean(Acc_cf5(t), Acc_cf6(t), Acc_cf7(t))
Δ_macro(t) = MacroAcc(t) - MacroAcc(t-1)
Net_gain(t) = [Acc_iwencai(t)-Acc_iwencai(t-1)] + [Acc_news_days(t)-Acc_news_days(t-1)]
```

停止条件：

```text
Δ_macro(t) ≤ +0.015 连续 2 次 registry 修订
OR Net_gain(t) ≤ 0
OR iwencai_news 候选中再次同时暴露 search_iwencai 与 search_news 两个可路由名
```

这不是“完成”，只是优化停止：边际宏平均不再超过 +1.5pp，或两族净增益归零，或名字冲突复发。
