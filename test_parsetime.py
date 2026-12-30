import sys
sys.path.insert(0, ".")
from src.data.news.scraper import _parse_time

print("str  '1786630397' =>", _parse_time("1786630397"))
print("int  1786630397   =>", _parse_time(1786630397))
print("int  1786630397000 =>", _parse_time(1786630397000))
