# -*- coding: utf-8 -*-
"""守卫 —— **`stocks.is_st` 是死列，读它的每一处都必须在【显式白名单】里**（总账 `#201` 的机器可读标记）。

## 出处（⛔ 不是我发明的规矩）
账本 `#201` 的裁定（DeepSeek，2026-09-28）逐字：
  ⛔ 「**`(c) 只改注释 = 免责声明`** —— **除非同时加【禁用它】+【集中替换】+【测试】+【CI 检查】**」
⇒ ⭐ 本文件就是那个「**禁用它 + CI 检查**」✓

## 实测（只读，2026-09-28）
`stocks.is_st`：**`= 0` 7709 行 · `IS NULL` 908 行 · `>= 1` 零行（从无 1）**
⇒ ⭐ **「排除 ST」这个动作一次都没生效过**；而 `WHERE is_st = 0` 在 SQL 里
**会剔掉 NULL 行**（⚠ 908 行 NULL 里 **341 行不是 ETF 前缀**）✓

## ✅ 那 ~14 处已在 2026-10-08 同批改完（总账 `#201` 路线 A）
⭐ 逐字理由（DeepSeek，2026-09-28）：「边界不是『交易链路/只读』，
而是『**是否影响【回测-实盘可比性】】』⇒ **回测/选池/涨跌停/订单/账本必须同批**」。
⇒ 本守卫现在的形状 = **【不许再增长】**，⚠ 而 src/ 里**只剩 2 处**仍读那一列
（`attribution.py` / `dividend_lowvol_selector.py`，两处都已用名字前缀判 ST，
读列属**别的用途**、且是首选的 A 组）✓

⚠⚠ **改谓词前必读**：`st_filter.SQL_NOT_ST_NAME` / `st_filter.is_st_name` = 唯一口径。
⚠ 实测口径差异：`name LIKE '%ST%'`（宽版，**任意位置**）比前缀版**多 6 行** ⇒
`factor_backtester._load_st_codes` 原先是宽版，已随本次统一 ✓

## ⚠ 白名单的形状 = **默认拒绝**
⛔ 不是「列一批坏的」而是「**只允许列在这些已知处**」⇒ 新写法一律拦 ✓
⚠ 判据（准则 06）：**这个检查在什么输入下会为假？** ⇒ ⭐ 在 `src/` 里新增任何一处
读那一列的代码 ⇒ 它会红（⚠ 喂靶已证）✓
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ⭐ 「读那一列」的**无歧义**写法（⚠ 只收确定在读列的；⛔ 不把变量名 `is_st` 也算进来）
PATTERNS = [
    # ⚠⚠ **必须带前导 `\b`** —— 否则它会命中【变量名】：我实测 `_is_st = 0`
    #   （一个局部变量赋值，⛔ 根本没读列）被这条抓住 ⇒ 假阳性。
    #   ⭐ 本文件自己的 docstring 逐字写着「⛔ 不把变量名 `is_st` 也算进来」——
    #   而在加 `\b` 之前，**那句话是假的**（2026-10-08 实测）。
    #   ✅ `s.is_st=0` / `WHERE is_st = 0` 仍命中（`.`/空格 都是 `\b`）；⛔ `_is_st = 0` 不再命中。
    re.compile(r"\bis_st\s*=\s*0\b"),          # SQL: WHERE ... is_st=0 / is_st = 0
    re.compile(r"is_st\s+FROM\s+stocks"),      # SQL: SELECT is_st FROM stocks
    re.compile(r"Stock\.is_st\b"),             # ORM
    # ⚠⚠ **必须允许跨行** —— 本仓 SQL 到处是多行写法（⭐ 而 `[\s\S]` 才跨行，`[^\n]` 不跨）。
    #   ⚠ 我上一版用了 `[^\n]` ⇒ ⛔ 等于要求「SELECT…is_st…FROM stocks 全在一行」
    #   ⇒ 它漏掉了 `market_breadth.py:88-91` 那条多行 SELECT
    #   ⭐ **那是本守卫自己抓到的**（「白名单里的条目已经不读了」反过来暴露了扫描漏）
    re.compile(r"SELECT[\s\S]{0,120}\bis_st\b[\s\S]{0,80}FROM\s+stocks"),
    # ⚠ 上限必须够宽：⭐ **实测** `market_breadth.py:91-94` 里 `is_st` 到 `stocks` 隔
    #   **127 字符** ⇒ 我先前写 80 ⇒ ⛔ **刚好漏掉它**（⚠ 而那正是本守卫自己抓出来的那条）
    re.compile(r"\bis_st\b[\s\S]{0,200}JOIN\s+stocks"),  # ⚠ JOIN 形状（market_breadth 是这种）
]

# ⭐ 白名单：`(相对路径, 该处属于哪一组)` —— ⚠ 新增任何一处 ⇒ 本测试红 ✓
# ⚠ A 组 = 已用名字前缀/已兜底（⭐ 但仍读列做别的判定，故仍列在此便于计数）
# ⚠ B 组 = 仍直接依赖那一列（⭐ 待同批改正；⛔ 本笔不动）
ALLOW = {
    # ⚠ 只剩 A 组两处：**都已用名字前缀判 ST**，读那一列属【别的用途】（附注/落表），
    #   ⛔ 不参与任何准入/涨跌停/订单/账本判定 ⇒ 留着无害，删它属另一次清理 ✓
    "src/agent/dividend_lowvol_selector.py": "A 已用名字前缀，此处读列属别的用途（落表列）",
    "src/agent/attribution.py": "A 已用名字前缀（:159 逐字「不用那一列」），:282 取列只作附注",
    # ⭐ P2 pretrade：`is_st` 只用于【加严】—— 存了 1 ⇒ ST；存了 0 ⛔ 不证明任何事，
    #   仍由名字前缀 + PIT（`st_filter.is_st_by_name`）决定；缺失行/读失败 ⇒ 拒绝买入。
    "src/agent/pretrade.py": "A 只用 1 加严（名字前缀+PIT 是主判据；0 不参与放行）",
    # ⚠ B 组 14 处已于 2026-10-08 全部改成名字前缀（`src/utils/st_filter.py`）：
    #   hunter_strategy · news_event_gate · knowledge_graph · orchestrator · trading_daemon ·
    #   limit_up · market_breadth · replay/{asof,driver,historical_quotes,universe} ·
    #   simulation/{async_orders,execution_ledger} · data/storage/repositories
}

MIN_FILES = 2   # ⚠ 下界 = 上面白名单的基数（⛔ 防扫描塌了还全绿）。
#   ⭐ 这里**不再**是「src 里还有多少读者」—— 那数会随清理归零；
#   扫描器本身的健康由 test_scan_detects_a_planted_reader 直接喂靶保证 ✓


def _scan(root: pathlib.Path | None = None) -> dict:
    """返回 `{相对路径: [匹配到的行号…]}`（⚠ 只扫 `src/`，⛔ 不扫 scripts/ 那些一次性脚本）。

    ⚠ `root` 参数专供 `test_scan_detects_a_planted_reader` 在**假树**上喂靶 ✓

    ⚠⚠ **必须按【滑动窗口】扫，⛔ 不能按单行** —— 本仓 `A123` 已经记过这个坑逐字：
      「⚠ **单行提取器只看得见单行 SQL**，而那 65 处里多数把 FROM 写在别的行」✓
    ⭐ 我第一版正是按单行写的 ⇒ ⚠ **它把 `market_breadth.py:91` 那条多行 SELECT 漏掉了**
      （⛔ 而那条其实在读这一列）⇒ ⭐ 现改成**把连续 5 行拼起来再搜** ✓
    ⚠ 代价：命中行号是**窗口起始行**，⚠ 可能比真实行早几行（⚠ 够用了）✓
    """
    W = 8   # ⚠ 5 版漏掉 market_breadth.py（is_st 与 JOIN stocks 隔 6 行）
    root = root or ROOT
    out = {}
    for p in sorted((root / "src").rglob("*.py")):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        lines = text.split("\n")
        hits = set()
        for i in range(len(lines)):
            win = "\n".join(lines[i:i + W])
            # ⚠ 窗口里若【整窗都是注释】⇒ 不算（⛔ 免得注释里的示例被当成代码）
            if all((l.lstrip().startswith("#") or not l.strip()) for l in lines[i:i + W]):
                continue
            if any(pat.search(win) for pat in PATTERNS):
                hits.add(i + 1)
                # ⚠ 报**窗口起始行**，且把落在同一窗口里的重复压掉
                for j in range(1, W):
                    if i + j + 1 in hits:
                        hits.discard(i + j + 1)
        if hits:
            out[str(p.relative_to(root)).replace("\\", "/")] = sorted(hits)
    return out


def test_scan_detects_a_planted_reader(tmp_path):
    """⚠ 喂靶（准则 10）：把一处【已知在读死列】的代码种进一棵**假树**，`_scan` 必须命中。

    ⭐ 这一条是 `MIN_FILES` 那个下界的**真替代** —— ⚠ 旧写法把「扫描器还灵不灵」
    押在「`src/` 里碰巧还剩几个读者」上；⚠ 而读者一旦清干净，那个下界就**必然**
    要么被调成 0（闸失去意义）要么变红（挡住正当清理）。
    ⇒ ✅ 现在直接测**扫描器本身**：给它一棵只含已知坏样本的树，看它红不红 ✓
    """
    planted = tmp_path / "src" / "agent"
    planted.mkdir(parents=True)
    (planted / "planted.py").write_text(
        'q = "SELECT code FROM stocks WHERE is_st=0 ORDER BY code"\n', encoding="utf-8")
    found = _scan(tmp_path)
    assert "src/agent/planted.py" in found, (
        "⛔ 扫描器对【种进去的已知坏样本】失明 ⇒ 它已经变哑，"
        "而它此前每一秒都看起来在工作（⚠ 准则 06/10）。")
    # ⚠ 反向：同一棵假树里放一处**好**写法（名字前缀）⇒ ⛔ 不许命中
    (planted / "ok.py").write_text(
        'return nm.startswith("*ST") or nm.startswith("ST")\n', encoding="utf-8")
    assert "src/agent/ok.py" not in _scan(tmp_path), (
        "⚠ 名字前缀的好写法被误判 ⇒ 判据太宽（那会逼人加白名单，闸退化成仪式）")


def test_census_is_not_vacuous():
    """⚠ 下界（准则：数出来的闸必须断言下界，否则塌到 1 也全绿）。"""
    found = _scan()
    assert len(found) >= MIN_FILES, (
        f"⛔ 只扫出 {len(found)} 个文件在读那一列（下界 {MIN_FILES}）"
        f"⇒ 要么扫描坏了、要么真被清干净了（⚠ 后者请连带更新白名单，⛔ 别让它空着）")


def test_no_new_readers_beyond_the_allowlist():
    """⭐ 本体：**默认拒绝** —— 白名单外出现任何一处读那一列的代码 ⇒ 红。"""
    found = _scan()
    new = {f: ln for f, ln in found.items() if f not in ALLOW}
    assert not new, (
        "⛔⛔ `stocks.is_st` 是【从不填充】的死列（实测 0=7709 / NULL=908 / >=1 零行）。\n"
        "    以下【新】位置开始读它了：\n"
        + "\n".join("      %s:%s" % (f, ln) for f, ln in new.items())
        + "\n    ⭐ 那会让「排除 ST」继续静默失效，⛔ 而且是在【没人知道】的情况下。\n"
          "    ⚠ 正确做法：**用名字前缀判 ST**（见 src/agent/attribution.py:124 的写法），\n"
          "       或把它加进本测试的白名单**并写明理由**（⚠ 那等于公开承认这一处依赖死列）。")


def test_allowlist_entries_still_exist():
    """⚠ 反向：白名单里的每一条**必须仍然存在**（⛔ 防它腐烂成一份空名单）。"""
    found = _scan()
    stale = [f for f in ALLOW if f not in found]
    assert not stale, (
        "⚠ 白名单里这些文件【已经不读那一列了】（或被改名/删除）：\n"
        + "\n".join("      %s（原注：%s）" % (f, ALLOW[f]) for f in stale)
        + "\n    ⇒ ⭐ 请把它们从白名单删掉 —— ⛔ 否则白名单会慢慢变成一份【不反映现实】的名单。")


def test_guard_fails_on_a_known_bad_sample(tmp_path):
    """⚠ 喂靶（准则 10）：拿一个**已知在读死列**的样本喂进去，必须被识别。"""
    sample = 'q = "SELECT code FROM stocks WHERE is_st=0 ORDER BY code"\n'
    assert any(p.search(sample) for p in PATTERNS), "⛔ 检查器对已知坏样本全绿 ⇒ 它是哑的"
    # ⚠ 反向：一个用名字前缀的**好**写法，⛔ 不许命中
    good = 'return nm.startswith("*ST") or nm.startswith("ST")\n'
    assert not any(p.search(good) for p in PATTERNS), (
        "⚠ 用名字前缀的好写法被误判了 ⇒ 判据太宽（⚠ 那会逼人加白名单，闸会退化成仪式）")
