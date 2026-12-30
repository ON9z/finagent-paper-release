# 许愿式编程（Vibe Coding）研究轨

本目录是 `docs/mc4-vibe-coding-research-setup-20261218.md` 对应的可执行评测骨架。

## 定义
用户以自然语言描述愿望/应用需求 → agent 生成可运行应用 → 浏览器执行用户级测试计划 → 按失败反馈迭代修复；非一次性代码补全，非关键词 rubric。

## 文件
- `specs.jsonl`：12 个原创小型 web app 许愿任务（用户可见需求 + 隐藏 Playwright 检查）。
- `eval_vibe.py`：本地静态服务 + Playwright 无头浏览器执行检查，捕获 console/page error；所有检查通过且无页面错误判为 Pass@1。
- `fixtures/good.html` / `fixtures/bad.html`：评测器自测双向样本（好必绿、坏必红）。

## 用法
```powershell
C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe -X utf8 research/vibe_coding/eval_vibe.py --selftest
C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe -X utf8 research/vibe_coding/eval_vibe.py --task todo_basic --app path\to\index.html --out result.json
```

## 下一步
- 用同题同预算跑 base Qwen2.5-7B（单次/固定 agent 修复循环）与 DeepSeek agent 基线；
- 只有差距大且错误可学时，才考虑一次小规模 QLoRA 蒸馏/训练；否则只保留评测报告。
