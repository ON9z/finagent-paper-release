# -*- coding: utf-8 -*-
"""v8 遗忘闸门：四面 Δpp、checkpoint 哈希、过/不过（顾问 Q1/Q4 口径）。"""
from __future__ import annotations
import hashlib,json,pathlib
TMP=pathlib.Path('logs/tmp/_mc4')
def main():
    p=TMP/'_v8_multiface.log'
    faces={}
    for line in p.read_text(encoding='utf-8',errors='replace').splitlines():
        if line.startswith('FACE '):
            parts=line.split(); f=parts[1]; d=eval(line.split('FACE '+f+' ')[1])
            faces[f]=d
    refs={"A":0.767,"B":1.0,"C":1.0,"D":0.92}   # A 为 v1 span 同题（schema 不同，须做 span 对齐复评）
    ad=TMP/'_adapter_quote_v8'/'adapter_model.safetensors'
    h=hashlib.sha256(ad.read_bytes()).hexdigest()[:16] if ad.exists() else None
    print('| 面 | n | E(v8) | best_hist | Δpp | 闸门(≥-2) |')
    ok=True
    for f in ('A','B','C','D'):
        if f not in faces: print(f, 'MISSING'); ok=False; continue
        e=faces[f]['E']; d=(e-refs[f])*100
        g=d>=-2.0; ok=ok and g
        print(f'| {f} | {faces[f]["n"]} | {e:.3f} | {refs[f]:.3f} | {d:+.1f} | {"PASS" if g else "FAIL"} |')
    print('checkpoint_sha256_16',h)
    print('GATE','PASS' if ok else 'FAIL','(A 需 span 对齐复评后才可算最终)')
    return 0
if __name__=='__main__': raise SystemExit(main())
