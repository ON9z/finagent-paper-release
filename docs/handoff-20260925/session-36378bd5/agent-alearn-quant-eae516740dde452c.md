# 分片报告：learn-quant

> 队：session-36378bd5
> 描述：Quant research on PBO flip rejection and factor mining
> 分身文件：`agent-alearn-quant-eae516740dde452c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

产出已交付并报告给 team-lead。

## 交付物

`C:/Users/<USER>\finagent\docs\_digest\learn-quant-factor.md`（39,138 B）——含 7 节正文 + 五类源清单表 + 逐条 URL ✔/✗（31 个 ✔ / 33 个 ✗）。只写了这一个文件，抓取脚本和中间产物在仓外 `C:/Users/<USER>\qqtmp\`。

## 三项主要发现

**#354 —— 核心是分歧，不是共识。** 五个独立来源里没有一个定义过「翻号」这个量；被定义的只有 PBO / Prob[OOS<0] / DSR / IC 周胜率。而阈值上直接打架：Bailey 等原文逐字写 `reject ... PBO ... greater than 0.05`，开源的 `quantskills/skill-backtest-overfit` 写 `Flag at PBO > 0.5` —— **差 10 倍**。另有两条**反否决**证据：Harvey-Liu-Zhu 自己写明无条件检验会误判条件因子；方正金工对因子失效的实务处置是归因 + 造同族新因子，**不否决**。

**#352 —— 29 条具体字段**（要求 8 条），四个来源逐条附出处：方正金工（同花顺 15 分钟舆情热度、新闻文本 LLM 打分、分析师预期调整明细…）、蒙玺投资（卫星图像、AIS 船舶位置、公司用电水量、电商 SKU 价量…）、`hugo2046/QuantsPlaybook`（6,230★，2,742 节点的券商金工研报复现目录）、Qlib `loader.py`、Alpha101。附带一条反作用发现：Alpha101 原文自述输入只有 OHLCV+VWAP+市值+行业，**抄它补不了第 0 层缺口**。

**反例 —— 6 反 + 2 反-反。** 最硬的一条：Bailey《Pseudo-Mathematics》给出 N=10 次试验 → 期望 IS Sharpe 1.57，而真实 OOS Sharpe = 0。反-反是 Jacobs & Müller (2020 JFE)：241 异象 × 39 市场，美国是唯一发布后显著衰减的市场。

## 必须说明的边界

- **SSRN 不可达**（探测 000 / 12s 超时）——但找到了替代：`davidhbailey.com` 有全部 Bailey 系论文的公开 PDF。
- **Hou-Xue-Zhang《Replicating Anomalies》文件下载成功但 PDF 损坏**（xref 表读不出，两次尝试），**我因此没有读过它，正文未引用其任何数字**。
- **雪球被拦、知乎 403、聚宽页面不存在、wigolo search 已退化到不可用**（`healthy=1/5`，bing 对技术查询返回词典页）⇒ 本文零采用 wigolo 搜索结果。

两条建议回写记忆：`eastmoney reportapi` 的四个检索参数名全被静默忽略（`finagent-apocdata-source` 那条的第二次实例）；以及本次实测可用的通路清单（`fetch_page.py` + `msedge --headless` + GitHub API + 百度）。我没有自行写记忆文件，交给你决定。
