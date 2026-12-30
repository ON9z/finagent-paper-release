"""§5③ 不可变预注册登记簿 — append-only JSONL + 链式哈希。

背景(v3 框架 §5③, 见 docs/factor-composite-framework.md):
  代理族诊断要升「维度级」结论前必须先预注册(先登记要测的独立构念/窗口/成本假设/成败判据, 再跑再结论),
  否则族选择就是事后挑 —— 2026-09-14 三缺陷之一(预注册缺失)。

不可变机制 = append-only + 链式哈希:
  - 每条含 prev_hash = sha256(上一条原文), 只允许 append, 无 edit/delete。
  - 链头哈希另存 preregistry.chainhash, verify() 重算整链比对, 事后回插/篡改会断链。
  - 诚实上限: 非 git 单人环境, 这只防「自己骗自己」(事后回插被对账抓到), 不防外部——不假装更强。

实现层核对(#312 教训, 哈希前必做)——注意: 这是「人工承诺, 非自动验证」:
  预注册冻结的是「判据」, 不验证「构念是否在代码里正确实现」。#PR-002 曾把 dt_inst_net.notna()
  (龙虎榜可见性) 当「净买入」哈希——构念语义对、实现错, 冻结挡不住。故必填:
    - construct_semantics: 构念语义(人话), 如「净买入=当日龙虎榜机构席位净买入额>0」。
    - construct_impl_check: 代码逐行对照语义的核对记录 + 核对人 + 结论。
      只验「填了」不验「填对」; 同一 session 先写实现再「独立核」非真独立(独立核=独立 session/人/隔时)。
  数据层核对(V4.1 教训, 更深一层, 哈希前必做):
    实现层只能验「代码 vs 语义文本」, 验不了「语义文本 vs 现实」。中间表字段(单位/复权/时间对齐/PIT/含义)
    若错, 预注册抓不到。故必填:
    - construct_data_check: 列出中间表 + 关键假设 + 抽样手工核对 3-5 个 + 结果。
  分层验证(#310 迭代速度教训): tier=high(上组合/配权重)=三层核对+OOS+检验力; medium(过滤器/叠加层)
  =语义+实现核对, 缩短; low(记录/探索)=只记录+标证据级别, 不预注册。economic_significance_floor
  (可选, 冻结「年化改善<X% 即使显著也不立项」的阈值, 防事后移动)。
  缺任一必填拒绝登记(缺就报「缺必填字段」)。

用法:
    python -m src.agent.preregistry append --dimension 板块内相对强弱 --construct 相对行业指数超额 \
        --factor sector_rel_ret --windows 5,10,20 --direction high \
        --semantics "相对行业指数超额=个股收益-所属行业指数同期收益" \
        --impl-check "核对 factor_library._sector_rel_ret: 减号两侧是否同行业同期; 结论=pass; 核对人=..." \
        --data-check '{"tables":["stock_daily_qfq","stocks"],"assumptions":["industry_sw_l1为当前快照无PIT"],"sample_checks":["抽样3-5个手工核对"]}' \
        --tier medium --econ-floor "0.6%/年" \
        --cost '{"turnover":"10%/period"}' \
        --success '["有效独立构念>=2","全族同号","二项符号检验p<0.05"]' \
        --failure '["族内正负不一致"]' --oos-lock 2026-06-30 --note "..."
    python -m src.agent.preregistry verify
    python -m src.agent.preregistry list
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "GENESIS"  # 首条 prev_hash 标记(无前驱)
DEFAULT_PATH = Path(__file__).resolve().parent.parent.parent / "docs" / "v3-preregistry.jsonl"
DEFAULT_CHAINHASH = Path(__file__).resolve().parent.parent.parent / "docs" / "v3-preregistry.chainhash"

_REQUIRED = ("dimension", "construct", "factor", "windows", "direction",
             "construct_semantics", "construct_impl_check",
             "tier", "construct_data_check")


def _serialize(obj: dict) -> str:
    """确定性序列化(排序键+紧凑分隔) — 哈希须作用于写入的精确字节。"""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _line_hash(line: str) -> str:
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


def _read_lines(path: Path) -> list[str]:
    """读全部非空行, 去尾部换行(兼容 CRLF/LF), 返回原文串。"""
    if not path.exists():
        return []
    out: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s:
            out.append(s)
    return out


class Preregistry:
    """append-only + 链式哈希的预注册登记簿。"""

    def __init__(self, path: Path | None = None, chainhash_path: Path | None = None):
        self.path = Path(path) if path else DEFAULT_PATH
        self.chainhash_path = Path(chainhash_path) if chainhash_path else DEFAULT_CHAINHASH

    def _head(self) -> str:
        lines = _read_lines(self.path)
        return _line_hash(lines[-1]) if lines else GENESIS

    def append(self, entry: dict) -> dict:
        """校验必填字段(含实现层核对), 填 id/registered_at/prev_hash, 追加写 + 更新链头哈希。返回落盘的完整条目。"""
        missing = [k for k in _REQUIRED if k not in entry or not entry.get(k)]
        if missing:
            raise ValueError(f"缺必填字段: {missing}")
        record = dict(entry)
        record.setdefault("id", uuid.uuid4().hex[:12])
        record.setdefault("registered_at",
                          datetime.now(timezone.utc).isoformat(timespec="seconds"))
        record["prev_hash"] = self._head()
        line = _serialize(record)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
        self._write_chainhead(_line_hash(line))
        return record

    def _write_chainhead(self, head: str) -> None:
        meta = {"head": head, "count": len(_read_lines(self.path)),
                "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self.chainhash_path.write_text(_serialize(meta) + "\n", encoding="utf-8", newline="\n")

    def entries(self) -> list[dict]:
        out = []
        for s in _read_lines(self.path):
            try:
                out.append(json.loads(s))
            except json.JSONDecodeError as e:
                raise ValueError(f"登记簿含非 JSON 行(被篡改?): {s[:60]}... {e}") from e
        return out

    def verify(self) -> dict:
        """重算整链: 每条 prev_hash 必须 == 上一条 hash; 链头必须 == 存储的 chainhash。"""
        lines = _read_lines(self.path)
        prev = GENESIS
        ok = True
        errors: list[str] = []
        for i, s in enumerate(lines, 1):
            try:
                rec = json.loads(s)
            except json.JSONDecodeError as e:
                ok = False
                errors.append(f"第{i}行非 JSON: {e}")
                break
            if rec.get("prev_hash") != prev:
                ok = False
                errors.append(f"第{i}行 prev_hash={rec.get('prev_hash')} != 前驱 {prev}")
            prev = _line_hash(s)
        stored = None
        if self.chainhash_path.exists():
            try:
                stored = json.loads(self.chainhash_path.read_text(encoding="utf-8")).get("head")
            except json.JSONDecodeError:
                stored = None
        if stored is not None and stored != prev:
            ok = False
            errors.append(f"链头不符: 重算 {prev} != 存储 {stored}")
        return {"ok": ok, "n_entries": len(lines), "head": prev, "stored": stored,
                "errors": errors}


def _parse_json_or_str(s: str | None):
    if s is None:
        return None
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        return s


def _parse_windows(s: str) -> list[int]:
    return [int(x) for x in s.split(",") if x.strip()]


def _reg(args) -> Preregistry:
    return Preregistry(path=getattr(args, "path", None) or None,
                       chainhash_path=getattr(args, "chainhash", None) or None)


def _cmd_append(args) -> int:
    entry = {
        "dimension": args.dimension,
        "construct": args.construct,
        "factor": args.factor,
        "inputs": _parse_json_or_str(args.inputs),
        "windows": _parse_windows(args.windows),
        "direction": args.direction,
        "construct_semantics": args.semantics,
        "construct_impl_check": _parse_json_or_str(args.impl_check),
        "construct_data_check": _parse_json_or_str(args.data_check),
        "tier": args.tier,
        "economic_significance_floor": _parse_json_or_str(args.econ_floor),
        "cost_assumptions": _parse_json_or_str(args.cost),
        "success_criteria": _parse_json_or_str(args.success),
        "failure_criteria": _parse_json_or_str(args.failure),
        "oos_lock": args.oos_lock,
        "note": args.note,
    }
    entry = {k: v for k, v in entry.items() if v is not None}
    try:
        rec = _reg(args).append(entry)
    except ValueError as e:
        print(f"[拒绝] {e}", file=sys.stderr)
        return 2
    print(f"[已登记] {rec['id']} @ {rec['registered_at']}")
    print(f"  {rec['dimension']} / {rec['construct']} / {rec['factor']} "
          f"windows={rec['windows']} direction={rec['direction']}")
    if rec.get("oos_lock"):
        print(f"  oos_lock={rec['oos_lock']}")
    return 0


def _cmd_verify(args) -> int:
    reg = _reg(args)
    r = reg.verify()
    print(f"登记簿: {reg.path}")
    print(f"条目数: {r['n_entries']}, 链头: {r['head']}, 存储: {r['stored']}")
    if r["ok"]:
        print("✅ 链完整")
        return 0
    print("❌ 链断裂:")
    for e in r["errors"]:
        print(f"  - {e}")
    return 1


def _cmd_list(args) -> int:
    entries = _reg(args).entries()
    if not entries:
        print("(空)")
        return 0
    for e in entries:
        print(f"{e.get('id')} | {e.get('registered_at')} | {e.get('dimension')} / "
              f"{e.get('construct')} | {e.get('factor')} {e.get('windows')} "
              f"{e.get('direction')}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="§5③ 不可变预注册登记簿")
    ap.add_argument("--path", default=None, help="登记簿路径(默认 docs/v3-preregistry.jsonl)")
    ap.add_argument("--chainhash", default=None, help="链头文件路径(默认 docs/v3-preregistry.chainhash)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("append", help="追加一条预注册(只 append 无 edit/delete)")
    pa.add_argument("--dimension", required=True)
    pa.add_argument("--construct", required=True)
    pa.add_argument("--factor", required=True)
    pa.add_argument("--inputs", default=None, help="JSON 数组(因子输入列)")
    pa.add_argument("--windows", required=True, help="逗号分隔 int, 如 5,10,20")
    pa.add_argument("--direction", default="high", choices=["high", "low"])
    pa.add_argument("--semantics", required=True, help="构念语义(人话), 如 '净买入=当日龙虎榜机构席位净买入额>0'")
    pa.add_argument("--impl-check", required=True, help="实现层核对(人工承诺,非自动验证): 代码逐行对照语义+核对人+结论(JSON 或文本)")
    pa.add_argument("--data-check", required=True, help="数据层核对: 中间表+关键假设+抽样手工核对3-5个+结果(JSON 或文本)")
    pa.add_argument("--tier", default="high", choices=["high", "medium", "low"], help="分层验证: high=上组合/配权重(三层核对+OOS+检验力); medium=过滤器/叠加层(语义+实现核对,缩短); low=记录/探索(只记录+证据级别)")
    pa.add_argument("--econ-floor", default=None, help="经济意义下限(冻结阈值,防事后移动), 如 '0.6%/年'")
    pa.add_argument("--cost", default=None, help="成本假设 JSON 或自由文本")
    pa.add_argument("--success", default=None, help="成功判据 JSON 或自由文本")
    pa.add_argument("--failure", default=None, help="失败判据 JSON 或自由文本")
    pa.add_argument("--oos-lock", default=None, help="OOS 锁定时段(该日期前为样本内)")
    pa.add_argument("--note", default=None)
    pa.set_defaults(func=_cmd_append)

    pv = sub.add_parser("verify", help="对账整链")
    pv.set_defaults(func=_cmd_verify)

    pl = sub.add_parser("list", help="列出全部登记")
    pl.set_defaults(func=_cmd_list)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
