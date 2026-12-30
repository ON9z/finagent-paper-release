# -*- coding: utf-8 -*-
"""程序蒸馏共用：学生提示词（训练与评测必须同一份）+ 程序抽取。"""
from __future__ import annotations
import json,re,sys,pathlib
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))

def build_user(question: str, rows) -> str:
    """训练/评测同一模板。rows 为 list[dict]。"""
    return f"问题：{question}\n\nrows：\n" + json.dumps(rows, ensure_ascii=False)

def extract_prog(text: str) -> str:
    """从学生输出里抽 solve 函数源码（无 markdown 时原样）。"""
    if not text: return ""
    m=re.search(r"```(?:python)?\s*(.*?)```", text, re.S)
    code=(m.group(1) if m else text).strip()
    m2=re.search(r"(def solve\(.*)", code, re.S)
    return (m2.group(1).strip() if m2 else "")

def raw_system() -> str:
    """训练系统的逐字副本（从训练器读，避免两处漂移）。"""
    src=(HERE/'mc4_qlora_train.py').read_text(encoding='utf-8')
    m=re.search(r'RAW_SYSTEM\s*=\s*\((.*?)\)\n', src, re.S)
    if not m: raise SystemExit('RAW_SYSTEM 读不到')
    parts=re.findall(r'"([^"]*)"', m.group(1))
    return ''.join(parts)
