# -*- coding: utf-8 -*-
import pathlib
import re

p = pathlib.Path(r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102/CRITERIA-DRAFTS-20261102.md")
t = p.read_text(encoding="utf-8")
print("BYTES", len(t.encode("utf-8")), "LINES", t.count("\n") + 1)
start = t.find("A131：列名唯一来源")
end = t.find("\n", start)
s1 = t[start:end].strip()
start2 = t.find("A118：三条判据全部内容锚定")
end2 = t.find("\n", start2)
s2 = t[start2:end2].strip()
for name, s in (("A131", s1), ("A118", s2)):
    print(name, "len", len(s), "裸竖线", s.count("|"),
          "hash形", re.findall(r"\b[0-9a-f]{7,40}\b", s),
          "换行", "\n" in s)
print("A131 present", bool(s1), "A118 present", bool(s2))
