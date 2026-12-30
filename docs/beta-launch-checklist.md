# FinAgent 公测启动清单

## 0. 硬前置（任一不过就不发布）

- [ ] 09:45 跑 `py -3.11 -m scripts.paper_preflight` 记录 baseline/内存/分钟线；
      09:30 后不再跑 pytest/pandas 重活。
- [ ] 09:50 `FinAgent_StrategyPaper` 真实运行；`verify_paper_fill` 判定
      `filled=true`：`sim_trades` 增量>0、`sim_positions>0`、
      `sim_orders.status='submitted'`、decision_id 前缀匹配。
      ⛔ 任务 rc 0 / `execution.ok` / `runs.jsonl` 记录都不算成交。
- [ ] 零成交时页面/API 显示 `paper_pending`，**不发布 HF、不称公测**。
- [ ] `run_paper_audit` 生成 TCA/风险/快照；`fill_equals_limit`/`slippage_modeled`
      如实；TCA 是模型记账，不是真实撮合。
- [ ] 8888 已从非 loopback 阻断（Windows Firewall inbound block），
      本机 `127.0.0.1:8888/api/health` 仍 200；无第二台设备时外部可达性
      标“未核”。
- [ ] 8899/8897/8900 仍 loopback-only。
- [ ] `.env`/`config/beta_gateway.secret`/`config/beta_invites.json`/
      `config/beta_api_keys.json` 不在版本库。
- [ ] `scripts.build_research_catalog` 生成 63 因子/4 策略版本/34 实验/5 账户；
      输出无绝对路径；缺失写 `status=error`，不写 `[]` 冒充空。

## 1. 网关

- [ ] `py -3.11 -m scripts.beta_setup --label <name>` 生成邀请码（只显示一次）。
- [ ] `py -3.11 -m scripts.beta_setup --api-key-label <name>` 生成只读 key。
- [ ] `py -3.11 -m scripts.beta_snapshot` 生成 `panel/beta.json`。
- [ ] `py -3.11 -m scripts.beta_gateway --host 127.0.0.1 --port 8900`。
- [ ] 未登录 `/` → `/login`；错误邀请码 401；正确邀请码 → dashboard。
- [ ] API key 正确 200；错误/过期/吊销 401；无 read scope 403。
- [ ] `/api/run_daily`、`/api/orders`、POST `/api/*` → 404/405；上游零请求。
- [ ] 非 allowlist `/api/whatever.json` → 404；`/api/v1/strategies/../../x` → 404。
- [ ] CSV 导出有 `Content-Disposition`、`X-Row-Count`、公式注入防护。
- [ ] cookie 篡改/过期 → 401；页面/日志无 secret/hash/绝对路径。
- [ ] `/health` 不含路径/git SHA/secret。
- [ ] 公网 IP 不可达；Tailscale/内网可达（若启用）。

## 2. 内容

- [ ] dashboard 显示 `WEAK_PASS`、`no_eligible`、`stale`、`as_of`。
- [ ] 预测卡显示 BSS/样本量；负技能不隐藏。
- [ ] 选股卡显示 `survivorship_bias`、`analyst_report_max_date`。
- [ ] 纸面卡显示的成交能在 `sim_trades` 找到。

## 2b. 静态站（ModelScope 优先 / HF 镜像）

- [ ] 国内公网优先用 ModelScope Static 创空间（`docs/modelscope-studio.md`）；
      HF 可用同一份 `dist/hf_space` 作镜像。
- [ ] `dist/ms_studio` 或 `dist/hf_space` 只含派生快照；无 DB/日志/逐笔/
      secret/绝对路径。
- [ ] 页面有 `as_of`/`generated_at`/免责声明；`live=0`、`WEAK_PASS`、
      `paper_pending`、`paper_ready:false` 如实显示。
- [ ] `data/paper_catalog.json` 无 positions/trades/tca/attribution；
      `data/strategy_catalog.json` 无 spec 正文。
- [ ] 用户已创建 public Static Space 并确认 Space 名称；发布前再次确认。
- [ ] 发布后公网 URL 可打开，无 8888/8899/8900 链接。

## 2b2. ModelScope Docker Studio

- [ ] `py -3.11 -m scripts.build_docker_bundle` 生成 `dist/ms_docker`。
- [ ] `ms_deploy.json`: `sdk_type=docker`, `port=7860`,
      `resource_configuration=platform/2v-cpu-16g-mem`。
- [ ] `Dockerfile` 内无 DB/日志/config/secret；只 COPY `app/`。
- [ ] Secrets 至少设置 `FINAGENT_BETA_SECRET`，以及 invite 或 API key 之一。
- [ ] 若要开放模型生成：只设 `FINAGENT_LLM_API_KEY`（可选 BASE/MODEL/限流）；
      ⛔ 不写进 `ms_deploy.json`、镜像或 README 值。
- [ ] `/builder` 页面与 `/static/builder.js` 不含 key；
      `/api/v1/builder/llm` 成功一次，同 key 第 11 次 429，删 key 重启后 503。
- [ ] 容器出网被阻断时记录 502/504 并降级为手动草稿，⛔ 不写成模型故障。
- [ ] 访客 BYOK：浏览器直连模型端点可用；网关日志无访客 key；
      不同 cookie 各自 10 次/小时。
- [ ] 本地用 `--from-env` 在 loopback 验证 API key 200、邀请码 302、
      `/api/v1/health` 200；⛔ 本地不绑 0.0.0.0。
- [ ] 平台容器只监听 `0.0.0.0:7860`；`/healthz` 200。
- [ ] 公开 URL 页面无 8888/8899/8900 链接、无 secret、无绝对路径。

## 2b3. UI / 双语

- [ ] 375 / 768 / 1440 三档无整页横向滚动；宽表在 `.table-wrap` 内滚动。
- [ ] 侧栏在手机变顶部导航；中英切换保留当前页/筛选。
- [ ] 所有页面有 `as_of`/`generated_at`、免责声明、状态徽标。
- [ ] 无内联 `<script>`、无外链、无 `style=`、无外部字体/图片；
      对话/生成页只加载同源 `/static/app.js` 与 `/static/builder.js`。
- [ ] 静态站同时存在基础页与 `.en.html`，语言链接互通。
- [ ] Docker bundle 含 `src/research/ui_kit.py` 与 `ui_presenters.py`。

## 2c. Notebook

- [ ] `notebooks/research_console.ipynb` 是模板，无 outputs，无 8888/0.0.0.0。
- [ ] 无 Jupyter 时用 `py -3.11 -m scripts.research_console`。
- [ ] `notebooks/*` 在 8888/8899/8900 均 404。

## 3. 回滚

- [ ] 停止网关进程（只关 8900，不动 8888/8899/8897）。
- [ ] 撤销邀请码：删除 `config/beta_invites.json` 对应 hash。
- [ ] 旋转 secret：替换 `config/beta_gateway.secret`，所有 cookie 失效。
- [ ] 吊销 API key：`scripts.beta_setup --revoke-api-key <id>`。
- [ ] HF：删除 Space 文件或转 private；若泄漏 secret 立即轮换。
- [ ] 若发现 8888 暴露，立即加防火墙 block 并通知用户。
