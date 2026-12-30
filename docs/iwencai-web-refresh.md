# 问财网页 membership 刷新（人工，约 10 分钟）

问财网页版的「全部A股 + 所属概念」表是**当前最干净的 THS membership**；
但网页导出限 **100 条 / 2 次/天**（更大要专业版），所以走**逐页抓取**。

## 1. 打开并登录
- 地址：`https://www.iwencai.com/screener/result?w=%E5%85%A8%E9%83%A8A%E8%82%A1%20%E6%89%80%E5%B1%9E%E6%A6%82%E5%BF%B5&querytype=stock`
- 用手机号/微信/QQ 登录（浏览器会话可复用）。

## 2. 抓取
- 页面底部把每页改成 **100 条**（5,585 只 ⇒ 56 页）。
- 在浏览器控制台/`$B js` 里逐页执行：

```js
(() => {
  const rows = [...document.querySelectorAll('table tbody tr')]
    .map(tr => [...tr.cells].map(td => td.innerText))
    .filter(r => r.length >= 10);
  return JSON.stringify(rows);
})()
```

- 点「下页」；每页存一个 JSON（`page_N.json`）。页面显示的 `所属概念`
  是完整文本（DOM 里不截断）。
- 合并所有页，按行首序号去重，得到 **5,585 行**（序号 1..5585 无缺号）。

## 3. 入库
```bash
python -X utf8 scripts/import_ths_web_membership.py \
  --date 2026-12-07 --input logs/iwencai/2026-12-07/rows.json
```
- 导入器按 375 个 akshare 同花顺概念名 + 新 `*概念` 过滤（去掉行业/属性/地域）；
- 写入 `ths_web_membership_snapshot`，同日重跑幂等。
- 若 akshare 取概念名失败，可先导出概念名 JSON 再 `--concepts <file>`。

## 4. 验收
- `python -X utf8 -m scripts.run_daily_digest --date <date>` 的第 9 项
  `concept_membership_freshness` 应显示 `iwencai_web fresh`。
- `python -X utf8 -m scripts.run_market_structure --date <date>` 的概念块
  `source=iwencai_web`、`mapping_as_of=<date>`。
- 超过 **5 个交易日**未刷新，雷达会自动回退东财 slist，并在日报记 `degraded`。

⚠ 这是人工快照；日更由 `FinAgent_EMBoard_Daily`（03:00，东财 slist）负责。
两套板块名是**不同分类法**（THS vs 东财），⛔ 不要合并成一个题材宇宙。
