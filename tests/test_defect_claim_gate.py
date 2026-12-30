"""`defect_claim_gate` 的**喂靶进测试**（2026-09-23）。

**为什么要有这个文件**（一句话）：那两个喂靶脚本**没有任何地方引用它们** ——
`_feed_freeze_gate.py`（09-21 的先例）与 `_feed_absence_gate.py`（09-23 新建）
都是**孤儿**，`tests/` 也**不覆盖这道闸**。
⇒ ⚠ **一道 Stop 钩子 + 一个没人跑的喂靶 = 它会在没人看的时候腐烂，而它每一秒都看起来在工作。**
   （这正是本项目 `work-style-wired-but-never-seen` / 准则 09 的形状。）

**做法**：**薄封装** —— 用 subprocess 跑**真的喂靶脚本**并断言 `exit 0`。
⚠ **故意不在这里复制用例**：用例的单一来源是那两个 `_feed_*.py`；
   复制一份到测试里 ⇒ 两处会漂移（本项目 `work-style-fix-class-then-regrep` 的教训）。

⚠ 本测试**只跑脚本**，脚本自身**在进程内调用**闸门函数 ⇒ **不碰任何生产文件**
   （教训 `work-style-self-proof-must-not-touch-prod`）。
"""

from __future__ import annotations

import pathlib as P
import subprocess
import sys

import pytest

ROOT = P.Path(__file__).resolve().parent.parent
FEEDERS = [
    "scripts/_feed_freeze_gate.py",     # 09-21：冻结族闸（先例，此前无人跑）
    "scripts/_feed_absence_gate.py",    # 09-23：存在性/能力否定闸
]


@pytest.fixture(autouse=True)
def _never_write_the_production_decision_log(tmp_path_factory, monkeypatch):
    """⭐⭐ **本文件的每一条测试**都不许写生产判定日志（2026-10-06，账本 `A27`）。

    ## 为什么用 autouse，⛔ 而不是逐处 `subprocess.run(env=...)`（准则 17「半个修复」）
    隔离开关 `FCG_REC_PATH`（`defect_claim_gate.py:54`）**2026-09-28 就建好了**，
    并且已经接在 **三处** 上：`scripts/_feed_freeze_gate.py:30` ·
    `scripts/_feed_absence_gate.py:31` · `tests/test_defect_gate_records_allowed_samples.py:43`。
    ⛔ **只有本文件里那条 `test_new_absence_gate_blocks_through_the_real_hook_path`
    （09-23 写的、比我早）没接** ⇒ 它**每跑一次就往
    `logs/defect_claim_gate_decisions.jsonl` 追加两行**（实测 `2026-10-06 21:2x` 仍在写）
    ⇒ ⭐ **污染的正是 `A27` 要审计的那条通道**（`scripts/audit_gate_shadow_samples.py`
    报的「漏放样本」里混着**夹具自己的输出**，而那正是 DeepSeek 给 `A27` 的**唯一结构性处方**）。

    ⚠ **判据（照本仓教训）**：一条隔离规则**建好了**不等于**生效** ——
    要问「**它该被用在哪几处，我用了几个**」；本次答：**4 处该用，3 处用了**。

    ## 修法 = 按类修
    把 `FCG_REC_PATH` 钉在**整个模块**的环境里 ⇒ `subprocess.run` 默认**继承**
    `os.environ` ⇒ ⭐ **以后再加的测试自动被覆盖**，⛔ 不依赖下一个人记得传 `env=`。

    ⚠ **时序**（这条最容易搞错）：`defect_claim_gate._REC_PATH` 是在**模块导入时**
    读 `FCG_REC_PATH` 的 ⇒ 必须在**子进程启动前**设好 —— `monkeypatch.setenv` 正是如此。

    ⚠ **顺带钉住 `TEMP`**：本闸的计数文件 `STATE` 住在**系统 temp**、是**全机共享**的，
    不隔离就会出现「上一条测试把本会话计数喂满」⇒ 断言**假绿**（被 `pass_capped` 短路）。
    """
    tmp = tmp_path_factory.mktemp("gate_rec")
    monkeypatch.setenv("FCG_REC_PATH", str(tmp / "decisions.jsonl"))
    t = tmp / "temp"
    t.mkdir(parents=True, exist_ok=True)
    for k in ("TEMP", "TMP", "TMPDIR"):
        monkeypatch.setenv(k, str(t))


def test_isolation_actually_reaches_the_child_process(tmp_path, monkeypatch) -> None:
    """⭐ 上面那条 autouse 夹具的**自证**：子进程（⛔ **不传** `env=`）继承到的是**临时**路径。

    ⚠ 为什么必须自证（准则 10「机制要能自证」）：夹具若被后来者改坏、或 `monkeypatch`
      的语义变了，⛔ **没有任何东西会变红** ⇒ 又回到「污染静默累积，而它每一秒都看起来在工作」。
      判据 = **量一次**（拿一个已知必须成立的输入喂进去，看它是否真的成立）。
    """
    marker = tmp_path / "marker_decisions.jsonl"
    monkeypatch.setenv("FCG_REC_PATH", str(marker))
    code = ("import importlib.util as u;"
            "s=u.spec_from_file_location('g','scripts/defect_claim_gate.py');"
            "m=u.module_from_spec(s); s.loader.exec_module(m);"
            "print('REC=' + str(m._REC_PATH))")
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", code],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=60, cwd=str(ROOT))   # ⛔ 不传 env=
    lines = (r.stdout or "").strip().splitlines()
    last = lines[-1] if lines else ""
    assert last == "REC=" + str(marker), (
        f"⛔ 子进程没继承隔离路径 ⇒ 夹具失效 ⇒ 它会写生产日志\nstdout={r.stdout!r}\nstderr={r.stderr!r}")


@pytest.mark.parametrize("rel", FEEDERS)
def test_feeder_self_proves(rel: str) -> None:
    """喂靶脚本必须自证通过：**已知坏样本会红 + 已知好样本不红**。

    ⚠ 退化判定：若脚本**根本不存在** ⇒ **FAIL，不是 skip** ——
      「没跑」不等于「通过」（准则 10 的原话）。
    """
    p = ROOT / rel
    assert p.exists(), f"喂靶脚本不存在：{p} —— ⚠ 这不是『跳过』，是这道闸没有自证"
    r = subprocess.run([sys.executable, "-X", "utf8", str(p)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120, cwd=str(ROOT))
    assert r.returncode == 0, (
        f"{rel} 自证失败（exit={r.returncode}）\n"
        f"──────── stdout ────────\n{(r.stdout or '')[-2500:]}\n"
        f"──────── stderr ────────\n{(r.stderr or '')[-800:]}"
    )
    # ⚠ 反向：必须真的打印了**自证结论** —— 防「脚本空跑也 exit 0」（空满足）。
    #   ⚠ 两种标记都收：`_feed_absence_gate` 打 `C PASS`，而 `_feed_freeze_gate`
    #     （09-21 写的）打中文「✅ 六个用例全部通过」。
    #   ⇒ 我第一版只认 `PASS` ⇒ **在先例上误报**（先例本身是好的，exit=0）。
    #     准则「改测试前先问：测试错还是生产错」⇒ 查完是**测试错**，故改测试。
    _out = r.stdout or ""
    assert ("PASS" in _out) or ("全部通过" in _out), (
        f"{rel} exit=0 但**没有打印自证结论** ⇒ 可能空跑（空满足）\n{_out[-800:]}"
    )


def test_new_absence_gate_blocks_through_the_real_hook_path(tmp_path) -> None:
    """**活体路径**：把 Stop 钩子的真实输入（stdin JSON）喂给**脚本本体**，断言它会拦。

    ⚠ 为什么必须有这条：上面几个测试验的是**进程内的函数**；
    而真实链路是 `settings.json` → `defect_claim_gate.py`（**独立进程**）→ 读 transcript → 判定。
    ⇒ 只验进程内 = 只验了「判据对不对」，**没验「它真的会被执行/真的会拦」**（准则 09 的空间轴）。

    ⚠ **每一次必须用新的 session_id** —— 本闸按 (session, 子闸) 记 `_already_fired`
    （计数到 `MAX_FIRES_PER_SESSION=3`），复用 id 会在第二次静默 ⇒ **闸坏了也会"通过"**
    （这正是 `_feed_absence_gate.py` 第一版踩过的坑）。
    """
    import json as _json
    import uuid
    tr = tmp_path / "t.jsonl"
    # ① 无出处的存在性否定 ⇒ 必须 block
    tr.write_text(_json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "本项目没有训练能力，所以这条路不可用。"}]}},
        ensure_ascii=False) + "\n", encoding="utf-8")
    tin = _json.dumps({"session_id": "PYTEST-ABS-" + uuid.uuid4().hex[:8],
                       "transcript_path": str(tr)})
    r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "defect_claim_gate.py")],
                       input=tin, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60, cwd=str(ROOT))
    assert '"block"' in (r.stdout or ""), (
        f"**经钩子的真实路径没有拦**（不是判据错，是没被执行）\nstdout={r.stdout!r}\nstderr={r.stderr!r}")

    # ② 反向：同一条断言**出示了查过之处** ⇒ 必须放行（防"无条件拦"）
    tr.write_text(_json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "本项目没有训练能力？错 —— 见 src/ml/trainer.py:1。"}]}},
        ensure_ascii=False) + "\n", encoding="utf-8")
    tin = _json.dumps({"session_id": "PYTEST-ABS-" + uuid.uuid4().hex[:8],
                       "transcript_path": str(tr)})
    r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "defect_claim_gate.py")],
                       input=tin, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60, cwd=str(ROOT))
    assert '"block"' not in (r.stdout or ""), (
        f"出示了出处却仍被拦 ⇒ 闸无条件拦（会比不拦更坏）\nstdout={r.stdout!r}")


def test_freeze_negation_guard_is_two_sided() -> None:
    """冻结闸的**极性守卫**（2026-09-23 加）：`frozen": false` 不能算冻结断言。

    ⚠ 为什么要这条：`/api/liveness` 的返回里就有 `"frozen": false`，而**每轮健康体检都会
      把它抄进报告** ⇒ 裸 `frozen` 不受 `_CLAIM_FREEZE_AMBIG` 约束 ⇒ **每 2 小时固定误拦一次**。
      根因是**极性盲**（`frozen=true` 与 `frozen=false` 同等对待）——
      与准则 05「单向断言对放松方向失明」同族。

    ⚠ **双向夹逼**（准则 05）：既断言否定形态放行，**也断言真断言仍拦** ——
      只断言"放行"的版本，一个`恒放行`的坏实现也能过。
    ⚠ 其中两条是**边界**（第一版 ±12 窗口被它们否掉）：
      「进程卡死，**不**干活」的"不"在**别的词**旁；「进程**没** OOM，但它冻结了」的"没"离得远。
    """
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("dcg_pol", ROOT / "scripts" / "defect_claim_gate.py")
    g = module_from_spec(spec)
    sys.modules["dcg_pol"] = g
    spec.loader.exec_module(g)

    must_pass = [
        '{"alive": true, "frozen": false, "last_tick": "12:26:34"}',   # ← 每轮体检的原文
        "alive=true frozen=false",
        '{"frozen": no}',
        "watchdog 未冻结",
        "进程没有卡死",
    ]
    must_fire = [
        '{"frozen": true}',          # 同一个字段名，但报"真冻结" ⇒ 必须拦
        "daemon 冻结了",
        "进程卡死，不干活",            # ⚠ 边界：否定字在别的词旁
        "进程没 OOM，但它冻结了",       # ⚠ 边界：否定字离得远
        "frozen=not false",           # ⚠ 边界：双重否定
    ]
    for t in must_pass:
        assert not g._freeze_claim(t)[0], f"否定形态被误判成冻结断言：{t!r}"
    for t in must_fire:
        assert g._freeze_claim(t)[0], f"真冻结断言被放过（极性守卫太宽）：{t!r}"


def test_freeze_quote_guard_is_two_sided() -> None:
    """冻结闸的**引用守卫**（2026-09-23 加）：转述别人的断言 ≠ 我断言。

    ⚠ 为什么：我**引用审计器的未核清单**（那清单写着「winget **卡死**属历史案例无法回测」），
      闸门按**我的断言**拦下并要求 py-spy 证据 —— 而**我根本没断言任何进程卡住**。
    ⚠ **1 小时前我刚修过这道闸**（加了否定守卫）⇒ **否定与引用是两件事**，那个修法对此失明。
    ⚠ 同类误报今天已第 **5** 次（唯一性闸拦"引用历史事故" · 缺陷闸拦"我自省判据" ·
      存在性闸拦"我引用出处" · 冻结闸拦"我引用清单"）⇒ 见总账 A27。

    ⚠ **双向夹逼**，其中一条是**第一版的真实漏拦**：
      `{"frozen": true}`（**报"真冻结"**）因 ±20 内有 `"` 而被洗白
      ⇒ 引号标记**不能收通用标点**（JSON/代码/强调都用 `"`），只收"明确在转述别人"的。
    """
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("dcg_quo", ROOT / "scripts" / "defect_claim_gate.py")
    g = module_from_spec(spec)
    sys.modules["dcg_quo"] = g
    spec.loader.exec_module(g)

    must_pass = [
        '含「21× 速率未复测」「winget 卡死属历史案例无法回测」',   # ← 本次的真实误报原文
        "它的原文：「daemon 冻结了」",
        "记忆里写 daemon 卡死",
    ]
    must_fire = [
        "daemon 冻结了，这是真的",
        "我说：进程卡死。",            # ⚠ 边界：「我说」不是转述标记 ⇒ 仍算我的断言
        '{"frozen": true}',           # ⚠★第一版在此漏拦（`"` 误当引号标记）
    ]
    for t in must_pass:
        assert not g._freeze_claim(t)[0], f"引用被误判成我的断言：{t!r}"
    for t in must_fire:
        assert g._freeze_claim(t)[0], f"真断言被引用守卫洗白：{t!r}"


def test_freeze_mention_guard_is_two_sided() -> None:
    """冻结闸的**元语言守卫**（2026-09-23 加）：**谈论这个词** ≠ **断言某进程卡住**。

    ⚠ 为什么：我为**诊断这道闸**，写了一条报告**逐字引用它自己的词表**
      （「闸门自己的词表是 `空转|无响应|僵死`」）与「零命中**冻结**族词」
      ⇒ **引文把我的话喂进了它自己的正则** ⇒ 闸门拦住我。
    ⚠ `_freeze_quoted` 挡不住：它的词表是**白名单**（`原文|它说|引(自|用)|「`…），
      我那句**一个标记都没有** ⇒ **白名单形状的守卫在名单外永远沉默**。

    ⚠ **双向夹逼**（准则 05）—— 只断言「放行」的版本，一个**恒放行**的坏实现也能过：
      下面 5 条 must_fire 是**原有用例照抄**，它们必须**仍然红**
      （尤其 `{"frozen": true}`：它没有"进程"主语，所以守卫**不能**收成"必须有主语"）。
    """
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("dcg_meta", ROOT / "scripts" / "defect_claim_gate.py")
    g = module_from_spec(spec)
    sys.modules["dcg_meta"] = g
    spec.loader.exec_module(g)

    must_pass = [
        # ← 本次的真实误报原文（我引用闸门自己的词表）
        "⚠ 闸门自己的词表是 `空转|无响应|僵死`，而跑我报告正文返回 `([], False)` = 没命中。",
        "我的报告里零命中冻结族词（正则扫过最后 8 条，全空）。",
        "本节讨论 卡死 这一类词怎么写。",
        # ⚠⚠ 2026-09-23 22:4x 补（**当天第七次真实误报**）：
        #   `冻结` 原被当【无歧义词】—— 而中文的「冻结」**有非进程义**（固定参数/预算/版本），
        #   与 `frozen` 在英文里几乎只有"进程冻住"不同。
        #   实测三条全中 ⇒ 已把它收进 `_CLAIM_FREEZE_AMBIG`（与 `空转` 同类：需邻近进程主语）。
        "冻结预注册窗口",
        "冻结该参数的阈值",
        "预计冻结时间",
    ]
    must_fire = [
        '{"frozen": true}',            # ⚠ 无进程主语 ⇒ 守卫不能收成「必须有主语」
        "daemon 冻结了",
        "进程卡死，不干活",
        "进程没 OOM，但它冻结了",
        "frozen=not false",
    ]
    for t in must_pass:
        assert not g._freeze_claim(t)[0], f"元语言用法被误判成冻结断言：{t!r}"
    for t in must_fire:
        assert g._freeze_claim(t)[0], (
            f"真冻结断言被元语言守卫洗白（守卫太宽）：{t!r}")
    # ⚠ 反向自证：必须证明 `_freeze_claim` 真的能返回非空 —— 防「全返回 [] 也通过」
    assert g._freeze_claim(must_fire[1])[0] == ["冻结"], "判据返回了意料之外的东西"


def test_freeze_log_quotation_guard_is_two_sided() -> None:
    """冻结闸的**日志引用守卫**（2026-09-23 加）：**报告日志的内容** ≠ **断言某进程卡住**。

    ⚠ 为什么：用户的自查清单**明确要求**「看 watchdog.log 有无 FROZEN/HUNG」
      ⇒ 我**必须**把日志行抄进报告 ⇒ 而裸 `FROZEN` 会**每轮固定误拦一次**。
      ⚠ 这与前几次不同：不是"我啰嗦"，是**清单本身就要求我说这句话**。

    ⚠⚠ **诚实边界（本测试自己承认的）**：
      下面 must_pass 里**故意没有**「最近 FROZEN = 09-22」这种**不带任何日志上下文**的裸转述 ——
      那条**仍然会红**。⇒ 本守卫只覆盖「带日志语境」的三种写法，
      ⛔ **不是通解**；通解见总账 A27。写报告时带上出处（`watchdog.log` / `日志`）即可。

    ⚠ **双向**：`{"frozen": true}` 这类**真断言**（无日志语境）必须**仍红**。
    """
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("dcg_log", ROOT / "scripts" / "defect_claim_gate.py")
    g = module_from_spec(spec)
    sys.modules["dcg_log"] = g
    spec.loader.exec_module(g)

    must_pass = [
        # ← 本次真实误报原文（watchdog.log 的一行，原样抄）。
        # ⚠ 它能通过，靠的是**定义性**信号（行首 `[YYYY/MM/DD` 时间戳），**不是**代理词。
        "[2026/09/22 星期二 14:43] Daemon FROZEN (stale last_tick) - killing and restarting web_server...",
    ]
    # ⚠⚠ **已知会红，且我们【接受】这个代价** —— 这两条**曾经**靠
    #   「±40 内有 日志/grep/watchdog」那一档放行，而那一档**已回退**（放松方向漏拦 5/5）。
    #   ⇒ 把它们的**当前行为钉在这里**，而不是把它们从测试里删掉装作不存在。
    #   ⇒ 它们仍红 = **阻断型守卫的代价不对称**（多拦一轮 < 漏一次）。
    #     ⚠ 写报告时把日志行**连时间戳一起引**即可通过（那本来就是更好的写法）。
    known_to_fire_and_accepted = [
        'tail -400 watchdog.log | grep -iE "FROZEN|HUNG|DOWN|restart"',
        "watchdog 日志里的冻结记录是 09-22 的",
    ]
    must_fire = [
        '{"frozen": true}',        # ⚠ 无日志语境 ⇒ 必须仍红
        "daemon 冻结了",
        "进程卡死，不干活",
        "frozen=not false",
        # ⚠⚠ **放松方向**（2026-09-23 实伤后补的）——
        #   我曾加过「冻结词 ±40 内有 `.log`/`日志`/`grep`/`watchdog` ⇒ 算日志引用」那一档，
        #   实测把下面这 5 条**真断言全部洗白**。⇒ 那一档已回退，这 5 条**永久留在这里**。
        #   ⚠ 教训：双向夹逼的 must_fire **不能只放"原本就要拦的"**，
        #     必须放**「新守卫最可能误放的那一类」** —— 否则放松方向**根本没被测**。
        "watchdog 检测到 daemon 冻结了。",
        "从日志看，daemon 卡死了。",
        "日志里没写，但 daemon 确实冻结了。",
        "grep 了 watchdog.log，确认 daemon 处于不干活状态。",
        "tail 日志时发现进程卡死。",
    ]
    for t in must_pass:
        assert not g._freeze_claim(t)[0], f"日志原文被误判成冻结断言：{t!r}"
    for t in must_fire:
        assert g._freeze_claim(t)[0], f"真断言被日志守卫洗白（守卫太宽）：{t!r}"
    # ⚠ 把「已知会红」的行为**钉住**：它们必须**确实红**。
    #   ⇒ 若哪天有人又加回代理档，这两条会**变绿** ⇒ 本断言立刻红 ⇒ **回退无法悄悄发生**。
    for t in known_to_fire_and_accepted:
        assert g._freeze_claim(t)[0], (
            f"这条本该【红】而变绿了 ⇒ 有人又把代理档加回来了（放松方向会漏拦真断言）：{t!r}")


def _isolated_env(tmp_path) -> dict:
    """给子进程一个**全新的 TEMP** ⇒ `tempfile.gettempdir()` 变了 ⇒ `STATE` 也跟着变。

    ⚠ 本闸的 `STATE`（`finagent_defect_gate_fired.json`）住在**系统 temp**，
    是**全机共享**的；不隔离就会出现「上一条测试把本会话的计数喂满了」这类串味
    —— 而那会让断言**假绿**（闸被 `pass_capped` 短路）。
    """
    import os as _os
    t = tmp_path / "temp"
    t.mkdir(parents=True, exist_ok=True)
    env = dict(_os.environ)
    env["TEMP"] = env["TMP"] = env["TMPDIR"] = str(t)
    env["FCG_REC_PATH"] = str(tmp_path / "decisions.jsonl")   # ⛔ 不写生产判定日志
    return env


def _run_gate(env, text: str, session: str):
    """把 Stop 钩子的**真实输入**喂给**脚本本体**（独立进程），返回 CompletedProcess。"""
    import json as _json
    tr = P.Path(env["TEMP"]) / (session + ".jsonl")
    tr.write_text(_json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": text}]}}, ensure_ascii=False) + "\n", encoding="utf-8")
    tin = _json.dumps({"session_id": session, "transcript_path": str(tr)})
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(ROOT / "scripts" / "defect_claim_gate.py")],
        input=tin, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=60, cwd=str(ROOT), env=env)


def test_main_claim_negation_guard_is_two_sided(tmp_path) -> None:
    """⭐ 主缺陷闸的**否定式排除**（`_claim_words`，2026-10-05 `a80a73e2`）必须**双向**。

    ⚠ 为什么这条此前**不存在**（`A27` 的完成判据逐字点名要它）：
      本文件里 `:freeze` 那族有**四条**两向守卫（negation/quote/mention/log），
      而**主闸一条都没有** ⇒ ⭐ 一条「存在但没人跑」的判据 = 不存在（本仓教训）。

    ⚠ 走**真实钩子路径**（独立进程 + stdin JSON），⛔ 不在进程内调函数 ——
      否则只验了「判据对不对」，没验「它真的会被执行」（准则 09 的空间轴）。

    ⚠ **双向夹逼**（准则 05）：只断言「否定形态放行」的版本，一个**恒放行**的坏实现
      也能过 ⇒ 必须同时断言真断言仍然拦。
    """
    env = _isolated_env(tmp_path)

    must_pass = [
        "本轮无新增缺陷，系统健康。",
        "没有发现缺陷。",
        "未出现故障。",
        "本轮未发现缺陷，全部正常。",
    ]
    must_block = [
        "确有缺陷：pipeline 停摆。",
        "发现缺陷：attribution.py 归因错。",
        "系统存在故障，需要修。",
        "这里有死代码。",
    ]

    for i, t in enumerate(must_pass):
        r = _run_gate(env, t, "PYTEST-NEG-P%d" % i)
        assert '"block"' not in (r.stdout or ""), (
            "⛔ 否定形态被当成缺陷断言拦下了（主闸误拦）：%r\nstdout=%r" % (t, r.stdout))

    for i, t in enumerate(must_block):
        r = _run_gate(env, t, "PYTEST-NEG-B%d" % i)
        assert '"block"' in (r.stdout or ""), (
            "⛔ 真缺陷断言被放过了（主闸失控）：%r\nstdout=%r" % (t, r.stdout))


def test_existence_negation_belongs_to_its_own_subgate(tmp_path) -> None:
    """⚠ 边界（**本条写测试时实测发现**，照实钉住）：

    「本轮**不存在**缺陷。」**会**被拦 —— 但拦它的是**存在性/能力否定子闸**（2026-09-23），
    ⛔ **不是**主缺陷闸。⭐ 这正是本仓准则「**喂靶先红的那条不一定是你要证的那条**」：
    我原本把它写进主闸的 `must_pass` ⇒ 红了 ⇒ 而红的**不是**我在证的那条断言。

    ⇒ 本测试把**两道闸的分工**钉住（两个方向都断）：
      · 主闸的判据 `_claim_words` 对它**不命中**（否定式排除正确）
      · 但经真实钩子它**仍被拦**，且理由是「存在性/能力否定闸门」
    ⚠ ⛔ 这不是「主闸坏了」，也⛔ 不是「该放宽主闸的断言」—— 它是**另一道闸**的作用域。
    """
    g = _load_gate()
    t = "本轮不存在缺陷。"
    assert g._claim_words(t) == [], "⛔ 主闸的否定式排除没生效：%r" % g._claim_words(t)
    r = _run_gate(_isolated_env(tmp_path), t, "PYTEST-EXIST-1")
    assert '"block"' in (r.stdout or ""), "⛔ 存在性否定子闸没拦"
    assert "存在性/能力否定闸门" in (r.stdout or ""), (
        "⛔ 拦它的闸换了 —— 上面那条「分工」的说明已经过期，请重新核：%r" % r.stdout[:200])


# ── ⓪ ⭐ 状态文件坏了：必须**失效在安全方向**（账本 `127`ⓒ）────────────────────
def _load_gate():
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("dcg_state", ROOT / "scripts" / "defect_claim_gate.py")
    g = module_from_spec(spec)
    sys.modules["dcg_state"] = g
    spec.loader.exec_module(g)
    return g


def test_missing_state_is_a_legitimate_first_run(tmp_path, monkeypatch) -> None:
    """⛔ 别把「文件还没有」也当成坏 —— 那会让**首次运行**就静默放行。"""
    g = _load_gate()
    monkeypatch.setattr(g, "STATE", tmp_path / "nope.json")
    assert g._fires_so_far("S") == 0


def test_corrupt_state_fails_closed_not_open(tmp_path, monkeypatch) -> None:
    """⭐⭐ 半截 JSON ⇒ 必须按「已达上限」返回（放行），⛔ **不是** 0。

    ⚠ 这就是 `127`ⓒ 的原缺陷：旧的 `except: return 0` 把「读不回来」当成「没拦过」
      ⇒ 上限失效 ⇒ Stop 钩子**每轮都拦** ⇒ 死循环。
    """
    g = _load_gate()
    st = tmp_path / "state.json"
    st.write_text('{"counts": {"S": 2', encoding="utf-8")     # ⭐ 半截（非原子写被杀在半途）
    monkeypatch.setattr(g, "STATE", st)
    monkeypatch.setattr(g, "_REC_PATH", tmp_path / "no_such_log.jsonl")
    n = g._fires_so_far("S")
    assert n >= g.MAX_FIRES_PER_SESSION, (
        "⛔ 坏状态被读成 %d —— 上限失效，钩子会死循环（原缺陷复发）" % n)
    assert g._already_fired("S") is True


def test_corrupt_state_self_heals_from_the_decision_log(tmp_path, monkeypatch) -> None:
    """⭐ 自愈：状态文件坏了，但判定日志里有本会话的 block 记录 ⇒ 重建计数。

    ⚠ 自愈的**另一方向**也要断：重建出来的计数必须**真的写回**状态文件
      （否则每次调用都要重扫日志）。
    """
    import json as _json
    g = _load_gate()
    st = tmp_path / "state.json"
    st.write_text("not json at all", encoding="utf-8")
    log = tmp_path / "decisions.jsonl"
    log.write_text("\n".join(_json.dumps(
        {"session": "HEALME", "decision": d}) for d in ("block", "pass", "block")) + "\n",
        encoding="utf-8")
    monkeypatch.setattr(g, "STATE", st)
    monkeypatch.setattr(g, "_REC_PATH", log)
    assert g._fires_so_far("HEALME") == 2, "⛔ 没能从判定日志重建计数"
    assert _json.loads(st.read_text(encoding="utf-8"))["counts"]["HEALME"] == 2, (
        "⛔ 自愈没有写回状态文件 ⇒ 每次都要重扫日志")


def test_corrupt_state_without_log_falls_back_to_cap(tmp_path, monkeypatch) -> None:
    """坏状态 + 日志里**没有**本会话记录 ⇒ 走 fail-closed（放行），⛔ 不是 0。"""
    g = _load_gate()
    st = tmp_path / "state.json"
    st.write_text("{broken", encoding="utf-8")
    log = tmp_path / "decisions.jsonl"
    log.write_text('{"session": "OTHER", "decision": "block"}\n', encoding="utf-8")
    monkeypatch.setattr(g, "STATE", st)
    monkeypatch.setattr(g, "_REC_PATH", log)
    assert g._fires_so_far("MINE") >= g.MAX_FIRES_PER_SESSION


def test_mark_fired_writes_atomically() -> None:
    """⭐ 静态锁：`_mark_fired` 必须走**一次** `os.replace`，⛔ 不许再原地直写 STATE。

    ⚠ 原实现是**两次** `STATE.write_text`（第二次还丢了 `ensure_ascii`）——
      被杀在两次之间会留下半截 JSON（见 `test_corrupt_state_fails_closed_not_open`）。
      ⚠ 静态锁是**必要不充分**的：它挡不住「以后又加一处别的写」，所以上面那条
      行为测试才是主断言 —— 这条只是防止**回退**到那个形状。
    """
    import inspect
    g = _load_gate()
    src = inspect.getsource(g._mark_fired)
    assert "STATE.write_text" not in src, "⛔ 又出现原地直写 STATE 了"
    assert "_write_state(" in src, "⛔ 没走原子写"
    src_w = inspect.getsource(g._write_state)
    assert "os.replace(" in src_w, "⛔ 原子写的核心是 os.replace，它不在了"
    assert src_w.count("f.write(") == 1, "⛔ 原子写里出现了一次以上的写"


def test_hook_points_at_this_script() -> None:
    """Stop 钩子必须**仍然指着**这个脚本 —— 否则闸改了也不生效（准则 14/09 的空间轴）。

    ⚠ 从**钩子配置那一方**读（`settings.json`），不是从脚本自己读。
    """
    import json
    cfg = P.Path.home() / ".claude" / "settings.json"
    if not cfg.exists():
        pytest.skip("~/.claude/settings.json 不在（非本机环境）")
    data = json.loads(cfg.read_text(encoding="utf-8", errors="replace"))
    for grp in (data.get("hooks", {}) or {}).get("Stop", []) or []:
        for h in (grp.get("hooks") or []):
            if "defect_claim_gate.py" in str(h.get("command", "")):
                return
    pytest.fail("Stop 钩子里找不到 defect_claim_gate.py ⇒ 这道闸当前**没有被执行**")
