"""多通道推送 — 交易告警通知(飞书/钉钉/企业微信/Server酱)。

借鉴 go-stock 的 feishu_bot / dingding_api 实现(webhook 推送)。

配置(环境变量, 配一个即可):
  FEISHU_WEBHOOK     — 飞书自定义机器人 webhook URL
  DINGTALK_WEBHOOK   — 钉钉机器人 webhook URL(含 access_token)
  WECOM_WEBHOOK      — 企业微信群机器人 webhook URL(https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx)
  SERVERCHAN_SENDKEY — Server酱 SendKey(https://sctapi.ftqq.com/xxx.send, 推送到微信服务号)
  飞书开放平台 API(发消息到个人):
    FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_MOBILE — App 凭证 + 接收者手机号

用法:
    from src.utils.notify import Notifier
    Notifier().send("止损告警", "300750 触发止损 -5.2%")

未配置任何通道时静默跳过(优雅降级, 不报错)。
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def _ensure_dotenv_loaded() -> None:
    """Load .env from project root — called at most once."""
    global _dotenv_loaded
    if _dotenv_loaded:
        return
    try:
        # 2026-11-05（`W10`）：凭据已移出仓库；顺序/回退/SUNSET 见 `src/utils/env_boot.py`。
        from src.utils.env_boot import load_env
        load_env(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    except Exception:
        pass
    _dotenv_loaded = True


_dotenv_loaded = False


class Notifier:
    """多通道推送器(飞书 webhook/飞书 API/钉钉/企业微信/Server酱)。"""

    def __init__(self):
        _ensure_dotenv_loaded()
        self.feishu = os.getenv("FEISHU_WEBHOOK", "")
        self.dingtalk = os.getenv("DINGTALK_WEBHOOK", "")
        self.wecom = os.getenv("WECOM_WEBHOOK", "")
        self.serverchan = os.getenv("SERVERCHAN_SENDKEY", "")
        # 飞书开放平台 API(发消息到个人)
        self.feishu_app_id = os.getenv("FEISHU_APP_ID", "")
        self.feishu_app_secret = os.getenv("FEISHU_APP_SECRET", "")
        self.feishu_mobile = os.getenv("FEISHU_MOBILE", "")
        self._feishu_token = None
        self._feishu_token_time = 0.0
        self._feishu_open_id = None

    # ── 飞书开放平台 API ──
    def _get_feishu_token(self) -> str:
        """获取飞书 tenant_access_token(2 小时缓存)。"""
        if self._feishu_token and time.time() - self._feishu_token_time < 7000:
            return self._feishu_token
        try:
            body = json.dumps({"app_id": self.feishu_app_id,
                               "app_secret": self.feishu_app_secret}).encode()
            req = urllib.request.Request(
                "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
            self._feishu_token = data.get("tenant_access_token", "")
            self._feishu_token_time = time.time()
            return self._feishu_token
        except Exception as e:
            logger.warning("飞书获取 token 失败: %s", e)
            return ""

    def _get_feishu_open_id(self) -> str:
        """手机号查 open_id(缓存)。"""
        if self._feishu_open_id:
            return self._feishu_open_id
        token = self._get_feishu_token()
        if not token:
            return ""
        try:
            body = json.dumps({"mobiles": [self.feishu_mobile]}).encode()
            req = urllib.request.Request(
                "https://open.feishu.cn/open-apis/contact/v3/users/batch_get_id?user_id_type=open_id",
                data=body, headers={"Content-Type": "application/json",
                                    "Authorization": f"Bearer {token}"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
            ul = (data.get("data") or {}).get("user_list") or []
            if ul:
                self._feishu_open_id = ul[0].get("user_id", "")
            return self._feishu_open_id
        except Exception as e:
            logger.warning("飞书查 open_id 失败: %s", e)
            return ""

    def _send_feishu_api(self, title: str, text: str) -> bool:
        """通过飞书开放平台 API 发消息到个人(需机器人能力 + 发送消息权限)。"""
        open_id = self._get_feishu_open_id()
        token = self._get_feishu_token()
        if not open_id or not token:
            return False
        try:
            content = json.dumps({"text": f"{title}\n{text}"})
            body = json.dumps({"receive_id": open_id, "msg_type": "text",
                               "content": content}).encode()
            req = urllib.request.Request(
                "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id",
                data=body, headers={"Content-Type": "application/json",
                                    "Authorization": f"Bearer {token}"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
            code = data.get("code")
            if code != 0:
                # 飞书 API 返回 code!=0(权限/频控/token失效/内容超长等)是 HTTP 200, 不抛异常;
                # 之前静默 False 查不到, 现在显式告警, 便于定位「飞书没收到」的根因。
                logger.warning("飞书发消息返回 code=%s msg=%s", code, data.get("msg"))
            return code == 0
        except Exception as e:
            logger.warning("飞书发消息失败: %s", e)
            return False

    def send(self, title: str, text: str) -> bool:
        """推送一条告警(标题 + 正文)。返回是否成功推送。

        Args:
            title: 告警标题(如 "止损告警")。
            text: 告警正文(markdown 格式)。
        """
        sent = False
        # 钉钉: markdown 卡片
        if self.dingtalk:
            self._post(self.dingtalk, {
                "msgtype": "markdown",
                "markdown": {"title": title, "text": text},
                "at": {"isAtAll": False},
            }, leg="dingtalk")
            sent = True
        # 飞书 webhook: 文本消息
        if self.feishu:
            self._post(self.feishu, {
                "msg_type": "text",
                "content": {"text": f"{title}\n{text}"},
            }, leg="feishu_webhook")
            sent = True
        # 飞书开放平台 API(发到个人)
        if self.feishu_app_id and self.feishu_app_secret and self.feishu_mobile:
            if self._send_feishu_api(title, text):
                sent = True
        # 企业微信群机器人: markdown 消息(无独立 title, 合并进 content)
        if self.wecom:
            self._post(self.wecom, {
                "msgtype": "markdown",
                "markdown": {"content": f"## {title}\n{text}"},
            }, leg="wecom")
            sent = True
        # Server酱: 推送到微信服务号(个人最简)
        if self.serverchan:
            self._post(
                f"https://sctapi.ftqq.com/{self.serverchan}.send",
                {"title": title, "desp": text},
                leg="serverchan",
            )
            sent = True
        if not sent:
            logger.debug("未配置推送通道, 跳过推送")
        return sent

    @staticmethod
    def _post(url: str, body: dict, leg: str = "?") -> None:
        req = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        # ⛔ 只记 netloc，⛔ 不记 path —— ServerChan 的 SendKey 就在 path 里
        host = urlsplit(url).netloc or "?"
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            try:
                detail = e.read()[:200].decode("utf-8", "replace")
            except Exception:
                detail = ""
            logger.warning("推送失败 leg=%s host=%s http=%s body=%s", leg, host, e.code, detail)
        except Exception as e:
            logger.warning("推送失败 leg=%s host=%s err=%s: %s", leg, host, type(e).__name__, e)


# 全局单例
_notifier: Notifier = None


def get_notifier() -> Notifier:
    global _notifier
    if _notifier is None:
        _notifier = Notifier()
    return _notifier
