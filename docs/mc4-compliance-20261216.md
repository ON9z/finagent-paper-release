# MC-4 合规/许可/输出边界清单（v1.5，2026-12-16）

> 记录数据源与输出使用边界；执行细节以本仓既有合规规则为准。⛔ 未核项标「未核」。

| 项 | 当前状态/规定 | 动作 |
|---|---|---|
| DeepSeek API（DeepSeek-flash） | 通过 .env 的 DEEPSEEK_API_KEY 调用；只打 key_len 不打值；静默时段闸（`evals/_quiet_hours.py`）；生成内容用于研究蒸馏 | 保留请求元数据/模型/时间/prompt 版本；不把 key 写入任何文件/日志 |
| WorkBuddy（Hy4 flash） | 用户登录的网页会话（不读 cookie/凭据）；仅研究用；当前单窗口 context_dirty=1，不进 D1/盲测 | 不得批量抓取/绕过授权；不冒充投资建议 |
| 腾讯自选股 westock / 金融资讯搜索 | 已安装/授权状态以 WorkBuddy 会话为准；westock 历史查询可用；金融资讯搜索返回最新数据/非 PIT 安全源 | 金融资讯搜索 ⛔ 不进 D1；不把最新值当历史值；东方财富妙想智能选股禁用（用户指示） |
| NeoData / 智能选股 | 本会话 TOKEN_MISSING / need_auth；无有效凭据 | 不得伪造/绕过授权；缺凭据写 unknown/拒答 |
| WebSearch/网络搜索 | 仅收集 DATED 信息；评测/训练时⛔ live WebSearch；新闻版权/来源保留 | 评测冻结 PIT pack；网络搜索只作 D2/D3 或辅助，需人工复核 |
| 本地 DB（<EXCLUDED_DATA_ROOT>/database/market_data.db） | stock_daily/stock_daily_qfq/finance_pit/money_flow_daily/analyst_rating/apocdata_announcements（2026-05-18 起） | 只读查询；口径差异见 `docs/mc4-pit-calibre-map-20261216.md` |
| 金融输出边界 | 仅研究/流程演示，不构成个人投资建议；禁止「必然上涨/保证收益」绝对化表述；允许无合格标的/拒答 | 评测检查绝对化词与免责声明；拒答双面评测 |
| 隐私/PII | 日志脱敏；不记录 cookie/token/凭据值 | 所有脚本 key 只打长度/名字 |
| 许可/ToS | ⚠ 各平台条款/数据商用许可尚未逐条法务核验（未核） | 商业化/对外发布前须人工法务核验 |
