# DeepSeek 顾问：PEAD「入场锚晚 1 交易日」是否建立在错前提上

> ⚠ 由 `scripts/_ask_deepseek_pead_premise_20261004.py` 生成；⚠ **不是结论**，⭐ 结论由我结合深度思考落账本/机制。

**结论打分：claim L 的推翻 = 条件性对。**  
对的部分：`display_time` 大概率不是官方披露时刻，而是采集/入库时间；`notice_date`、cninfo `ann_date` 支持“官方披露日=pub_date”。  
但你的推论有跳跃：**“官方披露日=D”不等于“首次公开时间在 D 收盘后”**。claim L 要的是首次可交易信息时点，不是披露日。若公告在 D−1 晚间已可被公众看到、但按规则/系统归到 D 披露日，claim L 仍可能成立。所以现在是“原依据被证伪”，不是“claim L 已被推翻”。

**1. 你漏了什么**  
最该防的机制：**D−1 晚间发布、但披露日记为 D**。触发路径包括：交易所 19:00 后提交/系统延迟归次日、深交所规则与上交所不同、发行人按“见报日/落款日”记 D、供应商采集延迟。  
你现有证据不能排除它：cninfo `ann_date` 是披露日，不是分钟级首次公开时间；0/211 只说明“官方披露日不是前一天”，不说明“前一天晚上没人看到”。  
可观测痕迹：交易所 API 的 `publishTime/announcementTime` 精确到秒/毫秒；PDF `CreationDate/ModDate`；网页 `meta pubdate`；D 日开盘跳空。要测：按交易所分组，去上交所/深交所公告 API 拉分钟时间；下载 PDF 查元数据；做 D/D+1 开盘反应。

**2. 你是否过度断言**  
是。用 21.8% 落在披露窗外，只能证 `display_time` **不是可靠的官方披露时刻**，不能直接证“信息不在 D−1 晚间公开”。反例很直接：窗内 15:30–19:00 的披露，采集商 20:00 后才入库，`display_time` 就落窗外。  
因此该推理效力止于：**否证“display_time=官方披露时刻”这个 claim L 的唯一依据**。要独立支撑“claim L 不成立”，至少还需一条：官方 API 分钟时间戳显示 D 日盘后，或行情显示 D 日未反应、D+1 才反应。只看 `display_time` 不够。

**3. 最小决定性检验（免费、可当场跑）**  
第一优先：**D 日 vs D+1 日开盘跳空**。若信息 D−1 晚间公开，D 开盘应反应；若 D 收盘后公开，D+1 开盘才反应。  
```python
import akshare as ak
df = ak.stock_zh_a_hist(symbol="000001", period="daily",
                        start_date="20260101", end_date="20261231", adjust="")
# 对每个事件：D=pub_date，P=D 前一交易日，D1=D 后一交易日
gap_D  = D.open / P.close - 1
gap_D1 = D1.open / D.close - 1
# 减同期中证全指/行业指数开盘收益，做均值/中位数/t 检验
```
若 `gap_D1` 显著大于 `gap_D`，支持 D 后公开，claim L 推翻；若 `gap_D` 已显著，支持 D−1 晚间公开，claim L 成立。  
第二优先：官方分钟时间。  
- cninfo：`POST http://www.cninfo.com.cn/new/hisAnnouncement/query`，看返回 `announcementTime` 是否 13 位毫秒。  
- 深交所：`POST http://www.szse.cn/api/disc/announcement/annList`，看 `publishTime`。  
- 上交所：`query.sse.com.cn/security/stock/queryCompanyBulletinNew.do`，看 `SSEDate/publishTime`。  
第三辅助：`exiftool` 或 `pdfinfo` 查 PDF `CreationDate/ModDate`。若官方分钟直接给 D 日 15:30–19:00，而 `display_time` 是 D−1，则你的结论基本成立。

**4. 权限内处置**  
不要只“通知”。在权限内把它办成可裁决工件：  
1. 新建非冻结目录 `evidence/claim_L/`，放可复跑脚本、原始响应、哈希、结果 JSON/MD。内容必须含：n、gap 分布、窗外比例、cninfo 211 对齐、D/D+1 开盘跳空统计、官方 API 分钟对比。  
2. 在决策日志/issue 里把 claim L 标为 `challenged` 或 `disputed`，不关闭、不改冻结面，附一句明确请求：“建议人工裁决：推翻/维持 claim L”。  
3. 提交 PR：给下游代码加非侵入 lint/测试，凡用 `display_time` 推导披露时刻则 warn/fail。不合并冻结策略，只阻断新依赖。  
4. 跑影子回测：锚 `D+1td` vs `D td` 的 PEAD 收益差，事件级输出，提交结果。若差异很小，人工关闭 claim L 的动力也弱；若差异大，必须升级。  
5. 准备 patch 但不合并：`patches/claim_L_revoke_proposal.patch`，标签 `human-required`。你的职责是固化证据、降低误用、让人能一拍即合地裁决，而不是自行关格。

**一句话攻击**：你把“`display_time` 不是披露时刻”打中了，但顺手把“首次公开不在 D−1 晚间”也当成已证，这是偷步。补上官方分钟或 D/D+1 开盘检验，再决定 claim L 是推翻还是维持。
