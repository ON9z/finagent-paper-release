# -*- coding: utf-8 -*-
"""最小复现: baostock 单例 socket 响应错位 —— 「请求 B 拿到响应 A」。

2026-09-19 为 stock_daily_qfq 跨代码污染立案。**全程离线, 不碰生产库, 不发网络请求。**

## 结论(本脚本证明的三条)

1. `baostock.util.socketutil.send_msg()` 只按「累积缓冲区尾部 == `<![CDATA[]]>\\n`」判断
   一条响应读完 —— **协议里没有任何「响应↔请求」配对字段(无 request id / 无 code 校验)**。
2. 一旦某次 `recv()` 抛异常(socket.timeout / RST), `send_msg` 的 `except Exception` 把异常
   吞掉并 **返回 None**, 而**该响应尚未读走的字节仍留在内核 socket 缓冲区里**。
3. 下一次 `send_msg`(为**另一只代码**发请求)会先把上一条残留响应整个读走并返回 ——
   于是「请求 000668 拿到 000665 的响应」。`ResultData.code` 会诚实地写成 `sz.000665`,
   但 `query_history_k_data_plus` 的调用方**从不校验它**(仓库 `baostock_client._query`
   只看 `rs.error_code`), 所以错位**全程静默**。

## 与实盘污染形状的对应

- 受害者 = 循环里紧邻的下一个代码 ⇒ `backfill_qfq_daily.py` 的 `_fill()` **重试**
  (sleep 5s 后同码再查)恰好让「迟到的响应」落进缓冲区, 成为下一只代码的「答案」。
- 受害块 = 源块**逐字段全等**(含日期集合) ⇒ 拿到的是**整条响应**, 不是部分字段。
- 2026-09-09 的位移窗口正好 `002910..002930`(19 码, 响应都很小 ⇒ 错位能一路链下去),
  而 499 行的大块窗口只有孤立一对(>8192B 需多次 recv ⇒ 一次多读即重同步)。

用法: C:/Users/<USER>\\AppData\\Local\\Programs\\Python\\Python311\\python.exe -X utf8 scripts/_probe_qfq_crosscode_rootcause.py
"""
import socket
import sys
import zlib

sys.path.insert(0, ".")

import baostock.common.context as bs_context          # noqa: E402
import baostock.data.messageheader as msgheader       # noqa: E402
import baostock.security.history as bs_history        # noqa: E402
import baostock.util.socketutil as bs_sock            # noqa: E402

FIELDS = "date,open,high,low,close,preclose,volume,amount,pctChg,turn,tradestatus"


def _build_response(code: str, records: list[list[str]]) -> bytes:
    """按 baostock 线上格式造一条未压缩前是 body、线上是 zlib 的响应(含尾部哨兵)。"""
    import json
    body = "\1".join([
        "0", "", "query_history_k_data_plus", "probe_user", "1", "2000",
        json.dumps({"record": records}),
        code, FIELDS, "2022-07-20", "2024-08-09", "d", "2",
    ])
    head = msgheader.to_message_header("96", len(body))       # 96 = K线Plus 响应(压缩)
    assert len(head) == 21, len(head)
    return head.encode("utf-8") + zlib.compress(body.encode("utf-8")) + b"<![CDATA[]]>\n"


class FlakySocket:
    """把「第一次 recv 超时, 但响应字节随后到达」这件事脚本化。

    script: 每个元素 = 一次 send_msg 调用期间 recv() 该吐出的字节块;
            socket.timeout 表示这次 recv 超时(模拟 30s defaulttimeout)。
    """

    def __init__(self, script):
        self.script = list(script)
        self.sent = []

    def send(self, data):
        self.sent.append(data.decode("utf-8", "replace"))

    def recv(self, n):
        if not self.script:
            raise socket.timeout("timed out")
        item = self.script.pop(0)
        if item is socket.timeout:
            raise socket.timeout("timed out")
        return item


def main():
    bs_context.user_id = "probe_user"

    # 000665 的响应先「迟到」: 第一次 recv 超时, 字节留在缓冲区; 下一次调用才被读走。
    resp_665 = _build_response(
        "sz.000665",
        [["2022-07-21", "7.67", "7.96", "7.66", "7.79", "7.67",
          "60950499", "477653633.36", "1.56", "5.37", "1"]],
    )
    resp_668 = _build_response(
        "sz.000668",
        [["2022-07-21", "11.6664", "12.1331", "11.6664", "12.004", "11.7955",
          "2183300", "31691346.0", "1.77", "1.79", "1"]],
    )

    fake = FlakySocket([socket.timeout, resp_665, resp_668])
    bs_context.default_socket = fake

    print("=" * 78)
    print("第 1 次调用: 请求 sz.000665 —— recv 抛 socket.timeout(模拟服务端迟到)")
    print("=" * 78)
    rs1 = bs_history.query_history_k_data_plus(
        "sz.000665", FIELDS, start_date="2022-07-20", end_date="2024-08-09",
        frequency="d", adjustflag="2")
    print(f"  服务端返回的 error_code   = {rs1.error_code!r}")
    print(f"  (error_code != '0' ⇒ 仓库 _query() 判为失败, 返回空 DataFrame,")
    print(f"   调用方 _fill() 于是 sleep 5s 后**重试同一只代码**)")
    print(f"  ⇒ 000665 自己的数据最终是对的(重试时读到的正是它自己迟到的响应)")

    print()
    print("=" * 78)
    print("第 2 次调用: 请求 sz.000668 —— 但缓冲区里还压着 000665 的那条响应")
    print("=" * 78)
    rs2 = bs_history.query_history_k_data_plus(
        "sz.000668", FIELDS, start_date="2022-07-20", end_date="2024-08-09",
        frequency="d", adjustflag="2")
    print(f"  我请求的代码                     = 'sz.000668'")
    print(f"  服务端返回的 error_code          = {rs2.error_code!r}   ← 成功!")
    print(f"  响应里自带的 code (rs2.code)     = {rs2.code!r}  ← 真实身份是 000665")
    print(f"  rs2.data 行数                    = {len(rs2.data)}")
    print(f"  rs2.data[0]                      = {rs2.data[0]}")

    print()
    print("=" * 78)
    print("定性")
    print("=" * 78)
    mism = rs2.code != "sz.000668"
    print(f"  请求 000668 却拿到 000665 的响应?  {'是' if mism else '否'}")
    print(f"  rs2.error_code == '0' (无任何错误可上报)? {'是' if rs2.error_code == '0' else '否'}")
    print(f"  仓库 baostock_client._query 是否校验 rs.code? 否"
          f" ⇒ 错值被当成 000668 的正常行情写库")
    print()
    print("  对应写库代码 backfill_qfq_daily.py:_fill():")
    print("      rows = [(code, _iso_date(r['date']), r['open'], ...) for _, r in df.iterrows()]")
    print("      ↑ code 来自**循环变量**(000668), 数据来自**df**(其实是 000665 的)")
    print("      ⇒ 000668 的 (code,date) 键 + 000665 的整行值")
    print()
    print("  RESULT:", "REPRODUCED" if mism and rs2.error_code == "0" else "NOT REPRODUCED")
    return 0 if (mism and rs2.error_code == "0") else 1


if __name__ == "__main__":
    sys.exit(main())
