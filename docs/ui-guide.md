# FinAgent 研究台 UI 指南

## 定位

浅色数据台：固定侧栏、KPI 条、卡片、可横向滚动的数据表。
目标不是“官网落地页”，而是让研究员在桌面和手机上快速扫读状态、因子、
策略、纸面账户与预测。

## 约束

- 只使用 `src/research/ui_kit.py` 的 CSS；网关 `/static/app.css` 与静态站
  `style.css` 是同一份字符串。
- 无 JavaScript、无 CDN、无外部字体、无图片。
- 内联 SVG 只用于导航/品牌图标；无 emoji 图标。
- 所有动态值由调用方清洗后传入；`ui_kit` 不做静态脱敏。
- 不使用 `style="..."` 内联样式（CSP 为 `default-src 'self'`）。

## Tokens

| Token | 值 | 用途 |
|---|---|---|
| `--bg` | `#F4F7FB` | 页面底色 |
| `--surface` | `#FFFFFF` | 卡片/表格 |
| `--ink` | `#0F172A` | 正文 |
| `--muted` | `#64748B` | 辅助文字 |
| `--line` | `#E2E8F0` | 1px 边框 |
| `--primary` | `#1E40AF` | 主色/链接 |
| `--accent` | `#D97706` | 强调（只做 accent，不做小字正文） |
| `--ok` / `--warn` / `--bad` | `#047857` / `#B45309` / `#B91C1C` | 状态 |
| `--radius` | `12px` | 卡片 |
| `--font-sans` | system + CJK fallback | 正文 |
| `--font-mono` | JetBrains Mono/Cascadia/Consolas | 数字/代码 |

## 布局

- 桌面：`248px` 侧栏 + 主内容 `max-width: 1440px`。
- `<=1100px`：KPI 两列，主内容两栏变单栏。
- `<=960px`：侧栏变顶部横向导航；`<=640px`：KPI 两列、表格内部横向滚动。
- 所有宽表包在 `.table-wrap`；页面本身不横向滚动。
- 5 列以内用 `.data-compact`（自适应），6 列以上用 `.data-wide`（可滚动）。

## 组件

- `kpi`：标签、等宽数字、提示行、`default/ok/warn/bad` tone。
- `card`：标题、副标题、正文；正文由调用方构造。
- `badge`：文字 + 点，不靠颜色单独传达；数据枚举附原值。
- `table`：caption、`scope="col"`、数字右对齐、`table-wrap`。
- `callout`：info/warn/bad/ok。
- `details`：原生折叠，用于 spec/gates，不引入 JS。
- `lang_switch`：网关 `/lang/<zh|en>?next=...`；静态站 `.en.html` 对应页。

## 中英切换

- 默认中文；优先级 `?lang` → `finagent_lang` cookie → `Accept-Language` → 中文。
- UI 文案、表头、状态词、空态、免责声明全部双语。
- **数据描述/策略 note 保留原文**；英文页标注 `Source text (zh)`。
- 数据枚举（`validated`/`WEAK_PASS`/`dead` 等）保留原值并附译名。
- 网关语言 cookie：本机 `SameSite=Lax`；容器 `SameSite=None; Secure;
  Partitioned`，适配 ModelScope iframe。
- 静态站生成基础中文页 + `.en.html` 英文页，共享 `style.css`/`data/`；
  英文页导航指向对应 `.en.html`，不落回中文。

## 页面

- 对话：左栏 + 消息流 + composer + 右侧产物面板；catalog 只读问答，
  引用卡片可点入详情页；最近 20 轮只存 localStorage。
  回答语言跟**提问文字**：中文或中英混合 → 中文，英文词后带 `（原词）`；
  纯英文 → 纯英文。界面语言不决定回答语言。
  生成也统一在对话：输入“生成一个…策略 / 设计一个新因子 / 新策略”，
  按意图路由；产物进右侧面板，可下载 JSON（spec 可转手动工坊）。
  左栏有会话列表（本浏览器，最多 12 个）：当前为空时点“新对话”不新建，
  全站只保留一个空会话；条目 hover 出现 `⋯` 菜单：置顶/取消置顶、
  行内重命名、删除（二次确认），删光自动回到一个空会话；
  生成草稿后标题自动改为产物名（手动改名后不再覆盖）；
  产物面板可收起；
  输入区下方显示“模型：我的 key / 运营者 key / 未配置”。
- 总览：状态条、4 KPI、选股/预测 top10、digest 检查、策略/纸面/目录摘要。
- 工作流 `/workflow`：只读议程/工件/A 股硬约束审计。
- 智能体 `/agents`：只读团队表（波次/权限/关键角色）、同步点、最新决策链
  （PM 提案 → 挑战 → 风控 → 合规 → 执行）、最近决策、产物/教训/订单投影；
  shadow/paper，公网不触发 Agent，`REJECTED` 不读成成交。中文页枚举
  只显示中文，原始键名放在悬停 `title` 中，便于审计。
- 实时：counts KPI + age + 最近告警表；缺文件显示“缺失，不等于安静”。
- 预测：h1/h5/h20 三个 tab；未成熟的 horizon 只显示状态与原因，不给分数。
- 实验：34 条台账，按判决/机制族筛选；FAIL 如实显示。
- 手动工坊 `/builder`：选因子/权重/参数 → spec v2 草稿；导航“生成”直达，
  顶部有只读工作流图（因子→打分→组合→执行→基准）。
- 设置 `/settings`：访客 BYOK（端点/模型/key），key 只存本标签页、
  直连模型端点，不发送到本站。
- 因子：状态 chips、搜索/状态筛选、可滚动表格。
- 策略：版本卡片（verdict、DSR/PBO/Rank IC、paper_ready）。
- 策略详情：指标网格、gates 表、spec `<details>`、净值曲线未存储提示。
- 纸面：账户表、paper_pending banner。
- 纸面详情：风险/TCA/归因指标卡、持仓/成交表。
- 研究：本地 notebook 说明；不代理、不启动 kernel。
- 关于：范围、数据源、免责声明、静态站边界。
- 登录：品牌 + 邀请码表单 + 语言切换。
- 404：品牌化错误页。

## 验收

- 375 / 768 / 1440 三档无整页横向滚动。
- 所有页面有 `as_of`/`generated_at`、免责声明、状态语义。
- 无 `<script>`、无外链、无 `style=`、无外部字体。
- 中英切换保留当前路径/筛选。
- Docker bundle 含 `ui_kit.py`、`ui_presenters.py`、`catalog_qa.py`。
- 只有对话页加载同源 `/static/app.js`；静态站不生成 chat/realtime 页。
