# ModelScope Docker 创空间（只读研究 beta）

本期把只读网关打成最小 Docker 镜像，跑在 ModelScope 创空间：

- 监听 `0.0.0.0:7860`（平台要求）；
- 只包含 stdlib 网关、`public_api`、脱敏后的 `panel/*.json`；
- ⛔ 不包含 `market_data.db`、`minute_bars.db`、logs、`.env`、config 凭据；
- 数据是构建时的快照，更新需要重新构建/部署；
- 平台会休眠；后台任务会暂停；磁盘不持久。

## 构建 bundle

```bash
py -3.11 -m scripts.build_research_catalog
py -3.11 -m scripts.beta_snapshot
py -3.11 -m scripts.build_static_site
py -3.11 -m scripts.build_docker_bundle
```

输出 `dist/ms_docker/`：

```text
Dockerfile
ms_deploy.json
README.md
.dockerignore
app/
  scripts/beta_gateway.py
  src/research/public_api.py
  panel/*.json
```

`ms_deploy.json`：

```json
{
  "$schema": "https://www.modelscope.cn/api/v1/studios/deploy_schema.json",
  "sdk_type": "docker",
  "resource_configuration": "platform/2v-cpu-16g-mem",
  "port": 7860
}
```

⚠ 当前官方 schema 的 `resource_configuration` 只列
`platform/2v-cpu-16g-mem` 与两档 xgpu；你给的
`platform/2v-cpu-8g-mem` **不在 enum 里**，直接提交会被 schema 拒绝。
如果你确认平台 UI 已提供 8G 档，可生成该值，但不要把它当默认：

```bash
py -3.11 -m scripts.build_docker_bundle --resource platform/2v-cpu-8g-mem
```

## 环境变量（ModelScope Studio Secrets）

不要把值写进仓库或镜像。进入创空间设置，添加：

| 变量 | 必填 | 说明 |
|---|---|---|
| `FINAGENT_BETA_SECRET` | 是 | 32+ 字节随机串，或 64 位 hex；cookie HMAC |
| `FINAGENT_BETA_INVITE_CODE` | 是* | 一个邀请码；启动时只存 SHA256 |
| `FINAGENT_BETA_API_KEY` | 是* | 一个 `fak_...` 只读 key；启动时只存 SHA256 |
| `FINAGENT_LLM_API_KEY` | 否 | 服务端模型 key（DeepSeek/OpenAI 兼容）；只在服务端使用，⛔ 不进镜像/页面/日志 |
| `FINAGENT_LLM_BASE` | 否 | 默认 `https://api.deepseek.com/v1` |
| `FINAGENT_LLM_MODEL` | 否 | 默认 `deepseek-flash` |
| `FINAGENT_LLM_LIMIT` | 否 | 每 key/IP 的模型调用限流，默认 `10,3600` |
| `FINAGENT_LLM_DAILY` | 否 | 进程内日调用预算，默认 `200` |
| `FINAGENT_LLM_CONNECT_SRC` | 否 | 允许浏览器直连的模型端点（CSP connect-src），默认 `https://api.deepseek.com https://api.openai.com` |

\* 至少给一个。多个邀请/多个 key 用
`FINAGENT_BETA_INVITES_JSON` / `FINAGENT_BETA_API_KEYS_JSON`。

生成 secret / invite / key 在本机：

```bash
py -3.11 -c "import secrets; print(secrets.token_hex(32))"
py -3.11 -m scripts.beta_setup --label ms
py -3.11 -m scripts.beta_setup --api-key-label ms-read
py -3.11 -m scripts.beta_setup --list-api-keys
```

只把生成的值填进 ModelScope Secrets；不要提交 `config/`。

访客自带 key（BYOK）：`/builder` 提供“用自己的模型 key”面板，key 只留在
浏览器内存，直接发往访客填的模型端点（需在该面板填 base URL，且端点要
支持 CORS）；服务端只收到模型输出，用 `/api/v1/builder/validate` 校验，
**不接触 key**。DeepSeek 已实测支持 CORS。其他端点需把 origin 加进
`FINAGENT_LLM_CONNECT_SRC`，否则会被 CSP 拦截（页面提示改用运营者 key）。

模型 key 说明：`/api/v1/builder/llm` 由服务端转发到模型服务商，
浏览器只拿到草稿 JSON；key 不写进响应、日志或 `/healthz`
（启动诊断只报 `llm_key_present: true/false`）。删掉该变量并重启后，
接口返回 503，手动草稿工坊不受影响。

## 发布

1. 登录 ModelScope，绑定阿里云账号并完成实名认证（Docker 创空间要求）。
2. 新建创空间，SDK 选 **Docker**，可见性 public 或 private。
3. 把 `dist/ms_docker/` 内容推到创空间 Git 仓库，或按页面
   “空间文件/空间内容”上传。
4. 设置上述 Secrets。
5. 点击发布/上线/深度重启；查看构建日志。
6. 打开 `https://modelscope.cn/studios/<user>/<studio>`，检查：

   - `/healthz` 200；
   - `/` 需要邀请码登录；
   - `/api/v1/health` 使用 `X-FinAgent-Key: fak_...` 200；
     ⚠ 平台占用 `Authorization` 头，Docker 创空间不要用 Bearer；本机仍可用。
     ⚠ 平台会把自己的 Bearer 注入 studio 子请求；网关只把 `fak_` 开头的
     Bearer 当应用 key，其余 Bearer 一律忽略并回落到 cookie。
     否则站内对话/设置会 401 `unauthorized_malformed`。
   - 页面有 `as_of`、`paper_pending`、`live=0`、`WEAK_PASS`；
   - 无 8888/8899/8900 链接。

## /mnt/workspace：能保数据，不能保进程

官方 Docker 创空间文档写得很清楚：

> 每次 Docker 创空间重启时，磁盘上默认写入的数据都会丢失。如果需要持久化
> 存储，您可以使用 `/mnt/workspace` 目录来存储数据。该目录挂载在一个持久化
> 卷上，这意味着写入此目录的数据将在重启后保留，但是当用户转移、重命名
> 创空间时数据仍会丢失。……`/mnt/workspace` 卷仅可在运行时使用，
> Dockerfile 构建阶段无法使用。

因此：

- ✅ **重启后数据还在**：放 `/mnt/workspace` 可以跨容器重启保留。
- ❌ **不解决休眠**：休眠时容器进程仍会停；`/mnt/workspace` 只保数据，
  不会让后台任务继续跑。
- ❌ **不解决后台任务暂停**：没有常驻调度器；唤醒后要重新触发。
- ❌ **不能放进 Dockerfile 构建**：构建阶段没有这个卷。
- ⚠ **转移/重命名创空间会丢**：不是跨 Studio 的共享盘。
- ⚠ **写权限未在本机验证**：当前镜像以 UID 1000 运行，ModelScope 是否把
  `/mnt/workspace` 挂成可写、属主是谁，要在平台上实测；不要默认它能写。

本期 Docker beta 是**只读快照**：`panel/*.json` 直接烤进镜像，不需要
`/mnt/workspace`。这样最简单，也不会因为持久卷权限/旧数据导致启动失败。

如果以后要“不重建镜像就更新数据”，才考虑：

1. 启动脚本把镜像内 `panel` 播种到 `/mnt/workspace/finagent/panel`；
2. 用版本文件判断镜像是否更新，更新时覆盖；
3. 或改用阿里云 OSS/外部数据库，别把 `/mnt/workspace` 当生产存储。

## 安全边界

- 镜像内无 DB、无逐笔、无 secret；secret 只从平台 Secrets 注入。
- 网关只读；POST 只允许 `/login`；`/api/run_daily` 等 404/405。
- `--cookie-secure` 在 HTTPS 平台下发 Secure cookie；本地 HTTP 不要开。
- `--trust-proxy` 读取 `X-Forwarded-For` 做限速键；只在平台反代后使用。
- 公开创空间的源码/文件可能被看到；`panel/*.json` 已脱敏。
- ⛔ 不把 `market_data.db` 或 `config/` 打进镜像。

## 本期不做

- 不做实时行情/实时交易；数据是构建时快照。
- 不做多租户；单实例、邀请码/API key。
- 不做常驻后台任务；ModelScope 休眠会暂停。
- 不做自动发布；构建和上线由操作者手动触发。

## 排错：创空间页 iframe 显示“拒绝连接”

ModelScope 的 `modelscope.cn/studios/...` 页面会用 iframe 嵌入
`https://<owner>-<repo>.ms.show`。网关默认 CSP 是
`frame-ancestors 'none'`，会明确禁止被 iframe 嵌入，浏览器就会显示
“拒绝了我们的连接请求”；直接打开 `.ms.show` 却正常。

Docker bundle 已默认放宽为：

```text
frame-ancestors 'self' https://modelscope.cn https://*.modelscope.cn
                https://modelscope.ai https://*.modelscope.ai
```

本地默认仍是 `'none'`。如果页面仍被拒，检查响应头：

```bash
curl -I https://<owner>-<repo>.ms.show/login
```

应看到 `Content-Security-Policy: ... frame-ancestors 'self' https://modelscope.cn ...`。
旧 bundle 需要重新上传并深度重启。

## 排错：`FINAGENT_BETA_SECRET missing`

容器已经启动并执行到 `beta_gateway.main()`，说明 Dockerfile/端口没问题；
是**运行时环境变量没有注入**。

1. 进入该创空间 → 设置 → **环境变量 / Secrets**；
2. 确认选的是 **运行时（Runtime）**，不是构建时（Buildtime）；
   官方文档写明 Docker 创空间 Beta 的构建时变量暂不支持；
3. 变量名必须一字不差：
   - `FINAGENT_BETA_SECRET`
   - `FINAGENT_BETA_INVITE_CODE` 或 `FINAGENT_BETA_API_KEY`（至少一个）
4. 值不要带引号、前后空格；secret 用 32+ 字节或 64 位 hex；
5. 保存后点 **深度重启 / 重新上线**，只刷新页面不会重新注入；
6. 看运行日志开头应出现（只打印是否存在，不打印值）：

```json
{"env_present":{"FINAGENT_BETA_SECRET":true,
 "FINAGENT_BETA_INVITE_CODE":true,
 "FINAGENT_BETA_API_KEY":true}}
```

若仍全是 `false`，是平台没有把变量传给容器；确认变量加在当前创空间、
当前副本，而不是另一个 Studio。若 secret 为 true 但仍报 too short，换 64 位 hex。

## 本机验收状态（2026-12-08）

- 本机**未安装 Docker**，所以没有执行 `docker build`；Dockerfile 只做了
  静态检查（CMD JSON、端口、无 DB/secret）。
- 已用同一份 `dist/ms_docker/app` 在 loopback 以 `--from-env` 启动：
  - `FINAGENT_BETA_API_KEY` → `/api/v1/health` 200；
  - `FINAGENT_BETA_INVITE_CODE` → `/login` 302；
  - 页面/API 读取 bundle 内 `panel/*.json` 正常。
- ModelScope 平台构建、休眠、公网 URL 仍需账号/实名/secrets 后实测。

## 上线硬闸

仍必须先满足：

- `scripts.verify_paper_fill --date 2026-12-08` 判定 `filled=true`；
- 8888 非 loopback 阻断已生效；
- bundle 扫描无绝对路径/secret/DB/逐笔；
- 用户确认创空间名称与 public/private 可见性。

未成交时只构建 bundle，不部署。
