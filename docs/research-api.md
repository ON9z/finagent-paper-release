# FinAgent 只读研究 API v1

本 API 只在**本机网关** `127.0.0.1:8900` 提供；它不是 HF 静态站的一部分，
不代理 `8888`，不写库、不下单、不接受任意 SQL。

## 认证

两种方式，互不替代：

- 浏览器页面：邀请码登录后拿 `finagent_beta` cookie（HttpOnly / SameSite=Lax）。
- 本机程序化：`Authorization: Bearer fak_...`。
- ModelScope Docker 创空间：**不要用 `Authorization`**（平台占用该头），改用：

```http
X-FinAgent-Key: fak_...
```

网关同时接受这两种头；平台环境下优先用 `X-FinAgent-Key`。

生成 / 查看 / 吊销：

```bash
py -3.11 -m scripts.beta_setup --api-key-label reader --api-key-expires 2027-01-08
py -3.11 -m scripts.beta_setup --list-api-keys
py -3.11 -m scripts.beta_setup --revoke-api-key <id>
```

只存 SHA256；key 只打印一次；`revoked=true` 或过期后立即 401；没有 `read`
scope 返回 403。

## 数据新鲜度

每个响应带 `as_of` 与 `generated_at`；`paper_status=pending/skipped` 表示
最新纸面运行没有可确认成交，**不是业绩**。`WEAK_PASS` 不是强策略。

## 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/v1/health` | catalog 状态与计数；不含路径/secret |
| GET | `/api/v1/factors?q=&state=&limit=&offset=` | 因子目录（61 library + 2 registry-only） |
| GET | `/api/v1/strategies` | 策略名/版本/状态/verdict |
| GET | `/api/v1/strategies/<name>` | 最新版本详情 |
| GET | `/api/v1/strategies/<name>/<version>` | 指定版本 + spec（哈希校验） |
| GET | `/api/v1/experiments?verdict=&family=&limit=&offset=` | 实验台账 |
| GET | `/api/v1/selection?date=YYYY-MM-DD` | 选股产物（日期白名单） |
| GET | `/api/v1/forecast?horizon=1\|5\|20` | 预测产物 |
| GET | `/api/v1/paper/accounts` | 纸面账户汇总 |
| GET | `/api/v1/paper/accounts/<account>` | 该账户持仓/成交/TCA/归因 |
| GET | `/api/v1/export/<resource>.csv` | 见下 |

`limit` 1..500；`offset>=0`。路径参数只允许 `[A-Za-z0-9_.-]{1,64}`；
版本 1..999；穿越/反斜杠/盘符/NUL 返回 404。

## CSV 导出

资源：`factors`、`strategies`、`experiments`、`selection`、`forecast`、
`paper_trades`（必须带 `account=`）。响应带
`Content-Disposition: attachment`、`X-Row-Count`；字符串单元格做公式注入
防护，数值（含负数）不改写。

```bash
# 本机
curl -H "Authorization: Bearer fak_..." \
  "http://127.0.0.1:8900/api/v1/export/factors.csv"

# ModelScope Docker 创空间
curl -H "X-FinAgent-Key: fak_..." \
  "https://<REDACTED_HOST>-finagent.ms.show/api/v1/health"
```

## 错误

`400 bad_request/bad_pagination/bad_version/bad_horizon/bad_account`、
`401 unauthorized_*`、`403 unauthorized_scope`、`404 not_found/*_missing`、
`409 spec_unavailable`、`429 rate_limited`、`503 catalog_missing`。
错误响应不回显内部异常或绝对路径。

## 速率限制

登录 5/分/IP；API 60/分/IP；每个 key 120/分。超限 429。

## 不做

- 不开放写、下单、调度启停、自由 SQL。
- 不返回原始行情库、逐笔数据、私有路径、secret。
- 不把静态 HF 站的公开 JSON 说成“有 API key 的 API”。
