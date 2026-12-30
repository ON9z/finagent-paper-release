# Hugging Face Static Space 公测展示

> 国内访问优先看 `docs/modelscope-studio.md`。同一份 `dist/hf_space/`
> 可直接作为 ModelScope Static 创空间的内容。

本期只做**静态派生快照**：没有后端、没有登录、没有 API key、没有实时查询。
任何放上去的内容都视为公开可再分发。

## 构建

```bash
py -3.11 -m scripts.build_research_catalog
py -3.11 -m scripts.beta_snapshot
py -3.11 -m scripts.build_static_site
```

输出 `dist/hf_space/`。只读 `logs/research/panel/`；不连市场库、不跑策略、
不计算因子。构建后检查：

- `dist/hf_space/data/*.json` 只含白名单字段；
- `paper_catalog` 无 `positions/trades/tca/attribution`；
- `strategy_catalog` 无 `spec` 正文；
- 页面无 `C:\`、`D:/`、`8888`、`0.0.0.0`、secret；
- 总大小远小于 10MB；中文基础页与 `.en.html` 英文页都要在。

## 创建 Space

在 Hugging Face 新建 **Static Space**（public）：

- SDK: `static`
- 可见性: public（源码会公开；SPACE 的 HTML/JSON 都会被看到）
- 若需要源码私有，只能用 Protected（PRO），且应用仍公开

## 发布

```bash
huggingface-cli login
huggingface-cli upload <hf-user>/<space> dist/hf_space . --repo-type space
```

token 只放在 `HF_TOKEN` / 登录缓存，⛔ 不写进仓库、日志、页面。

发布前再次确认 Space 名称与 public 可见性；发布后打开公网 URL 检查：

- 页面可读、移动端不溢出；
- 每张卡片有 `as_of` / `generated_at` / 免责声明；
- 页面无内部端口、无 8888/8899/8900 链接；
- `data/*.json` 只有派生快照；
- 仓库文件列表无 DB/日志/secret。

## 数据边界

- 只发派生快照：选股 top10、预测、策略摘要、纸面账户汇总。
- 不发原始行情库、逐笔成交、因子原始值、内部路径。
- 数据源条款不允许公开展示的卡片，只在**本机**显示，HF 版删除。
- 明确写：paper research only、not investment advice、非实时、可能陈旧、
  WEAK_PASS 不是强策略、`paper_pending` 不是业绩。

## 回滚

删除 Space 文件或把 Space 转为 private；若发现 secret 泄漏，立即轮换。
