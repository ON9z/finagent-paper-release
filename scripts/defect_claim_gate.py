# -*- coding: utf-8 -*-
"""缺陷断言闸门 —— Stop 钩子：报告里出现「缺陷/故障/停摆/失效/死代码」类断言时，
强制要求报告里同时出现「设计文档已查」的**证据标记**，否则拦一次。

存在理由（用户 2026-09-18）:
  我的自检卡第 4 问就是「报『缺陷』前查过 注释/配置/设计文档 三处吗？」——
  **我写了它，然后在同一天没执行它**：把「猎豹交易窗口只有 09:30-10:00 + 14:30-15:00」
  这个**写在 docstring 里的设计**，报成了「⚠⚠ 已核实 —— 正在发生的生产问题：扫描停摆 3 小时」。
  这是同款错第 4 次（D4 死区 / _gate4_pbo / _redeploy_cash / 猎豹窗口）。
  ⇒ 用户要求：**接入 Stop 钩子强制执行，不许写完就发**。

⚠⚠ **能力边界（用户 2026-09-18 追问「提醒 vs 验证」后已升级）**：
  纯「检查标记字串」的闸门只能防「忘了」，防不了「假装做了」。故本脚本做**两个层次**：

  ① **提醒层**（拦一次）：报告有缺陷断言但无「设计文档已查」⇒ block。
  ② **半验证层（机械可查，非声明）**：解析报告里所有 `路径:行号` 引用，
     **打开那个文件的第 N 行、取出原文**，检查该行内容是否**也出现在报告里**。
       不出现 ⇒ 报告引用了某行却没展示它的内容 ⇒ **告警「引用未经核对/可能是装饰性引用」**。
     ⇒ 这一层**不可用「写个标记」绕过** —— 要么真去读那行并粘进来，要么被点名。

  **⇒ 仍不是完整验证**：我可以粘一行**无关的**真实内容充数。
     完整的验证需要「所引行必须与『我在断言的那个功能』相关」，那需要语义判断，超出脚本能力。
     **⇒ 定性：提醒 + 引用核对 = 半验证。** 请勿高估，也不要因为它存在就免掉人的判断。

设计: 纯读、零网络、零 DB；状态文件保证**每个子闸每会话最多拦 3 次**（防 stop-loop）。
      ⚠ 09-21 前是「每会话只拦一次」—— 在长会话里等于**后半程无闸**（见 MAX_FIRES_PER_SESSION）。
      ⚠⚠ 2026-09-23 订正（总账 A23）：原写「**每会话最多拦 3 次**」—— **不准**。
        计数键实测是 `session + ":" + 子闸名`（`:freeze` / `:uniq` / `:absence`），
        而**主缺陷闸用的是裸 `session`** ⇒ 共 **4** 个独立键，每个 3 次 ⇒ **上限 12 次**。
        ⚠ 总账 A23 当时写「三个子闸合起来最多 9 次」—— 它**漏了第 4 个**（裸 session）。
        ⇒ 教训：**转述计数类断言前必须复算**（准则 02）。
用法: python scripts/defect_claim_gate.py        # 从 stdin 读 Stop 钩子 JSON
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PROJ = Path(__file__).resolve().parent.parent
STATE = Path(tempfile.gettempdir()) / "finagent_defect_gate_fired.json"
# ⭐ 决策记录（放行 + 拦截都记）—— 账本 A27 的已裁决第一步（见 _record_decision 的说明）。
# ⚠ 它**只记录、不改判定**；⚠ 放 `logs/`（运行时日志，不是交付物）。
# ⭐⭐ 2026-10-14（账本 `A27`③ · S1 片已授权）：把**生产**判定日志单独认出来 ——
#   `_record_decision` 只对【它】拒收非 hex 形状的 session（见 `_is_real_session`）。
_PROD_REC_PATH = PROJ / "logs" / "defect_claim_gate_decisions.jsonl"
_REC_PATH = Path(os.environ.get("FCG_REC_PATH") or _PROD_REC_PATH)
_REC_KEEP = 4000

# 「我断言这是缺陷」的触发词
_CLAIM = ("缺陷", "故障", "停摆", "失效", "死代码", "死分支", "坏了", "异常停",
          "生产问题", "正在发生的问题")
# 「我查过设计意图」的标记（任一即可）
_QUIT = ("设计文档已查", "docstring 已查", "docstring已查", "注释已查",
         "设计如此", "有意设计", "by design", "确认是设计")
# ★ 09-19 新增：**第四处 —— 记忆库**。原「三处」漏了它，代价是整整一天。
#   事故（09-19）：我宣布「ETF 在免费源里只有 baostock 一条路」，依据是**只测了 tushare 一个源**；
#   而记忆 `finagent-data-sources` 白纸黑字写着**至少四条**（baostock/腾讯/Sina/akshare）+ 一条
#   显式 fallback 链 `src/data/sources/source_chain.py`。⇒ 用户点破：「你的认知不全」。
#   根因：我把「查注释/配置/设计文档」当成了穷尽，**而项目 323 个记忆文件里全是答案**。
_QUIT_MEM = ("记忆库已查", "memory 已查", "已查记忆", "已查 memory", "记忆已查")
# ★ 09-19 新增：「唯一性 / 穷尽性」断言 —— **最典型的「只查了一处就下全域结论」**。
#   （与 `work-style-silent-drop-confident-total` 同族：在自己恰好取样的那个维度上，报一个自信的全域数。）
#   ⚠⚠ **必须用正则，不能列字面短语**（09-19 自证时当场踩到）：
#   真实措辞是「ETF **只有 baostock 一条**路」—— 中间夹着变量，
#   而字面表里的「只有一条」**永远命中不了**。**这就是「守形状不守类别」本身。**
_CLAIM_UNIQUE_RE = re.compile(
    r"只有[^。；\n]{0,16}?一条"        # 只有 baostock 一条路
    r"|唯一的?[来路源选]"              # 唯一的来源 / 唯一的路
    r"|唯一能[取拉买]"
    r"|单源"
    r"|无其他(?:源|路|选择)"
    r"|没有其他(?:源|路|选择)"
    r"|仅此一条"
    r"|唯一可用"
)
# ★★ 09-21 新闸（**这条以前只写在消息里，没有任何代码执行它** —— 见下方 main() 注释）：
#   「断言某进程**卡住/不干活**」必须**先有 py-spy 证据**。
#   `_CLAIM` 里**一个冻结词都没有**，所以这一族断言过去**从不触发闸门**。
#   ⇒ 实测 `scripts/_probe_gate_freeze_vocab.py`：「daemon 冻结 / 进程卡死 / 假死 /
#     不干活 / 空转 / 无响应 / hang / frozen」**9 条全不命中**。
#   ⚠ 中英分开写：中文不用词边界；ASCII 词加 `\b` 免得在 `hangar`/`unstuck` 里误命中。
_CLAIM_FREEZE_RE = re.compile(
    r"卡死|冻结|僵死|假死|不干活|空转|无响应|失去响应|毫无反应"
    r"|\bhang\b|\bfrozen\b|\bfreeze\b|\bstuck\b|\bunresponsive\b",
    re.IGNORECASE,
)
# ⚠⚠ 2026-09-21 修（**本闸第一次真实误报，由它自己产生**）：
#   我在一份报告里写了「反复核对 P1 是**空转**」—— 意思是「白做功」，
#   **与「某进程在空转」毫无关系**，却被本闸按「进程空转」拦下。
#   ⇒ 根因：`空转 / 无响应 / 僵死` 这几个词**有非进程义的日常用法**，
#     而 `卡死 / 冻结 / 假死 / 不干活` 没有。
#   ⇒ **判据要守「类别」（在讲一个进程），不能守「形状」（出现某个词）**：
#     歧义词**必须同时有「进程主语」**才算命中。
_CLAIM_FREEZE_AMBIG = re.compile(r"空转|无响应|僵死|冻结|\bfreeze\b")
# ⚠⚠ 2026-09-29 第八次真实误报（**同一个病的【第二半】：英文动词那侧没跟着改**）：
#   我写分类器前的过渡语里说「**freeze the definition** + 一条出 JSON 的命令」——
#   那是 **spec/feature freeze** 的义（"**定下来不许改**"），与「某进程冻结」毫无关系，
#   且 ±30 字符内**没有任何进程主语** ⇒ 按当时判据**无条件命中** ✓
#   ⇒ ⭐ 根因：`:109-110` 那条注释把「冻结」移进歧义表，理由是
#     「`frozen` 在英文里几乎没有『固定参数』的用法」——
#     ⛔ **那句对【形容词 `frozen`】成立，对【动词 `freeze`】不成立**：
#     英文工程语里 `freeze the spec/API/definition` 是**标准说法** ✓
#   ⇒ ⭐ 判据：**同一个词义在两种语言里出现时，歧义处理必须【两边都做】**
#     （准则 17：半个修复比没有修复更误导 —— 它看起来已经治过了）✓
#
# ⛔ **故意【不】把 `frozen` 加进歧义表**（⚠ 这是有意的取舍，不是漏了）：
#   `"frozen": true`（liveness/jsonl 字段）**正是本闸要抓的那类断言**，
#   而它 ±30 字符内**通常没有** `进程/server/pid` 这类词 ⇒ 若把它加进歧义表，
#   ⛔ **本闸会对它自己的主目标失明**（假阴性 —— 阻断型守卫最危险的方向）✓
# ⚠ **尚未加、也尚未量的同族成员**：`\bstuck\b` / `\bhang\b`（⚠ 它们也有「我被一个问题卡住」的日常义）。
#   ⛔ **不凭推想加**（那会把闸一点点掏空）—— ⭐ **等一条【实测的】误报样本再加** ✓
# ⚠⚠ 2026-09-23 第七次真实误报（**「冻结」在中文工程语境里【两义】**）：
#   我在讨论设计时说「**冻结**预注册窗口」「**冻结**该参数的阈值」—— 意思是"**固定下来不许改**"，
#   与「某进程冻结」毫无关系，却被拦住、要求 py-spy 证据。
#   ⇒ 实测复现（三条全中）：`冻结预注册窗口` / `冻结该参数的阈值` / `预计冻结时间` → 全被命中。
#   ⇒ 判据与 `空转` **同类**：**该词有非进程义** ⇒ **必须同时有「进程主语」才算命中**。
#   ⚠ 而 `冻结` 原被当**无歧义词**（与 `卡死/假死` 一类）—— 那是**中英差别**：
#     `frozen` 在英文里几乎没有"固定参数"的用法，**而中文的「冻结」有**（冻结预算/冻结版本/冻结窗口）。
# 歧义词附近多大范围内出现「进程主语」才算命中（字符数）。30 覆盖「daemon 空转」这类同句用法，
# 又让「引用源码里的正则字面量」与最近的「进程」隔开（实测相距数百字符）⇒ 消掉误报。
_FREEZE_PROXIMITY = 30
_FREEZE_SUBJECT = re.compile(
    r"进程|线程|daemon|服务|\bserver\b|web_server|pid|watchdog|后台|子进程",
    re.IGNORECASE,
)
# 参考「路径:行号」的证据引用（比裸 ✅ 难伪造）
_REF = re.compile(r"[\w/\\.-]+\.(?:py|bat|ps1|json|md|toml|yaml|yml):\d+")
# 冻结族断言的**必需证据**。⚠⚠ 09-21 当天先写成「报告里出现字符串 `py-spy`」——
#   **那就是我刚刚修掉的那个病（标记闸）的翻版**：实测「我没跑 py-spy」「py-spy 未安装」
#   「我打算明天跑 py-spy」**全部放行**。⇒ 用一句话就能满足的判据 = 没有判据。
#
#   ⇒ 收紧成**证据形状**，并且**先拿真实输出校准**（`instrument-calibration-first`）：
#     本机跑 `py-spy dump --pid 27500` 的真实格式是
#         Thread 13236 (idle): "MainThread"
#             serve_forever (socketserver.py:233)
#             run_server (src\web_server.py:2884)      ← 帧 = 函数名 (路径:行号)
#     ⇒ 真证据**必然含 `路径:行号` 帧**（正好是既有的 `_REF` 形状），而「提到工具名」不含。
#   ⇒ 判据：**同时**要求 ① 工具名 `py-spy` ② 至少一个 `路径:行号` 帧。
#     ⚠ 仍不是完整验证（我仍可粘一个无关的 `x.py:1` 充数）——**但一句话绕不过去了**。
#     ⚠ 故意**不**接受「未安装」类豁免：本机 0.4.2 实测存在（watchdog.bat:24 同款路径）。
_FREEZE_EVIDENCE = "py-spy"

# ★★★ 2026-09-23 新闸：**「存在性 / 能力」否定**（第三次同族事故后加，用户指示"病发三次就治病"）。
#   **三次实测事故（同一天）**，三处措辞**全部逃过当时所有闸门**（实测 10/10 不命中）：
#     ① 「itick **停更**」/「不过期」—— 用户 09-19 已告知到期，而仓内**五处**二手口径把它压过；
#     ② 「MiMo 训练 Qwen3.5 **一手来源不支持**」—— 我**搜错了目标**（去查 Qwen 的发布博客）；
#     ③ 「本项目**不训练模型**」—— 把「某用途被关闭」读成「没有能力」（实测 `src/ml/` 有完整 torch 链路）。
#   ⇒ **共同形状**：**从一个不完整的来源推出全域否定，且没去查那个能决定结论的地方。**
#   ⚠⚠ **必须收窄（校准过，别凭感觉定）**：中文「没/缺/不能」太常见 ——
#     宽版在我自己 4,073 条消息里命中 **1,070 处**（最高频 `不能`382 / `不会`228，
#     **全是情态动词误报**）⇒ 本闸**只收**「不存在 / 没有能力 / 未找到 / 已死 / 停更」这一族。
#   ⚠ 我一度**照冻结闸加了个"附近要有对象主语"的要求** —— **那是从别处搬来的类比，实测不成立**：
#     加主语后在同语料上 4.6%（255 处），去掉后 8.8%（501 处）；而**去掉后新增的命中里多数正是要抓的**
#     （「已停更 10 天」「28 项目录中不存在」「`.env` 从未被提交」「不过期」）。
#     ⇒ 冻结闸需要"主语"是因为 `空转/无响应` **有日常义**；而 `不训练/未找到/已死/停更` **没有**。
#     ⇒ **去掉该要求**（且有 `MAX_FIRES_PER_SESSION` 兜底，不会刷屏）。
_CLAIM_ABSENCE_RE = re.compile(
    r"不训练|没有训练|没有能力|没有(?:任何)?(?:调用方|消费者|生产者|写者)"
    r"|不存在|不支持|不适用|不过期|不再更新|从未被|从来没有|一个都没有"
    r"|找不到|未找到|未接线|未登记|查无|已死|死亡|停更",
    re.IGNORECASE,
)
# ⚠ **出口不是魔法短语**（照冻结闸的教训：「用一句话就能满足的判据 = 没有判据」）：
#   要的是**出示查过之处** —— `路径:行号`（复用 `_REF`）或一个明确的**搜索面**。
#   ⚠ 诚实边界：这仍可能被"贴一个无关的 src/"糊过去 ⇒ **它是提醒闸不是验证闸**
#     （与既有那道闸在 settings.json 里的自述一致）。但今天三个错里，只要被逼写一句
#     "查过 src/"，**我当场就会去看** —— 这就是它的全部价值。
# ⚠⚠ **2026-09-28 订正：量词挪出本表 + 改成【邻近绑定】** —— 本闸曾有一个**自满足洞**。
#   事故（本笔一手实测，喂靶当场抓到）：原表里含裸量词 `代码面|全仓|整个仓`，
#   而**「全仓 X 从未接线」这类断言，其【对象】就是那三个词** ⇒
#   ⭐ **断言自己把闸喂饱了** ⇒ 最危险的那种（未枚举的全域否定）**恰好被放行**。
#   实测（`logs/tmp/_probe_absence_exit.py`，4 样本双向）：
#     「…不存在 —— 全仓从未接线」      原表 ⇒ 出示过=True ⇒ **放行** ⛔
#     「…不存在 —— 也没有任何调用方」  原表 ⇒ 出示过=False ⇒ 拦 ✅
#   ⭐ **为什么它一直没被发现**：`scripts/_feed_absence_gate.py` 的**正负样本都把量词
#     放在【证据位】**（「查过 src/ 与 scripts/ 全仓」），**没有一条把它放在【断言位】**。
#   ⇒ 修法 = **邻近绑定**：量词必须紧邻一个**查询动作**才算证据（沿用本仓同日两次用过的形状）。
#     实测爆炸半径（真语料 = 我自己 1473 条含否定断言的 assistant 块）：
#       去量词版 会新拦 16 条（2.1%）· **邻近绑定版 15 条（1.9%）** 且**保留**合法形态 ⇒ 取邻近版。
_QUIT_SRC = re.compile(r"src/|scripts/|memory/|docs/|记忆库")
_QUIT_QUANT = re.compile(
    r"(?:扫|查|搜|grep|遍历|普查|翻|核)[^\n]{0,6}(?:全仓|整个仓|代码面)"
    r"|(?:全仓|整个仓|代码面)[^\n]{0,6}(?:扫|查|搜|grep|遍历|普查)")


def _absence_claim(text: str) -> list[str]:
    """存在性/能力否定 ⇒ 命中词（去重保序）。

    ⚠ 2026-09-23：**不再要求"附近有对象主语"** —— 那是我从冻结闸搬来的类比，
    实测不成立（见 `_CLAIM_ABSENCE_RE` 上方注释：加主语 4.6% / 去主语 8.8%，
    而去主语新增的命中多数正是要抓的真断言）。
    """
    out: list[str] = []
    for m in _CLAIM_ABSENCE_RE.finditer(text):
        if m.group(0) not in out:
            out.append(m.group(0))
    return out


def _shows_where_looked(text: str) -> bool:
    """是否**出示了查过之处**（`路径:行号` · 一个**搜索面** · 或**邻近查询动作的量词**）。

    ⚠ 2026-09-28：量词那一支**必须邻近查询动作** —— 见 `_QUIT_SRC` 上方的自满足洞说明。
    """
    return bool(_REF.search(text) or _QUIT_SRC.search(text) or _QUIT_QUANT.search(text))


def _tail_lines(p: Path, n: int, first_bytes: int = 4 << 20, max_bytes: int = 256 << 20) -> list[str]:
    """只读文件**末尾** n 行，⛔ 不把整份文件造进内存。

    ⚠⚠ 2026-11-08 实伤（本函数存在的唯一理由，两条独立仪器同结论）：
      原实现 = `p.read_text(...).splitlines()[-400:]` —— 读整份 transcript 再取末 400 行。
      本会话 transcript 实测 **1,208,791,087 B / 302,745 行**（含中文 ⇒ CPython 用 UCS-2）：
        · read_text 解码        ≈ 2.4 GB
        · splitlines 复制 30 万个行对象 ≈ 2.4 GB
        ⇒ 峰值实测 **8,864 MB**（① 6 s 观察器 `python[24900]` 88xx；
                              ② 同名 `python[22376]` = 8,864 MB，WMI 记其 cmdline 正是本脚本）
      而钩子 `timeout = 10 s`，读完要十几秒 ⇒ **每次 Stop 都在 10 s 被杀死**：
        【既没在守（一次都没跑完），又把 commit 顶到 42.7 GB、可用物理打到 315 MB】。
      那 10 s 内 Windows 把**所有**进程的工作集裁掉（含训练器的 GPU 共享显存 2,974 MB），
      ⇒ 训练步时被拖到 20–30×（同一步号两臂墙钟 3–12×，见 `_s872`）。
      ⇒ 判据：**只有末尾 n 行会被用到，就不要把前面那 1.21 GB 造出来。**

    ⚠ 行为等价性：原实现的语义是「全文件最后 n 行」。本实现从末尾按 4 MB 起窗口、
      不足 n 行就 ×4 重试，直到 **n 行够了** 或 **窗口已覆盖整个文件**。
      ⇒ 唯一差异：当最后 n 行本身超过 `max_bytes`（256 MB，即平均每行 ≥640 KB）时只能返回更少行。
         ⚠ 这是**已知的、有界的**退化，⛔ 不是静默截断：调用方拿到的是「文件真实的最后若干行」。
    """
    try:
        size = p.stat().st_size
    except OSError:
        return []
    want = min(first_bytes, size)
    while True:
        start = max(0, size - want)
        try:
            with p.open("rb") as f:
                f.seek(start)
                blob = f.read()
        except OSError:
            return []
        lines = blob.decode("utf-8", errors="replace").splitlines()
        # 窗口起点那一行可能被**截断**（也可能截在多字节字符中间）⇒ 只丢它。
        # ⚠ start == 0 时没有截断，⛔ 不许丢 —— 否则文件不足 n 行时会少一行。
        if start > 0 and lines:
            lines = lines[1:]
        if len(lines) >= n or start == 0 or want >= max_bytes:
            return lines[-n:]
        want = min(want * 4, max_bytes)


def _last_assistant_text(transcript: str) -> str:
    """取**本轮**（自最后一条 user 消息起）的**全部** assistant 文本，按时间顺序拼起来。

    ⚠⚠ 2026-09-21 修（**这是本闸最严重的一处：它在审查错的文本**）：
      原实现只返回**最后一条** assistant 文本。而实测（本会话 19:0x）——
      我发出的一轮里，assistant 文本块是这样排的：

          倒数第 2 条  len=2700   ← **我的报告**（判据结论）
          最后一条     len=93     ← 「闸门响了，说匹配到 …」这种**过渡语**

      ⇒ 原实现取到的是**过渡语**，**那份 2700 字的报告根本没被读到**。
      ⇒ 后果是**两个方向都坏**：
         · **该报的没报**（我讲的一堆内容不在被查文本里）—— **假阴性，守卫最危险的方向**；
         · 对着过渡语误报（当晚第三次误报就是这么来的）。
      ⇒ 判据：**要审查的对象是「本轮我发出去的内容全量」，不是「最后一段文本」。**
    ⚠ 残余局限（不假装更强）：整轮拼接后，**我引用本闸自己**（例如引用它的正则或它报的词）
      仍会命中 ⇒ 那种情形要么补真证据、要么改判据，**不能靠改写措辞躲**。
    """
    p = Path(transcript)
    if not p.exists():
        return ""
    # ⚠ 2026-11-08：原来是 `p.read_text(...).splitlines()[-400:]` —— 在 1.21 GB 的
    #   transcript 上峰值 8.9 GB、耗时 >10 s，把 10 s 超时的钩子每次都撑死。
    #   ⇒ 改走 `_tail_lines`（只读末尾），语义 = 「全文件最后 400 行」不变。
    lines = _tail_lines(p, 400)
    if not lines:
        return ""
    # 从尾部往回走，收集 assistant 文本，遇到 user 消息即停（那是本轮的开始边界）。
    texts: list[str] = []
    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        typ = o.get("type")
        if typ == "user":
            # ⚠⚠ **工具结果也是 `type == "user"`**（其 content 是 `tool_result` 列表）。
            #   我第一版按 `type == "user"` 就 break ⇒ 往回走两步撞上工具结果即停
            #   ⇒ 实测只取到 54 字符（比修之前还短）——**合成用例过了、真实数据当场揭穿**。
            #   ⇒ 边界必须是「**真人消息**」：content 是字符串，或列表里含**非空 text 块**。
            c0 = (o.get("message") or {}).get("content")
            is_real_user = False
            if isinstance(c0, str) and c0.strip():
                is_real_user = True
            elif isinstance(c0, list):
                is_real_user = any(
                    isinstance(b, dict) and b.get("type") == "text" and str(b.get("text", "")).strip()
                    for b in c0)
            if is_real_user:
                break                   # 本轮起点 ⇒ 停止
            continue                    # 工具结果 ⇒ 不是边界，继续往回走
        if typ != "assistant":
            continue
        c = (o.get("message") or {}).get("content")
        if isinstance(c, list):
            t = "\n".join(b.get("text", "") for b in c
                          if isinstance(b, dict) and b.get("type") == "text")
            if t.strip():
                texts.append(t)
    return "\n\n".join(reversed(texts))


def _verify_refs(text: str) -> list[tuple[str, str]]:
    """半验证层：对每个 `路径:行号`，读该行原文，检查其片段是否也出现在报告里。

    返回 [(引用, 状态)]，状态 ∈ {"✓已展示", "⚠未展示", "?无法解析"}。
    这是**机械可查**的（不依赖我的声明）—— 旨在让「装饰性引用」暴露。
    ⚠ 局限：粘一行真实但无关的内容仍可绕过（需语义判断，超出脚本能力）。
    """
    out = []
    for m in _REF.finditer(text):
        ref = m.group(0)
        path_s, _, line_s = ref.rpartition(":")
        try:
            n = int(line_s)
        except ValueError:
            out.append((ref, "?无法解析")); continue
        # 相对路径按项目根解析；绝对路径直接用。
        # ⚠ 报告里常只写**文件名**（如 `hunter_strategy.py:9`）⇒ 解析不到时按 basename 回退搜索。
        p = Path(path_s) if os.path.isabs(path_s) else PROJ / path_s
        if not p.exists():
            base = Path(path_s).name
            cands = [q for q in PROJ.rglob(base)
                     if q.is_file() and ".git" not in q.parts]
            if len(cands) == 1:
                p = cands[0]
            elif len(cands) > 1:
                out.append((ref, f"?多候选({len(cands)})")); continue
            else:
                out.append((ref, "?文件不存在")); continue
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            if not (1 <= n <= len(lines)):
                out.append((ref, "?行号越界")); continue
            raw = lines[n - 1]
        except OSError:
            out.append((ref, "?读取失败")); continue
        # 取该行的「特征片段」：去掉空白与装饰后，取最长的一段连续可见字符
        segs = [s for s in re.split(r"[\s　]+", raw.strip()) if len(s) >= 6]
        segs.sort(key=len, reverse=True)
        probe = segs[0] if segs else ""
        if not probe:
            out.append((ref, "?该行无可用片段")); continue
        out.append((ref, "✓已展示" if probe in text else "⚠未展示"))
    return out


# 否定标记的**两种精确形态**（⚠ 紧贴才认）。窗口刻意极小 —— 见 _freeze_negated 的说明。
#   ① 词**后面**紧跟取值：`frozen": false` / `frozen=false` / `FROZEN: no`
_FREEZE_NEG_AFTER = re.compile(r"""^["']?\s*[:=]\s*(?:false|0|no)\b""", re.I)
#   ② 词**前面**紧贴否定字：`未冻结` / `没卡死` / `不空转`（⚠ 必须紧贴，中间不得夹字）
_FREEZE_NEG_BEFORE = re.compile(r"(?:未|没|没有|不|非|no\s|not\s)$", re.I)
# ⚠⚠ 两窗口必须**分开**（第一版共用一个 ±12，被喂靶否掉两轮）：
#   · after 要装得下 `": false"`（7 字符）⇒ 给 10
#   · before 只认**紧贴**的否定字（`未冻结`）⇒ 给 4，宽了会把「卡死，**不**干活」的"不"算进来
_FREEZE_NEG_AFTER_W = 10
_FREEZE_NEG_BEFORE_W = 4


def _freeze_negated(text: str, m) -> bool:
    """该冻结词是否**紧贴否定标记**（`frozen\": false` / `未冻结`）。

    ⚠ 2026-09-23 加。**为什么必须收紧**：本闸是**阻断型**守卫，设计上宁多拦不漏
    （见 `_freeze_claim` 的 docstring）—— 但**极性问题超出了那个取舍**：
    `/api/liveness` 的返回里就有 `"frozen": false`，而**每轮体检都会把它抄进报告**
    ⇒ 不收紧 ⇒ **每 2 小时固定误拦一次**，而那会把"这道闸是噪的"教给我。

    ⚠ **窗口 ±4，且只认两种精确形态**（词后 `: false` / 词前紧贴 `未|没|不`）：
      不做整句否定判定 —— 那会放过「进程**没** OOM，但它**冻结**了」这种真断言。
      ⚠ **第一版（±12 + 松散标记）被喂靶否掉**：中文的 `不/没/无` 太常见，
        在 ±12 窗口里**几乎什么都算否定** ⇒ 反向漏拦 3 条。
    """
    after = text[m.end():m.end() + _FREEZE_NEG_AFTER_W]
    if _FREEZE_NEG_AFTER.match(after):
        return True
    before = text[max(0, m.start() - _FREEZE_NEG_BEFORE_W):m.start()]
    return bool(_FREEZE_NEG_BEFORE.search(before))


# 引用标记：这些词**紧邻**冻结词时，说明我在**转述别人的断言**，不是自己断言
_FREEZE_QUOTE_NEAR = re.compile(
    r"原文|它说|它写|记忆[里中]?(写|说|记)|文档[里中]?(写|说)|清单|审计器|报告(里|中)?(写|说)|"
    r"引(自|用)|照录|复述|其原话|「|『",
)
# ⚠⚠ **故意不含 `"` / `“`** —— 第一版收了它们，喂靶当场否掉：
#   `{"frozen": true}`（**报"真冻结"**）因 ±20 内有 `"` 而被洗白 ⇒ **放松方向漏拦**。
#   ⇒ 判据：引号标记必须是「**明确表示我在转述别人**」的（原文/它说/清单/「」），
#     **不能收通用标点** —— JSON、代码、强调都用 `"`。


# 日志行时间戳：`[2026/09/22 星期二 14:43]` / `[2026-09-23 14:24:00]` 这类**方括号日期**。
# ⚠ 只有**行首或行内**带这种时间戳的行才算「日志原文」（见 `_freeze_quoted` 里第六次误报）。
_LOG_LINE_TS = re.compile(r"\[\s*\d{4}[/-]\d{1,2}[/-]\d{1,2}")
# 「我在报告日志的内容」的上下文标记（冻结词 ±40 内出现即算引用日志）。
# ⛔⛔ **2026-09-23 已删（保留注释作为墓碑）** —— 见 `_freeze_quoted` 里的回退说明：
#   它是**代理量**，实测**放松方向漏拦 5/5 真断言**（任何提到日志的话都被洗白）。
#   ⇒ **不要把它加回来**，除非你能给出「引用 vs 断言」的**定义性**判据（那正是 A27 的难点）。


def _freeze_quoted(text: str, m) -> bool:
    """该冻结词是否处在**引用**里（别人的断言，不是我的）。

    ⚠⚠ 2026-09-23 第四次真实误报（**守卫分不清"引用"与"断言"**）：
      我在报告里**转述审计器的未核清单** —— 那清单写着「winget **卡死**属历史案例无法回测」——
      闸门按我的断言拦下，**要求 py-spy 证据**，而**我根本没断言任何进程卡住**。
      ⚠ 而 **1 小时前我刚修过这道闸**（加了 `_freeze_negated` 处理**否定**）——
        ⇒ **否定与引用是两件事**，那个修法**对这个形状失明**。
      ⇒ 判据：**「这个词是我说的，还是我引的？」** —— 与 [[work-style-no-overfalsification]] 同族
        （⚠ 同类误报今天已第 5 次：唯一性闸拦"引用历史事故"、缺陷闸拦"我自省判据"、
          存在性闸拦"我引用出处"、本条拦"我引用清单"）。

    ⚠ 窗口 ±20：引用标记总是**紧贴**被引的话（「原文：**卡死**」/「清单里写 winget **卡死**」）。
    ⚠ **不追求完美**：真被滥用时，出口（跑 py-spy）仍在；这里只挡"我明确在转述"那一种。
    """
    lo = max(0, m.start() - 20)
    hi = min(len(text), m.end() + 20)
    if _FREEZE_QUOTE_NEAR.search(text[lo:hi]):
        return True
    # ⚠⚠ 2026-09-23 第六次真实误报（**我在引用一行【日志原文】**）：
    #   用户要求自查「最近 watchdog.log 有无 FROZEN/HUNG」⇒ 我把日志行**原样抄进报告**：
    #     `[2026/09/22 星期二 14:43] Daemon FROZEN (stale last_tick) - killing ...`
    #   ⇒ 那是**watchdog 自己写的字**，不是我的断言 ⇒ 闸门拦住我、要我跑 py-spy。
    #   ⇒ 判据：**这一行是日志/外部程序的输出格式吗？**（`[YYYY/MM/DD ...]` 开头的时间戳）
    #     —— 是 ⇒ 引用，不算我的断言。
    #   ⚠ 为什么这条值得加（不像前几次是「我啰嗦」）：**它会每轮复发** ——
    #     用户的自查清单**本身就要求**我看并报告 FROZEN/HUNG 行 ⇒ 每轮必被拦一次。
    #   ⚠ **仍然很窄**：只认行首带方括号日期的时间戳。
    #     `{"frozen": true}` **不含**这种时间戳 ⇒ 仍会红（双向夹逼见测试）。
    #     ⛔ 一般解仍是总账 **A27**（词表闸分不清「断言」与「引用」）—— 这是第三次形状补丁，
    #        不假装它是通解。
    line_start = text.rfind("\n", 0, m.start()) + 1
    line_end = text.find("\n", m.end())
    if line_end == -1:
        line_end = len(text)
    if _LOG_LINE_TS.match(text[line_start:line_start + 40]):
        return True
    if _LOG_LINE_TS.search(text[line_start:line_end]):
        return True
    # ⚠⚠ 2026-09-23 **回退一次**（这是今天唯一一次**自己开的洞**，当场被自查抓住）：
    #   我曾加过第三档 —— 「冻结词 ±40 内有 `.log`/`日志`/`grep`/`tail`/`watchdog` ⇒ 算日志引用」，
    #   目的是挡住「`| 最近 FROZEN = 09-22`」这种**不带时间戳的转述**。
    #   ⛔ **那一档是错的**，实测**放松方向漏拦 5/5**：
    #       「watchdog 检测到 daemon 冻结了」/「从日志看，daemon 卡死了」/
    #       「日志里没写，但 daemon 确实冻结了」/「tail 日志时发现进程卡死」
    #     ⇒ **真断言只要顺带提到日志就被洗白**。
    #   ⇒ 根因：`日志/grep/watchdog` 只是「我在谈日志」的**代理量**，
    #     而目标量是「我是在引用还是在断言」—— 代理量**在危险方向上失明**
    #     （准则 16 原文：「代理的坏法不是偏一点，是两个方向都可能骗你」）。
    #   ⇒ 判据：**只保留【定义性】信号** —— 「行首是 `[YYYY/MM/DD` 时间戳」在定义上就是日志行，
    #     不含任何代理。⚠ 代价：不带时间戳的裸转述（`最近 FROZEN = 09-22`）**仍会红** ——
    #     **接受**它，因为阻断型守卫的代价是不对称的（漏一次 > 多拦一轮）。
    #     ⇒ 写报告时把日志行**连时间戳一起引**即可（那本来就是更好的写法）。
    return False


# ⚠⚠ 2026-09-23 第五次真实误报（**我在"谈论这个词"，不是"断言某进程"**）：
#   我为诊断本闸，写了一条报告**逐字引用它自己的词表**（「闸门自己的词表是 `空转|无响应|僵死`」）
#   与「我的报告里零命中**冻结**族词」。⇒ 引文把我的话喂进了它自己的正则 ⇒ **闸门拦住我**。
#   ⚠ 而 `_freeze_quoted` **挡不住**：它的词表是白名单（`原文|它说|引(自|用)|「`…），
#     我那句**一个标记都没有** ⇒ **白名单形状的守卫在名单外永远沉默**
#     （教训 `work-style-guard-shape-default-deny` 的原话）。
#   ⇒ 判据：**这个冻结词是"我在断言某进程的状态"，还是"我在提及其字面"？**
#     后者 = **元语言用法**（提到一个词 / 命中一个词 / 引一个正则的字面）。
#   ⚠ 残余局限（**不假装更强**）：本条只覆盖「紧跟 词/字 」与「前面是 命中/出现/匹配」两类，
#     ⛔ **仍是名单** —— 换个说法（「我引用的那个两字词」）照样漏。
#     一般解见总账 **A27**（词表闸分不清「断言」与「引用/自省」），那是**一类**，不是这一处。
# ⚠ 2026-09-23 收紧（**被我自己新写的测试用例当场否掉**）：
#   第一版写 `^(族词|词表|类词|词|字)` —— **要求紧跟**。而测试用例
#   「本节讨论 卡死 **这一类词**怎么写」里隔了一个**空格** ⇒ 漏拦。
#   ⇒ 这正是准则 18：**照"我见过的那一次"造的守卫，在"同一类的另一种写法"上失明**。
#   ⇒ 允许元语言后缀前有**空白**（不含标点：「卡死，不干活」是真的在讲进程，必须仍拦）。
_FREEZE_META_AFTER = re.compile(r"^[\s　]*(这一类词|族词|词表|类词|词|字)")
_FREEZE_META_BEFORE = re.compile(r"(命中|出现|匹配|含|包含|引用|提到|说的是|命名)$")


def _freeze_mention(text: str, m) -> bool:
    """该冻结词是否处在**元语言**用法里（谈论这个词本身），而非断言某进程的状态。"""
    # ⚠ 窗口必须**够长**：`" 这一类词"` 是 **5 个字符**，而第一版取 4 个 ⇒
    #   截成 `" 这一"` ⇒ 永不匹配 ⇒ **守卫看着在工作，实则恒不触发**
    #   （被同一个测试用例第二次抓到；与「守卫从未触发」同族）。
    after = text[m.end():m.end() + 8]
    if _FREEZE_META_AFTER.match(after):
        return True
    before = text[max(0, m.start() - 6):m.start()]
    return bool(_FREEZE_META_BEFORE.search(before))


# ★★ A27（账本 `:233`）· 第 1 类出口：**路径字面** —— 一个【定义性】判据，⛔ 不是白名单。
#   事故（`scripts/_a27_exit_samples.py` 的 S1，2026-11-03 实测）：
#   我在报告里写「只读了 `evals/frozen/**` 这份冻结语料」⇒ 闸门按「某进程冻结了」拦下，
#   要我跑 py-spy —— 而我提的是**路径**，py-spy 对一份数据文件毫无意义。
#   ⇒ 判据：**这个词是路径里的一个【组件】吗？** 是 ⇒ 它在定义上不可能是「对某进程的断言」。
#     · `evals/frozen/**`  → 前 `/` 后 `/`     ⇒ 组件 ✅
#     · `"frozen": true`   → 前 `"` 后 `"`     ⇒ ⛔ 不是组件（JSON 字段，正是要抓的那类）
#   ⚠ 收紧方向**故意偏心**：`frozen_loader.py` 后面是 `_` ⇒ **不算路径豁免**（仍会拦）。
#     阻断型守卫的代价不对称（多拦一次只花我一轮）；这条只放行「前分隔符 + 后分隔符」这一种形状。
_PATH_SEP_BEFORE = re.compile(r"[/\\]$")
_PATH_SEP_AFTER = re.compile(r"^[/\\.*]")


def _freeze_path_component(text: str, m) -> bool:
    """该冻结词是否是**路径里的一个组件**（`evals/frozen/**`），而非对进程的断言。

    ⚠ 只看**紧邻的**一个字符，两侧都要**同时**成立 —— 单侧会误伤
    （`src/frozen:12` 这种「文件名叫 frozen」与「daemon 冻结」之间没有中间形态可依赖）。
    """
    before = text[max(0, m.start() - 1):m.start()]
    after = text[m.end():m.end() + 1]
    return bool(_PATH_SEP_BEFORE.search(before) and _PATH_SEP_AFTER.match(after))


def _freeze_claim(text: str) -> tuple[list[str], bool]:
    """⇒ (命中的冻结词, 报告里是否已有**证据形状**的 py-spy 输出)。

    抽成纯函数是为了**能直接喂靶**（准则 10）：本闸过去只活在 block 消息的散文里，
    没有可喂靶的对象，所以「它到底会不会响」从来没被测过。

    ⚠ 证据 = **工具名 AND 至少一个 `路径:行号` 帧**，不是「提到 py-spy」。
      只查工具名的那版被喂靶当场推翻：`我没跑 py-spy` / `py-spy 未安装` 全放行。
    """
    # ⚠⚠ 09-21 第二次真实误报（**守卫被「引用守卫」绊倒**）：
    #   我在报告里**引用了本闸自己的正则源码** —— `_CLAIM_FREEZE_AMBIG = re.compile(r"空转|无响应|僵死")` ——
    #   于是那三个歧义词原样进了报告；而同一条消息里另有「逐进程列出」⇒ 有进程主语
    #   ⇒ 上一版判据（**主语出现在整条消息里任意位置**）放行了歧义词 ⇒ **误拦**。
    #   ⇒ 判据从「消息里有主语」收紧为「**主语就在该词附近**（±`_FREEZE_PROXIMITY` 字符）」。
    #     `finditer` 拿位置，逐个词就近判 —— 引用源码时它与最近的「进程」隔着几百字符，不再命中。
    # ⚠ 残余局限（继续写出来，不假装更强）：若某段真说「某进程在空转」但**把主语写在别的段落**，
    #   本条会漏（假阴性）。**这是有意选的取舍**：本闸是**阻断型**守卫，
    #   而阻断型守卫的代价不对称 —— 多拦一次只花我一轮，漏一次则「断言卡死不带证据」溜过去。
    hit: list[str] = []
    for m in _CLAIM_FREEZE_RE.finditer(text):
        w = m.group(0)
        if _CLAIM_FREEZE_AMBIG.fullmatch(w):
            lo = max(0, m.start() - _FREEZE_PROXIMITY)
            hi = m.end() + _FREEZE_PROXIMITY
            if not _FREEZE_SUBJECT.search(text[lo:hi]):
                continue                      # 歧义词，且附近没有进程主语 ⇒ 不算命中
        # ⚠⚠ 2026-09-23 第三次真实误报（**极性盲**）：我每 2 小时的健康体检都写
        #   `"frozen": false`（那是 `/api/liveness` 的**字段名**，报的是**没冻结**）
        #   ⇒ 裸 `frozen` 不在 `_CLAIM_FREEZE_AMBIG` 里 ⇒ **无条件命中** ⇒ 每轮都拦一次。
        #   根因：判据分不清 `frozen=true` 与 `frozen=false` —— **同一个词，相反的断言**。
        #   （与准则 05「单向断言对放松方向失明」同族：**守卫对极性失明**。）
        #   ⇒ 收紧：该词**紧邻否定标记**时不算冻结断言。
        if _freeze_negated(text, m):
            continue
        if _freeze_quoted(text, m):
            continue                      # ⚠ 我在转述别人的断言 ⇒ 不算我的断言
        if _freeze_mention(text, m):
            continue                      # ⚠ 我在谈论这个词本身 ⇒ 不算断言（见上方 09-23 第五次误报）
        if _freeze_path_component(text, m):
            continue                      # ⚠ 这是路径里的一个组件（`evals/frozen/**`）⇒ 不是断言
        hit.append(w)
    return hit, ((_FREEZE_EVIDENCE in text) and bool(_REF.search(text)))


# ⚠ 2026-09-21 修：原设计是「**每会话只拦一次**」（`session in sessions`）。
#   那次事故：我一整天反复断言「daemon 冻结」，而**这条规则就写在闸门自己的消息文本里**
#   ——「若断言的是『进程卡死/不干活/空转』⇒ **必须先跑 py-spy**」——
#   但闸门在我当天**第一次**触发时就用掉了唯一一次配额，**之后几小时全程沉默**。
#   ⚠ 而**那一整天我一次 py-spy 都没跑**，直到我手动读到 `defect_claim_gate.py:256`。
#
#   ⇒ 判据：**「一个会话只警告一次」在长会话里 = 后半程无闸**。
#     长会话恰恰是最需要闸的（上下文被压缩、前面的规则最先丢）。
#   ⇒ 改成**每会话最多 N 次**：既有上界（Stop 钩子不会死循环），
#     又不会让后半程裸奔。N 取 3 —— 第 4 次仍不照做，再多喊也只是噪音。
#   ⚠ 粒度：本常量是 **per 计数键**的上限，而计数键 = `session + ":" + 子闸名`
#     （`:freeze`/`:uniq`/`:absence`），主缺陷闸则用**裸 `session`**
#     ⇒ **4 个键 × 3 = 全闸每会话上限 12 次**（不是 3 次）。见文件头订正。
MAX_FIRES_PER_SESSION = 3


def _fires_so_far(session: str) -> int:
    """已拦次数。**读取侧也要认旧格式** —— 见下方实测。

    ⚠ 第一版把「旧格式迁移」只写在 `_mark_fired` 里，而 `_fires_so_far`（**先**被调用）
      不迁移 ⇒ 升级后对旧会话读回 0 ⇒ **会多拦一次**。
      实测（喂靶）：旧格式 `{"sessions":["OLD-S"]}` 下 `_already_fired` 返回 **False**
      —— 而我的注释当时写着「免得升级后突然多拦一次」。**注释在描述代码没有的行为。**

    ⭐⭐ 2026-10-06（账本 `127`ⓒ）：**上面那半句注释仍是对的**，而它的兄弟写错了方向 ——
    旧写法 `except Exception: return 0` 把**「读不回来」当成了「一次都没拦过」**。
    配合 `_mark_fired` 原来的**非原子写**（连写两次 `write_text`）：
      被杀在半途 ⇒ 状态文件半截 ⇒ 这里恒 0 ⇒ `_already_fired` 恒 False
      ⇒ ⭐ **上限被静默关掉**，而 Stop 钩子**每轮都拦** ⇒ 死循环（钩子把会话钉死）。
    ⇒ 现在分**三种**情形，⛔ 不再把三者混成一个 0：
      · 文件**不存在**            ⇒ `0`（首次运行，合法）
      · 文件在、**内容读不回**    ⇒ ① 从判定日志 `_REC_PATH` **自愈**重建本会话计数；
                                    ② 仍拿不到 ⇒ **按「已达上限」返回**（= 放行）
      ⭐ 取舍写在这里：宁可**漏放**一次，也⛔ 不让钩子死循环
        （本仓已裁：`误拦有痛感、漏放无痛感` ⇒ 所以**放行**方向才是安全方向）。
    """
    try:
        raw = STATE.read_text(encoding="utf-8")
    except FileNotFoundError:
        return 0                                   # ⭐ 首次运行：文件都还没有
    except Exception:
        return _heal_or_cap(session)               # 存在但读不了（权限/占用）
    try:
        d = json.loads(raw)
    except Exception:
        return _heal_or_cap(session)               # ⭐ 半截 JSON = 非原子写被杀在半途
    if not isinstance(d, dict):
        return _heal_or_cap(session)
    n = int((d.get("counts") or {}).get(session, 0))
    if n == 0 and session in (d.get("sessions") or []):
        n = 1                      # 旧格式里出现过 = 至少拦过 1 次
    return n


def _write_state(d: dict) -> None:
    """原子写状态文件（临时文件 + `os.replace`）。

    ⚠ 与本仓 `pull_itick_all._mark_fully_pulled` 同款 —— ⛔ 不原地 `write_text` 直写：
    半截写入会让下一次读成「没拦过」⇒ 上限失效（见 `_fires_so_far`）。
    """
    tmp = STATE.with_suffix(STATE.suffix + ".tmp")
    # ⚠ `newline="\n"` 是必须的：`Path.write_text` 在 Windows 上会把 LF 写成 CRLF
    #   ⇒ 同一个文件来回写会**漂**（本仓教训：用它做「还原」不是还原）。
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(d, ensure_ascii=False))
    os.replace(tmp, STATE)


def _heal_or_cap(session: str) -> int:
    """状态文件坏了：先从判定日志自愈；仍拿不到 ⇒ **按已达上限**返回（放行）。

    ⚠ 自愈的**证据源**就是 `_record_decision` 落的那份 JSONL（主闸每次 block/pass 都记）。
    ⚠ 覆盖不到的：`:freeze` / `:uniq` / `:absence` 三个子闸的 block **不进那份日志**
      ⇒ 对它们自愈恒得 0 ⇒ 落到 fail-closed（放行）。⚠ 这是**已知边界**，⛔ 不是遗漏。
    """
    try:
        n = 0
        key = (session or "")[:16]                 # ⚠ 日志里 session 就是截断到 16 存的
        for ln in _REC_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(ln)
            except Exception:
                continue
            if r.get("session") == key and r.get("decision") == "block":
                n += 1
        if n:
            _write_state({"counts": {session: n}})
            return n
    except Exception:
        pass
    return MAX_FIRES_PER_SESSION                   # ⭐ fail-closed：放行，⛔ 不死循环


def _already_fired(session: str) -> bool:
    """已达上限就静默（防 Stop 钩子死循环）；未达上限则**继续拦**。"""
    return _fires_so_far(session) >= MAX_FIRES_PER_SESSION


# ⭐ 2026-10-14（账本 `A27`③ · S1 片已授权）：真会话的形状判据。
#   真会话 = UUID/hex 前缀（记录器只存 `session[:16]`，如 `4c1c92c4-cb53-4c`）。
#   ⛔ 手工喂靶夹具用 `FIRETEST-…` / `CAPTEST-…` ⇒ 含 `[^0-9a-f-]` ⇒ 判非真。
#   ⚠ 与 `logs/tmp/_a27_recur.py` 的尺子【同一把】（`^[0-9a-f-]+$`，按【类】⛔ 不按已知串）。
_REAL_SESSION_RE = re.compile(r"^[0-9a-f-]+$")


def _is_real_session(session: str) -> bool:
    """真会话 = 16 字符前缀里只有 hex 与 '-'。空串 / 夹具（`FIRETEST-…`）⇒ False。"""
    return bool(_REAL_SESSION_RE.match((session or "")[:16].lower()))


def _record_decision(decision: str, code: str, session: str,
                     words=None, text: str = "") -> None:
    """⭐ **只记录、⛔ 不改任何判定**（2026-09-28 加；账本 `A27` 的已裁决第一步）。

    ## 为什么加它（⚠ 出处）
    DeepSeek 2026-09-26 对 `A27` 的裁定，第 ⑤ 条逐字：
      「**误拦有痛感、漏放无痛感** ⇒ 所以『打形状补丁』会**系统性只治误拦**；
        必须**抽样审计『已放行』样本**，否则**闸会在静默中退化**」
    ⭐ 而此前本闸**只记「拦」（`STATE` 里的计数）**，⛔ **没有一处记「放」**
    ⇒ 所以**漏放率无从测量** ⇒ 这就是本函数存在的唯一理由。

    ⚠⚠ 边界（⛔ 别越界）：
      · 它**不改变任何 decision** —— 调用处都在 `return` **之前**，且全程 try/except
      · 它**不是**放松闸门 ⇒ ⛔ 不需要「独立批准」那道流程（那是给**改规则**用的）
      · 字段 `would_have_blocked` = 主闸**本可拦**却被放行 ⇒ ⭐ **那才是漏放样本**

    ⚠ 失败安全：⛔ 任何异常都不许冒泡（钩子里抛异常 = 把闸变成故障源）。
    ⚠ 有上限：只留最近 `_REC_KEEP` 行（⛔ 不无限增长）。
    """
    try:
        # ⭐ 2026-10-14（账本 `A27`③）：⛔ **生产判定日志只记【真会话】** ——
        #   手工喂靶脚本（`FIRETEST-…`/`CAPTEST-…`）若忘了设 `FCG_REC_PATH`，
        #   就直写生产日志 ⇒ 污染 `A27` 要审计的那条通道（`audit_gate_shadow_samples.py`
        #   报的「漏放样本」里会混进夹具自己的输出）。
        #   ⚠ **只拦【生产日志】这一条路径**：测试/喂靶把 `_REC_PATH` 引到 tmp 时，
        #     用标记式 session（`PYTEST-REC-…`）是【合法】的 ⇒ ⛔ 不拦（准则 18：别造过宽的守卫）。
        if _REC_PATH == _PROD_REC_PATH and not _is_real_session(session):
            return
        line = json.dumps({
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "session": (session or "")[:16],
            "decision": decision,          # block / pass
            "code": code,                  # ⭐ 放行的理由码（见表）
            "words": list(words or [])[:4],
            # ⚠⚠ `claimed_n` = 主闸**命中了几个缺陷词** —— ⭐ 它是 `would_have_blocked` 的**依据**。
            #   ⛔ 不要靠 `code` 枚举来判断「本可不可拦」：
            #     2026-09-28 第一版写的是 `code in ("pass_marked","pass_capped")`
            #     ⇒ ⛔ **漏了第三条路径 `pass_quit_noref`**（带「已查」标记但**没有** `路径:行号`
            #       引用 ⇒ 走了另一条 return）⇒ ⭐ **那也是一条【本可拦却放行】的路**
            #     ⇒ 实测：`pass_quit_noref` 的记录被标成 `would_have_blocked=False`
            #        ⇒ **抽样审计会把它筛掉** ⇒ ⭐ 那正是本笔要治的病。
            #   ⭐ 改法 = **派生，⛔ 不枚举**：`claimed` 非空 + 放行 ⇒ 就是漏放样本
            #     ⇒ 将来**再加一条 pass_* 路径也不会漏**。
            "claimed_n": len(list(words or [])),
            "would_have_blocked": (decision == "pass" and len(list(words or [])) > 0),
            "digest": hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()[:12],
            "head": text[:180].replace("\n", " "),
        }, ensure_ascii=False)
        p = _REC_PATH
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
        # ⚠ 上限：超了就只留最近 _REC_KEEP 行
        try:
            if p.stat().st_size > 512 * 1024:
                keep = p.read_text(encoding="utf-8", errors="replace").splitlines()
                p.write_text("\n".join(keep[-_REC_KEEP:]) + "\n", encoding="utf-8")
        except Exception:
            pass
    except Exception:
        pass


def _mark_fired(session: str) -> None:
    """记一次「拦」。

    ⭐⭐ 2026-10-06（账本 `127`ⓒ）：原来这里是**两次** `write_text`（第二次还把
    `ensure_ascii=False` 丢了）⇒ ⛔ **非原子**：被杀在两次之间 = 状态文件半截
    ⇒ 读侧（`_fires_so_far`）判定失败 ⇒ **上限静默失效**。
    ⇒ 改成**一次** `_write_state`（临时文件 + `os.replace`）。
    """
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            d = {}
    except Exception:
        d = {}
    counts = d.get("counts") or {}
    # ⚠ 兼容旧状态文件（原来是 {"sessions": [...]}）：迁移成 count=1，
    #   免得升级后把"本会话已拦过"重置成"没拦过"而突然多拦一次。
    for s in (d.get("sessions") or []):
        counts.setdefault(s, 1)
    counts[session] = int(counts.get(session, 0)) + 1
    d["counts"] = {k: v for k, v in list(counts.items())[-50:]}   # 只留最近 50 个会话
    d.pop("sessions", None)
    try:
        _write_state(d)
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
# ★★ 2026-10-05：**主缺陷闸的否定式排除**（账本 B4；用户 2026-10-05 点名 B-1）。
# ══════════════════════════════════════════════════════════════════════════════
# ## 它治什么（实测）
#   主闸是**纯子串**匹配 ⇒ 「本轮**未发现缺陷**」里的「缺陷」照样命中，
#   于是闸拦住一份**根本没断言缺陷**的报告，还回一句
#   「报告里出现了**「缺陷」这类断言**」—— **而报告说的是反面**。
#   实测（`scripts/_probe_b4_negation_blast.py`，549 条真实判定记录 / 55 条 block_main）：
#     block_main 的前 180 字符窗口内，**三个候选谓词**的命中数 = 1 / 4 / 6 条（≈全体的 0.2%–1.1%）。
#     ⚠ **P2（前窗 8）与 P3（句内否定）各自把一条【真缺陷断言】判成了否定** ⇒ 那两个形状**不能用**。
#
# ## 形状是**顾问钉的**，⛔ 不是我自选的
#   DeepSeek 2026-10-05（`docs/audit-20261004/deepseek-b1b3-shapes-20261005.md` §问题1）**主体裁定**：
#     「**不要做通用否定式排除**」——收益上界 <1.1%，而这是**阻断型**闸（漏放 > 多拦）。
#   它同时给了「**若一定要做**」的上限形状，本条**逐条照做**：
#     · 只看向左窗口，**≤12 字符**，且**同一句内**；
#     · 只承认一个 **safe-negative 白名单**（⛔ **不是裸否定字**）：
#       ⚠⚠ 它逐字警告：「**禁止裸 `未`、裸 `没`、裸 `不` 直接匹配** —— 否则
#       **`未修复缺陷` / `没有修复缺陷` / `未解决故障`** 会被误判成『没有缺陷』」
#       （那是**真断言**：缺陷**没被修**，不是**不存在**）；
#     · 双否定否决：safe 片段**前面紧贴** `并非/不是/不能说/不代表/不等于` ⇒ ⛔ **不算 safe**；
#     · 再叠 **D 规则**（顾问 §3）：**全部命中都被否定才算否定** ——
#       报告里只要有**任何一处**命中词处于非否定上下文 ⇒ **仍然阻断**（见 main() 里的实现）。
#
# ## ⚠ 已知残余（顾问 §3 逐条列出，**本闸⛔ 治不了**，测试里按 must_block 钉住）
#   ① 双否定：`并非未发现缺陷。`  ② 作用域：`未修复缺陷 3 个。`
#   ③ 协同：`没有任何失效/坏了的模块。`（`坏了` 前不紧贴否定 ⇒ **仍拦**）
#   ④ 后续反转：`没有缺陷？不，有一个。`
#   ⇒ ⭐ **不假装它全好**：上面前两条**已用否决/白名单挡住**；③④**挡不住**，如实记着。
_CLAIM_SAFE_LEFT = re.compile(
    r"(?:未发现|未检测到|未出现|未发生|不存在|未见|"
    r"没有发现|没有检测到|没有出现|没有发生|没有|无)"
    r"(?:任何|严重|重大|明显|新增|新增的|生产|线上|的)*$"
)
# 双否定否决：safe 片段**前面紧贴**这些 ⇒ 那句话实际在**断言存在**
_CLAIM_DOUBLE_NEG = re.compile(r"(?:并非|不是|不能说|不代表|不等于)\s*$")
# 句读（=顾问「同一句/分句内」的界）。⚠ 只用**强**句读，⛔ 不含「，」——
#   多切一刀就多一次「把前一句的否定借过来」的机会（放宽方向的洞）。
_CLAIM_SENT_BREAK = re.compile(r"[。；;!?\n！？]")
_CLAIM_SAFE_W = 12


def _claim_negated(text: str, m) -> bool:
    """该**缺陷词**的这一处出现，是否处在 safe-negative 上下文里（`「未发现缺陷」`）。"""
    # ① 词后 `": false"` 形态（`"defect": false`）—— ⭐ **只复用** `_freeze_negated` 的**这一半**。
    #    ⚠⚠ **2026-10-05 本测试当场抓到的坑**：第一版整句复用了 `_freeze_negated()`，
    #    而它**另一半**（词前 ≤4 字符内 `未|没|没有|不|非`）**正是顾问逐字禁止的裸否定字**：
    #      「**禁止裸 `未`、裸 `没`、裸 `不` 直接匹配**」
    #    ⇒ 实测 `「不是没有缺陷。」` 被判成 safe（`「不是没有」` 结尾是 `没有`）⇒ **真断言被洗白**。
    #    ⛔ 故此处**不调** `_freeze_negated`，只保留 JSON 形态那一段。
    if _FREEZE_NEG_AFTER.match(text[m.end():m.end() + _FREEZE_NEG_AFTER_W]):
        return True
    # ② 同一句左侧 ≤12 字符内的 safe-negative 白名单短语
    lo = 0
    for b in _CLAIM_SENT_BREAK.finditer(text, 0, m.start()):
        lo = b.end()
    left = text[max(lo, m.start() - _CLAIM_SAFE_W):m.start()]
    hit = _CLAIM_SAFE_LEFT.search(left)
    if not hit:
        return False
    # ③ 双否定否决：`并非未发现缺陷` ⇒ 白名单命中了，但前面紧贴否决词 ⇒ 是断言
    if _CLAIM_DOUBLE_NEG.search(left[:hit.start()]):
        return False
    # ④ ⭐ 疑问句**不是缺席断言**（顾问残余漏法④ `「没有缺陷？不，有一个。」`）：
    #    本句的**终止符是 `？`** ⇒ ⛔ 不算 safe。⚠ 这一步是**收窄**（把已判 safe 的再打回去），
    #    方向安全（阻断型闸：收窄只多拦）；⚠ 它是**我加的**，⛔ 不是顾问给的形状。
    end = _CLAIM_SENT_BREAK.search(text, m.end())
    return not (end and text[end.start()] == "？")


def _claim_words(text: str) -> list[str]:
    """= 旧 `[w for w in _CLAIM if w in text]` **加 D 规则**。

    ⭐ 与旧行为的**唯一**差别：某个词**每一处**出现都在 safe-negative 上下文里 ⇒ 不再算命中。
    ⛔ 只要有**一处**不是 ⇒ 照旧算命中（= 顾问 §3 的 D 规则：**全否才算否**）。
    ⚠ 无否定时逐字等价于旧写法 ⇒ **零行为变化**（那是本改动的安全边界）。
    """
    out = []
    for w in _CLAIM:
        occ = list(re.finditer(re.escape(w), text))
        if occ and not all(_claim_negated(text, m) for m in occ):
            out.append(w)
    return out


# ★★ A27（账本 `:233`）· 第 2 类出口：**引用/自省**里的唯一性短语。
#   事故（`scripts/_a27_exit_samples.py` 的 S3，2026-11-03 实测）：
#   我在报告里写「闸门样例里那句「ETF 只有 baostock 一条路」是在演示 `_CLAIM_UNIQUE_RE` 怎么匹配」——
#   那是**在讲这道闸自己的样例**，闸门却把它当成我的全域断言拦下。
#   ⚠ 与冻结闸 `_freeze_quoted` 同一个病、同一族解法（「这个词是我说的，还是我引的？」）。
#   ⇒ 判据要**两件同时成立**（单靠引号不行：JSON / 强调也用引号，见 `_freeze_quote_near` 的墓碑）：
#     ① 该短语**整个**落在 `「」`/`『』` 里（找配对，⛔ 不看裸 `"`）；
#     ② 引号**附近 ±20** 有一个**明确表示我在转述/举例**的标记。
#   ⚠ 残余局限（⛔ 不假装更强）：这仍是一个**名单** —— 换个说法（「我引的那句」）照样漏；
#     而**放行方向**的漏 = 一句真断言被写进引号里就洗白。⇒ 已用反控样本 S3' 夹逼（准则 05）。
_UNIQ_QUOTE_OPEN = "「『"
_UNIQ_QUOTE_CLOSE = "」』"
_UNIQ_QUOTE_CUE = re.compile(
    r"引|原文|样例|示例|演示|照录|复述|引文|它说|它写|写着|那句|照抄|正则")


def _uniq_quoted(text: str, m) -> bool:
    """这条唯一性短语是否处在**引用/举例**里（别人的话或闸门自己的样例）。"""
    ops = [text.rfind(c, 0, m.start()) for c in _UNIQ_QUOTE_OPEN]
    op = max(ops) if ops else -1
    if op < 0:
        return False
    if any(c in text[op + 1:m.start()] for c in _UNIQ_QUOTE_CLOSE):
        return False                       # 那个开引号已经闭合过 ⇒ 不是包住本短语的那个
    cls = [text.find(c, m.end()) for c in _UNIQ_QUOTE_CLOSE]
    cls = [p for p in cls if p >= 0]
    if not cls:
        return False
    cl = min(cls)
    if any(c in text[m.end():cl] for c in _UNIQ_QUOTE_OPEN):
        return False
    return bool(_UNIQ_QUOTE_CUE.search(text[max(0, op - 20):min(len(text), cl + 20)]))


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0                                  # 拿不到输入 ⇒ 不拦
    if payload.get("stop_hook_active"):
        return 0                                  # 已被本钩子拦过一次 ⇒ 放行（防环）
    session = str(payload.get("session_id") or "")
    text = _last_assistant_text(str(payload.get("transcript_path") or ""))
    if not text:
        return 0

    # ★★ 09-21：**冻结族专用闸，且刻意放在 `_QUIT` 快捷路径之前。**
    #   事故：我整天断言「daemon 冻结」，而闸门自己的消息（原来在 292 行）白纸黑字写着
    #   「若断言的是『进程卡死/不干活/空转』⇒ **必须先跑 py-spy**」，可是：
    #     ① 那族词**一个都不在 `_CLAIM` 里** ⇒ 闸门从不触发（实测 `_probe_gate_freeze_vocab.py`）；
    #     ② 就算触发，只要报告里有「设计文档已查」标记，255 行就 `return`，
    #        **py-spy 要求被永久跳过** —— 规则写在消息里，零代码执行它。
    #   ⇒ 判据：**「断言某进程卡住」= 必须有 py-spy 证据，且这条不可被任何标记短路。**
    #     所以它必须排在 `_QUIT` **之前**（否则又变成可绕过的散文）。
    frz, has_evidence = _freeze_claim(text)
    if frz and not has_evidence:
        key = session + ":freeze"
        if not _already_fired(key):
            _mark_fired(key)
            print(json.dumps({
                "decision": "block",
                "reason": (
                    "⛔ **冻结断言闸门**：报告里出现了「" + "、".join(dict.fromkeys(frz))[:60] + "」"
                    "这类「**某进程卡住/不干活/假死**」的断言，但报告里**没有 py-spy 证据**。\n"
                    "**来源（09-21 实测事故）**：我一整天反复断言「daemon 冻结」，"
                    "而这条规则就写在**本文件自己的消息文本**里 —— 却从未被执行：\n"
                    "  · 那族词**一个都不在 `_CLAIM` 里** ⇒ 闸门当天**根本没触发**；\n"
                    "  · 就算触发，写了「设计文档已查」标记就直接 return，**py-spy 要求被跳过**。\n"
                    "**⇒ 「规则写在消息里」= 没写。本闸就是给这句话加代码。**\n"
                    "先跑这一步再发（**硬性，不接受任何标记替代**）：\n"
                    "  `\"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/Scripts/py-spy.exe\""
                    " dump --pid <PID>`\n"
                    "  09-18 实测教训：我据「CPU=3s / 30s 增量=0」判 itick「活着但不干活」，"
                    "py-spy 显示它在 `pull_itick_all.py:422  time.sleep(15)` —— **限速拉取器的正常形态**。\n"
                    "  ⇒ **py-spy 是唯一拦住我的工具**；不跑就断言卡死 = 猜。\n"
                    "本闸要的是**证据形状**，不是提到工具名 —— 需要**同时**满足：\n"
                    "  ① 出现 `py-spy`；② 至少**一个 `路径:行号` 帧**"
                    "（真实 dump 长这样：`run_server (src\\web_server.py:2884)`）。\n"
                    "把**栈顶几帧**贴进报告（含 PID 与时刻）再断言。"
                ),
            }, ensure_ascii=False))
            return 0

    # ★★ 2026-10-05：**否定式排除**（B4/B-1）。旧写法 = `[w for w in _CLAIM if w in text]`
    #   是**纯子串** ⇒ 「未发现缺陷」被当成「断言缺陷」。见 `_claim_words` 的 docstring。
    claimed = _claim_words(text)
    # ⚠ A27：`findall` 丢位置 ⇒ 无法判「是不是在引号里」⇒ 改 `finditer` 逐个过滤。
    #   无引号时 `_uniq_quoted` 恒 False ⇒ 与 `findall` **逐字等价**（零行为变化，那是本改动的安全边界）。
    uniq = [m.group(0) for m in _CLAIM_UNIQUE_RE.finditer(text)
            if not _uniq_quoted(text, m)]
    # ★ 09-19 新闸：「唯一性/穷尽性」断言 —— **单独拦，且不要求缺陷词**
    #   理由：它比普通缺陷断言更危险 —— 缺陷断言错一处，全域断言**会把整个方向带偏**。
    if uniq and not any(q in text for q in _QUIT_MEM):
        key = session + ":uniq"
        if not _already_fired(key):
            _mark_fired(key)
            print(json.dumps({
                "decision": "block",
                "reason": (
                    "⛔ **唯一性断言闸门**：报告里出现了「" + "、".join(uniq[:3]) + "」这类"
                    "「**只有一条 / 唯一 / 无其他**」的断言，但没有「**记忆库已查**」标记。\n"
                    "**来源（09-19 实测事故，代价整整一天）**：我仅凭**测了一个源（tushare）**，"
                    "就宣布「**ETF 在免费源里只有 baostock 一条路**」。\n"
                    "而记忆 `finagent-data-sources` 白纸黑字写着**至少四条**"
                    "（baostock / 腾讯 tencent_client / Sina / akshare `fund_etf_hist_sina`）"
                    "＋ 一条**显式 fallback 链** `src/data/sources/source_chain.py`。\n"
                    "⇒ 用户点破：「你对 FinAgent 有什么、没什么，**认知不全**」。\n"
                    "**这与 `work-style-silent-drop-confident-total` 同族**："
                    "在自己恰好取样的那个维度上，报一个自信的**全域**数。\n"
                    "先做这一步再发：\n"
                    "  1) **查记忆库**（`~/.claude/projects/C--Users-<USER>/memory/`，现 323 个文件）——"
                    "关键词搜一遍，**这是第四处**；\n"
                    "  2) **穷举**：把候选列全，逐个核实（`grep` 先 `ls` 确认文件存在）；\n"
                    "  3) 报告里写「**记忆库已查**」+ **列出的候选集**（不是只说结论）；\n"
                    "  4) 若确实只有一条 ⇒ 明写「**已穷举 N 处，仅此一条**」。\n"
                    "⚠ 同样适用于「**比率/占比异常**」：**第一步不是解释，是把分子分母各自打出来**"
                    "（09-19 我在同一条线上连错三次，全是只看比率就归因）。\n"
                    "本**子闸**本会话最多拦 3 次，全闸共 4 个子闸(freeze/uniq/absence/主缺陷) ⇒ 上限 12 次，不会循环。"
                ),
            }, ensure_ascii=False))
            return 0
    # ★★★ 09-23：**存在性/能力否定闸** —— 与唯一性闸同族（都要求"出示"），故放在 `_QUIT` 之前、
    #   与 `uniq` 同侧；它**不要求缺陷词**（`_CLAIM`），因为这一族的措辞本来就不含缺陷词。
    abs_ = _absence_claim(text)
    if abs_ and not _shows_where_looked(text):
        key = session + ":absence"
        if not _already_fired(key):
            _mark_fired(key)
            print(json.dumps({
                "decision": "block",
                "reason": (
                    "⛔ **存在性/能力否定闸门**：报告里出现了「" + "、".join(abs_[:4]) + "」"
                    "这类「**某东西不存在 / 没有这个能力**」的断言，"
                    "但报告里**没有出示你查过哪里**。\n"
                    "**来源（2026-09-23，同一天三次实测事故）**——三处措辞**全部逃过当时所有闸门**"
                    "（拿真实断言喂进去，实测 **10/10 不命中**）：\n"
                    "  ① 「itick **停更**」—— 用户 **09-19 已告知该源到期**，"
                    "而仓内**五处**（注册表 / `pull_itick_all.py` / 总账 / 拉数计划表 / 代码注释）"
                    "全写着「**不过期**」⇒ **一手告知被五处二手口径压过**；\n"
                    "  ② 「MiMo 训练 Qwen3.5 **一手来源不支持**」—— ⚠⚠ **删掉了一个更要紧的事实**："
                    "⭐ **用户 2026-09-23 已经把这个链接【递到我手上】了**（逐字："
                    "「https://link.zhihu.com/?target=https%3A//huggingface.co/collections/XiaomiMiMo/mimo-v26"
                    "「MiMo 训练Qwen3.5」的链接，**你看一下可不可以打开，并在里面找一下**」）"
                    "⇒ ⚠ **而我没打开它，先去搜了 Qwen 的发布博客**（那篇当然不会提第三方对它的微调）"
                    "⇒ ⭐ 真正的形状**不是**「我搜错了目标」，而是"
                    "「**权威源已经在我手上，我却自己另找了一把尺子**」"
                    "（⭐ 同族记忆 `work-style-authority-source-bypassed`）✓\n"
                    "     ⭐ **2026-09-28 实测（本条顺手复核）**：⚠ **主站 `huggingface.co` 在本机被拒**"
                    "（`WinError 10061` 目标计算机积极拒绝，`curl` 两个地址都 `000`）"
                    "⇒ ⭐ 而**镜像 `hf-mirror.com` 同一个路径 200 / 1.4s** ⇒ "
                    "**下次先试镜像**（⚠ 别把「主站连不上」读成「源不存在」—— 那是两条不同的结论）✓"
                    " 真相：`MiMo-V2.6-Distill-Qwen-9B` 的 `base_model: Qwen/Qwen3.5-9B`"
                    "（`base_model:finetune:` 同名 + 「SFT of Qwen3.5-9B on MiMo-generated data」"
                    "+ `license: mit`，**2026-09-28 从镜像逐字核过**）；\n"
                    "  ③ 「本项目**不训练模型**」—— 我把「**方向预测这一个用途**被证伪关闭（08-30）」"
                    "读成了「**没有训练能力**」。实测 `src/ml/trainer.py` 是完整 PyTorch 链路、"
                    "盘上有 `.pt` 权重。⚠ **用户当时的原话逐字**："
                    "「本项目不训练模型，本项目**可以**训练模型！」"
                    "⇒ ⭐ **「能力」与「用途」必须分开**；⚠ 而「**要不要训**」本身是**另一条待裁**"
                    "—— 账本里那条的收尾逐字是「**先答『训练来做什么用途』，再谈配方**」✓\n"
                    "**共同形状**：**从一个不完整的来源推出全域否定，且没去查那个能决定结论的地方。**"
                    "（同日三次 = 病，不是运气；用户原话：「病发三次，就治病」。）\n"
                    "**先做这一步再发**（不是写句咒语，是**给我看你在哪找过**）：\n"
                    "  1) 说出你查了**哪几处** —— 写 `路径:行号`（如 `src/ml/trainer.py:1`）"
                    "或一个**搜索面**（`src/`、`scripts/`、`memory/`、`docs/`）；\n"
                    "     ⚠ 2026-09-28 订正：光写「**全仓**」**不算**了 —— 该词必须**紧邻一个查询动作**"
                    "（「扫了全仓」/「全仓 grep 过」）才算。原因：本闸曾有一个**自满足洞** ——\n"
                    "     ⭐ 「全仓 X 从未接线」这类断言的**对象**就是「全仓」，"
                    "**断言自己把闸喂饱了** ⇒ 最危险的那种（未枚举的全域否定）**恰好被放行**。\n"
                    "  2) 若这是**关于本项目有没有某能力/某物** ⇒ **必须先搜 `src/` 对应模块**，"
                    "不能只读一句摘要（⚠ 带 ⛔/closed/disabled 的摘要说的是**用途被否**，"
                    "**不是能力不存在**）；\n"
                    "  3) 若这是**关于某个源/表/任务** ⇒ 先查**记忆库**与**总账**"
                    "（`docs/backlog-master-20260917.md`）——**命中即合并，不是新增**；\n"
                    "  4) 若确实已穷举 ⇒ 明写「**已查 N 处，仅此一条**」。\n"
                    "⚠ 诚实边界：**本闸是提醒闸不是验证闸** —— 贴一个无关的 `src/` 能糊过去。"
                    "但今天三个错里，只要被逼写这一句，**我当场就会去看**。\n"
                    "本**子闸**本会话最多拦 3 次，全闸共 4 个子闸(freeze/uniq/absence/主缺陷) ⇒ 上限 12 次，不会循环。"
                ),
            }, ensure_ascii=False))
            return 0

    if not claimed:
        _record_decision("pass", "pass_clean", session, [], text)
        return 0
    if any(q in text for q in _QUIT):
        # ① 声称查过 ⇒ 至少要有 1 条 `路径:行号` 引用
        if not _REF.search(text):
            print(json.dumps({"systemMessage":
                              "⚠ 缺陷断言闸门：报告说「设计文档已查」但**没有** `路径:行号` 形式的引用。"
                              "请补一条被怀疑代码的出处（含行号），否则读者无法复核。"},
                             ensure_ascii=False))
            _record_decision("pass", "pass_quit_noref", session, claimed, text)
            return 0
        # ② 半验证：逐条读引用的那一行，检查其内容是否真在报告里出现
        checked = _verify_refs(text)
        bad = [(r, s) for r, s in checked if s.startswith("⚠") or s.startswith("?")]
        if bad:
            detail = "\n".join(f"   · {r} → {s}" for r, s in bad[:6])
            print(json.dumps({"systemMessage":
                              "⚠ 缺陷断言闸门（半验证层）：以下 `路径:行号` 引用**未能核实**——"
                              "我读了被引用的那一行，但它的内容**没有出现在报告里**，"
                              "因此无法判断这些引用是「真去读了」还是「装饰性引用」：\n"
                              + detail +
                              "\n请把被引用的**原文行**贴进报告（或改引一处内容确实展示过的行）。"},
                             ensure_ascii=False))
        # ⭐ 漏放样本：主闸**本可拦**，但报告里带了「已查」标记 ⇒ 放行。
        _record_decision("pass", "pass_marked", session, claimed, text)
        return 0
    if _already_fired(session):
        _record_decision("pass", "pass_capped", session, claimed, text)
        return 0                                  # 本会话已拦过 ⇒ 不再拦

    _record_decision("block", "block_main", session, claimed, text)
    _mark_fired(session)
    hits = "、".join(claimed[:4])
    print(json.dumps({
        "decision": "block",
        "reason": (
            f"⛔ 缺陷断言闸门：报告里出现了「{hits}」这类断言，但**没有**出现「设计文档已查」标记。\n"
            "先做这一步再发（自检卡第 4 问 —— **09-19 已从「三处」扩为「四处」**）：\n"
            "  1) 打开被怀疑的功能所在文件，**整段读完 docstring 与上方注释**；\n"
            "  2) 若注释/docstring 说「有意/设计/软闸/record-only/暂无」⇒ 改口径为「设计如此」，不要报缺陷；\n"
            "  3) ★ **查记忆库**（`~/.claude/projects/C--Users-<USER>/memory/`，现 323 文件）"
            "——「配置 / 设计文档」之外，**前人已沉淀的结论都在这里**；\n"
            "     09-19 事故：我漏了这一步，宣布「ETF 只有 baostock 一条路」，而记忆里明载四条 —— 代价一整天。\n"
            "  4) 报告里写上「设计文档已查」+ **「记忆库已查」** + 一条 `路径:行号` 引用作为证据。\n"
            "  ⚠ 若断言的是「**进程卡死/不干活/空转**」⇒ **必须先跑 py-spy** 再说：\n"
            "     `\"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/Scripts/py-spy.exe\" dump --pid <PID>`\n"
            "     09-18 实测：我一度据「CPU=3s / 30s 增量=0」判定 itick 进程「活着但不干活」，\n"
            "     py-spy 显示它在 `pull_itick_all.py:422  time.sleep(15)` —— **限速拉取器的正常形态**。\n"
            "     同一会话另有 4 次「把正常当故障」（web_server 不写日志 / 猎豹扫描停摆 /\n"
            "     386 是 bug / 日志通道哑了），**py-spy 是唯一拦住我的工具** ⇒ 不靠偶然。\n"
            "本**子闸**本会话最多拦 3 次，全闸共 4 个子闸(freeze/uniq/absence/主缺陷) ⇒ 上限 12 次，不会循环。"
        ),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
