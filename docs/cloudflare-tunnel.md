# Cloudflare Tunnel（延后 runbook，本期不执行）

本文件只记录将来把**本机只读网关**接到公网的最小步骤。本期不安装
cloudflared、不创建隧道、不发布 DNS。公网展示当前走 HF Static Space。

## 前置

- 一个托管在 Cloudflare 的域名；
- Cloudflare 账号；
- 本机已能运行 `127.0.0.1:8900` 网关与 `127.0.0.1:8899` 面板；
- `8888` 已被防火墙阻断在非 loopback 之外（注意：这不阻止本机浏览器
  访问 `127.0.0.1:8888/api/run_daily`，见 beta-guide 的残余风险）。

## 建隧道

```powershell
# 安装 cloudflared 后
cloudflared tunnel login
cloudflared tunnel create finagent-beta
cloudflared tunnel route dns finagent-beta beta.example.com
```

配置 ingress（只指向网关，不指向 8888/8899）：

```yaml
tunnel: finagent-beta
credentials-file: C:\Users\<user>\.cloudflared\<tunnel-id>.json
ingress:
  - hostname: beta.example.com
    service: http://127.0.0.1:8900
  - service: http_status:404
```

```powershell
cloudflared tunnel run finagent-beta
```

## Access

在 Cloudflare Zero Trust 为 `beta.example.com` 建 Access application：

- 策略：allow，条件为指定邮箱列表或一次性邮箱 OTP；
- session 时长按邀请范围设置；
- 不把 Access 关掉当“简化”。

## 验收

- 未登录访问公网 URL 被 Access 拦截；
- 登录后能看到网关 dashboard；
- 直连源站 `http://<public-ip>:8900` 不可达；
- `8888` 与 `8899` 不在任何公网 hostname 上；
- 网关仍只绑 loopback；`/api/v1` 的 Bearer key 仍生效；
- 日志/页面无 secret、邀请码、key hash。

## 回滚

停止 `cloudflared tunnel run`，删除 DNS route / Access application；
网关进程只关 8900，不动 8888/8899。
