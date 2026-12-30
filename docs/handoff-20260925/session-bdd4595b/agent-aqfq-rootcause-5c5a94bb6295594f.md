# 分片报告：qfq-rootcause

> 队：session-bdd4595b
> 描述：Find qfq cross-code write root cause
> 分身文件：`agent-aqfq-rootcause-5c5a94bb6295594f.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

根因已定案并离线复现。核心结论：

## ① 根因：baostock 单例 socket「响应错位」（请求 B 拿到响应 A）
`baostock/util/socketutil.py::send_msg()` 三条要害：
- 协议**无任何请求↔响应配对字段**，唯一读完判据是「累积缓冲区尾部 == `<![CDATA[]]>\n`」；
- `recv()` 抛异常时 `except Exception` 吞掉并**返回 None**，而**该响应未读走的字节仍滞留在内核 socket 缓冲区**；
- `history.py` 里 `data.code = body_arr[7]` **确实带回真实代码**，但 `src/data/sources/baostock_client.py:173` 的 `_query()` **只看 `error_code`、从不校验 `rs.code`** ⇒ 静默入库。

**触发链**：baostock 响应迟到 → `recv()` 撞 30s `setdefaulttimeout` → `_query` 返空 → `backfill_qfq_daily.py:115` 的 `_fill()` **sleep 5s 重试同码**（迟到响应此刻到达、恰好正确）→ 重试那条响应继而滞留 → 被**下一只代码**的请求读走。

**⚠ 推翻了前序记忆的推断**：不是「已排序可交易列表 +1 下标偏移」。用 `rowid` 还原插入批次可见 `000665` 块(rowid 3103704-3104202) 与 `000668` 块(3104203-3104701) **首尾相接**——受害者就是循环里紧邻的下一个代码；「665→668 差 3」只是 000666/000667 无缺口被跳过造成的视觉间距。写者锁定 `backfill_qfq_daily.py`（决定性指纹：OHLCV **不 round**，而三条 tushare 路径全 `round(...,4)`）。

## ② 最小复现
`python -X utf8 logs/_probe_qfq_crosscode_rootcause.py` → `RESULT: REPRODUCED`。用真 `send_msg` + 真 `query_history_k_data_plus`，只替换假 socket，**离线、无网络、无写库**：请求 `sz.000668` 却得到 `rs2.code=='sz.000665'` 且 `error_code=='0'`。

## ③ 修复：推荐 (a)，且不需要联外网
同盘 `stock_daily_qfq_2018_tmp` 对 5 只受害 **499/499 行齐全**且是正确的自己那份（主表 `7.79` vs tmp `12.1033`）。**就地 UPDATE 那 9 个价格/量列，不 DELETE**（DELETE+INSERT 会按 `backfill_qfq_tushare.py:217` 记载的坑把估值列置 NULL）。幂等键 `(code,date)`，预期 2,485 行。
你问的等价性验证结果：**(a) 的 qfq 基准与受害自身邻行同基准，拼接处 r 差 0.00003%~0.0022%**（纯 rounding）⇒ 不造跳空。**(b) 按原描述不成立**——单取一个邻日 r 在 3/5 只上错 0.9~1.3%，因为除权日落在污染块内部；必须用 **(b') 逐日 adj_factor 比率**，它与 (a) 等价到 1e-5，可作独立复核。

## ④ 其它表
`stock_daily` **有同型污染**：`000748` 与 `000829` 在 44 天全字段(含 amount)逐字段相同（**方向未定**，建议独立立项）。其余 54 组里 4 对股票 + 6 对 ETF 经全字段二次核对 **0 命中 = 真实巧合**（只按 (close,volume) 报会把巧合报成污染）。两张 tushare 临时表与 `valuation_daily` 各 0 组。

## ⑤ 改动
仅 3 个新文件（`docs/evidence-20260919-qfq-rootcause.md`、`logs/_probe_qfq_crosscode_rootcause.py`、`logs/_probe_qfq_repair_equiv.py`）+ 记忆更新。**未改源码/测试/生产数据**（DB 主文件 mtime 仍为 12:34，早于我开工）。因零源码改动未跑 pytest，已在报告中说明。
