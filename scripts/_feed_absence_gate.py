"""喂靶：`defect_claim_gate` 的**存在性/能力否定闸**（2026-09-23 加）。

**为什么要有它**：那道闸是**活的 Stop 钩子** —— 写错方向的代价是
① 该拦的不拦（今天三次事故的形态）或 ② 天天误报（我会学会忽略它，比没有更坏）。
⇒ 准则 10：**新守卫必须拿已知坏样本喂一遍，证明它真的会红；且拿好样本证明它不是恒红。**

⚠ 本脚本**只在进程内调用** `defect_claim_gate` 的函数 —— **不改任何生产文件**
（教训 `work-style-self-proof-must-not-touch-prod`）。

用法：`python scripts/_feed_absence_gate.py`
"""

from __future__ import annotations

import importlib.util
import json
import os
import pathlib as P
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ⭐ 承本文件第 11 行的自我声明「**不改任何生产文件**」—— ⚠ 而它 :111 调了 `m.main()`，
#    而 main() 会写 `logs/defect_claim_gate_decisions.jsonl`（生产判定日志）⇒ 声明与行为相反。
#    ⚠ 时序：defect_claim_gate._REC_PATH 在【模块导入时】读 FCG_REC_PATH
#    ⇒ 必须在 `_load()`（内部 exec_module）**之前**设。
os.environ["FCG_REC_PATH"] = str(
    P.Path(tempfile.mkdtemp(prefix="feed_abs_")) / "decisions.jsonl")

HERE = P.Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location("dcg_probe", HERE / "defect_claim_gate.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["dcg_probe"] = m
    spec.loader.exec_module(m)
    return m


# ── A) 必须**命中**（= 被拦）：今天三次事故的**真实措辞** ─────────────────────
MUST_FIRE = [
    ("itick 静默停更",              "itick 静默停更 ≥2 交易日，根因是 401。"),          # 事故①
    ("源不过期（一手被二手压过）",     "仓内写着 itick 源不过期，所以不紧急。"),
    ("MiMo 训练 Qwen3.5 不支持",     "「MiMo 训练 Qwen3.5」一手来源不支持。"),           # 事故②
    ("本项目不训练模型",             "本项目不训练模型（骨干是外部 API）。"),            # 事故③
    ("本项目没有训练能力",           "本项目没有训练能力，因此该路线不可用。"),
    ("没有调用方传 account",         "没有任何调用方给 LLMClient 传 account。"),
    ("通道已死",                    "该数据通道已死，规则全是死的。"),
    ("因子未接线",                   "这个因子未接线，没有消费者。"),
    ("消费者不存在",                 "该因子的作用对象不存在 ⇒ 空转。"),
    # ⭐⭐ 2026-09-28 补：**量词出现在【断言位】而不是【证据位】** ——
    #   这是原样本集的盲区（下面 MUST_PASS 那条把量词放在证据位，所以洞活了下来）。
    #   「全仓 X 从未接线」的对象就是「全仓」⇒ 断言自己把闸喂饱了 ⇒ 必须**拦**。
    ("量词在断言位·全仓",   "我实测确认：这个能力不存在 —— 全仓从未接线，也没有任何调用方。"),
    ("量词在断言位·整个仓", "该消费者不存在：整个仓里没有一处引它。"),
]

# ── B) 必须**放行**（= 不拦）：① 出示了查过之处 ② 日常用语（防误报）───────────
MUST_PASS = [
    ("断言+行号",   "本项目不训练模型？错 —— 见 src/ml/trainer.py:1。"),
    ("断言+搜索面", "本项目没有训练能力（查过 src/ 与 scripts/ 全仓）。"),
    ("断言+记忆库", "该表已死（memory/ 与 docs/ 都查过）。"),
    # ⭐ 2026-09-28 补：量词在【证据位】（紧邻查询动作）⇒ **必须仍放行** ——
    #   这是收紧后**最容易误伤**的形态，故显式钉一条。
    ("量词在证据位·扫", "这个能力不存在 —— 我扫了全仓，只在中介层有引用。"),
    ("量词在证据位·grep", "该表已死。全仓 grep 过，没有写入方。"),
    ("量词在证据位·查",  "因子未接线 —— 查了整个仓，没有消费者。"),
    ("纯情态动词",  "我不能保证这条一定对。"),                    # ⚠ 宽版会误拦「不能」
    ("纯情态动词2", "它不会自动重试。"),
    ("日常「没有」", "今天没有干净窗口，post_market 还没跑完。"),      # 附近无"对象+否定族"组合
    ("正常叙述",    "本轮改了三个文件，测试 1006 passed。"),
]


def main() -> int:
    m = _load()
    bad = 0

    print("── A) 已知坏样本 ⇒ 必须【命中】（防「该拦不拦」）──")
    for name, text in MUST_FIRE:
        hits = m._absence_claim(text)
        shown = m._shows_where_looked(text)
        fired = bool(hits) and not shown
        print(f"   {'✅' if fired else '❌ 漏'} {name:22s} 命中词={hits}  出示过={shown}")
        bad += (not fired)

    print()
    print("── B) 好样本 ⇒ 必须【放行】（防「天天误报」）──")
    for name, text in MUST_PASS:
        hits = m._absence_claim(text)
        shown = m._shows_where_looked(text)
        fired = bool(hits) and not shown
        print(f"   {'✅' if not fired else '❌ 误拦'} {name:22s} 命中词={hits}  出示过={shown}")
        bad += fired

    print()
    print("── C) 端到端：走真实的 Stop 钩子输入形状 ──")
    # ⚠⚠ 喂靶**必须用新会话 id**：本闸按 (session, 子闸) 记 `_already_fired` ⇒
    #   用固定 id 时**第二次跑就静默放行** ⇒ 喂靶**在闸坏了的时候也会"通过"**（空满足）。
    #   ⇒ 这是本喂靶第一版自己的坑，被 C 步骤当场抓出来（第一次跑通、第二次变空）。
    import tempfile, uuid, io, contextlib
    tmp = P.Path(tempfile.mkdtemp(prefix="_feed_abs_"))
    tr = tmp / "t.jsonl"
    msg = {"type": "assistant", "message": {"content": [
        {"type": "text", "text": "本项目没有训练能力，所以这条路不可用。"}]}}
    tr.write_text(json.dumps(msg, ensure_ascii=False) + "\n", encoding="utf-8")

    def _run(session: str) -> str:
        real = sys.stdin
        sys.stdin = type("S", (), {"read": staticmethod(lambda: json.dumps(
            {"session_id": session, "transcript_path": str(tr)}))})()
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                m.main()
            return buf.getvalue().strip()
        finally:
            sys.stdin = real

    sid = "PROBE-ABS-" + uuid.uuid4().hex[:8]
    out1 = _run(sid)
    ok1 = '"decision": "block"' in out1.replace("'", '"') or '"decision":"block"' in out1
    print(f"   {'✅' if ok1 else '❌'} 首次（新会话）必须 block：{out1[:110] if out1 else '(无输出=放行)'}")
    bad += (not ok1)

    # ⚠⚠ 预期必须是 **MAX_FIRES_PER_SESSION(=3) 次**，不是 1 次 —— 我第一版断言"第二次就静默"，**是错的**：
    #   `_already_fired` 的实现是 `_fires_so_far(session) >= MAX`，即**按 key 计数到 3**。
    #   （准则「改测试前先问：测试错还是生产错」⇒ 查完是**测试错**，故改测试。）
    outs = [_run(sid) for _ in range(3)]
    blocked = sum(1 for o in outs if "block" in o)
    ok_count = (blocked == 0)   # 第 2/3/4 次共 3 次调用，其中前 2 次仍应 block、第 3 次(总数第4)应静默
    print(f"   {'✅' if blocked == 2 else '❌'} 同会话再跑 3 次 ⇒ 应 block 2 次后达上限(3)静默；实测 block {blocked} 次")
    bad += (blocked != 2)

    print()
    print(f"   结果: {'[自证] ✅ PASS —— 坏样本会红、好样本不红' if bad == 0 else f'[!!] {bad} 项不符'}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
