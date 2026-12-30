# 阿里魔搭 ModelScope 创空间公测

## 结论

可行，而且对**中国大陆访问**比 Hugging Face 更合适。

但要把两种形态分开：

- **Static 创空间**：免费，支持纯 HTML/CSS/JS；公开地址形如
  `https://modelscope.cn/studios/<user>/<studio>`。本期推荐。
- **Docker 创空间**：可跑自定义服务，社区资料称免费 CPU 为 2vCPU/16GB；
  但应用会休眠、后台任务暂停、磁盘不持久。容器模式与最小镜像已单独实现，
  见 `docs/modelscope-docker.md`（本期仍只在构建/验收阶段，不自动发布）。
- **Notebook**：免费 8C32G 是开发环境，不是可对外的服务器；不要拿它做公测。

## 复用现有静态站

不需要改代码。`scripts.build_static_site` 的输出已经是相对路径：

```bash
py -3.11 -m scripts.build_research_catalog
py -3.11 -m scripts.beta_snapshot
py -3.11 -m scripts.build_static_site --out dist/ms_studio
```

`dist/ms_studio/index.html` 必须在发布根目录；`style.css`、`data/` 与它同级。
不要上传 `market_data.db`、`minute_bars.db`、`logs/`、`.env`、`config/`。

## 发布

1. 登录 ModelScope，绑定阿里云账号并完成实名认证（平台要求）。
2. 新建 **创空间**，SDK 选 **Static**，可见性选 public；名称先定
   `finagent-research` 之类。
3. 把 `dist/ms_studio/` **里面的内容**上传到空间根目录，确保
   `index.html` 在根目录。
4. 部署，打开公开地址检查移动端、`as_of`、免责声明。
5. 首次发布前再次确认 public 可见性；源码/HTML/JSON 都会公开。

官方也提供 `ms-studio-deploy` Skill / ModelScope CLI；本机当前未安装
`modelscope` 包，所以本期按 Web 上传，不引入新依赖。

## 数据边界

与 HF 相同：只发派生快照。

- 发：选股 top10、预测、策略摘要、纸面账户汇总。
- 不发：原始行情库、逐笔成交、因子原始值、内部路径、secret。
- `paper_catalog` 不含 positions/trades/tca/attribution；
  `strategy_catalog` 不含 spec 正文。
- 公开空间可能被索引/复制；发布即接受这一点。

## 与 HF 的取舍

| 维度 | ModelScope Static | HF Static |
|---|---|---|
| 国内直连 | 好 | 常需代理 |
| 免费静态 | 是 | 是 |
| 公开地址 | `modelscope.cn/studios/...` | `huggingface.co/spaces/...` |
| 动态 API/API key | 静态不支持 | 静态不支持 |
| Docker 免费 CPU | 2vCPU/16GB（社区资料） | 免费 CPU 据资料已要求 PRO |
| 休眠/持久化 | 会休眠；静态无后端 | 同样不适合常驻 |

**建议**：国内公测优先 ModelScope Static；HF 可作为同一份
`dist/hf_space` 的镜像，但不是必须。

## 上线硬闸

仍然必须先满足：

- `scripts.verify_paper_fill` 判定 `filled=true`；
- 8888 非 loopback 阻断已生效；
- 静态站扫描无绝对路径/secret/逐笔；
- 用户确认 public 可见性与空间名称。

未成交时只本地预览，不上传 ModelScope。
