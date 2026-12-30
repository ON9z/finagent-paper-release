# 凭据目录的权限收紧与恢复流程（A135 ㈠ 的落地件）

**写于**：2026-11-06 02:39:29 +0800 · **对象**：`%LOCALAPPDATA%\FinAgent\secrets\`
**决策**：用户 2026-11-06 选 ①「只收紧 ACL + 写恢复流程」（⛔ 不做 EFS，⛔ 不做外部 KMS）。

---

## 0. 一句话

凭据目录与两个文件**已从「继承父目录的 ACL」改成「自带三条显式 ACE、无继承」**，
加载入口 `src/utils/env_boot.py::load_env()` 实测仍加载 **2/2** 份文件 ——
⭐ **权限变了，读取路径没变**。

---

## 0-bis. ⚠ 本节「读取路径没变」**已被 2026-11-06 下午的裁决覆盖**

用户逐字：「把 .env 放回 `C:/Users/<USER>\finagent\.env`」+「允许改机制」。
⇒ **仓根 `.env` / `.env.local` 现在是权威文件**，本目录下的两份改成**同一个文件的硬链接**
（`os.link`，同 inode，链接数 2）——所以：

- **读取路径变了**：`load_env()` 现在的顺序是 **仓根 → 本目录（回退）**，并且回退件用
  `override=False`（⛔ 不许盖掉已生效的值）；两处取值不同会往 stderr 打**键名**告警（⛔ 不打值）。
- **ACL 那部分**（本文件主体）**仍然成立**：本目录的 ACL 收紧没有回退，两份文件仍是这个目录的子项。
- **`W10` 想防的那件事**（`git clean -Xf` 一条命令删光凭据）**仍然防着**：删掉仓根那个名字，
  内容还在本目录这个名字下。
- 守卫已同步翻转：`tests/test_env_file_is_durable.py` 的 ①（两个名字必须同 inode）
  与 ②（`.gitignore` **必须**盖住这两条）—— 两条**必须同时**成立，缺一条就是半修复（准则 17）。

⚠ **残留面（未修，如实记账）**：`src/data/market/limitup_pool_mairui.py`、`src/data/sources/itick_client.py`、
`scripts/_ds_search.py` 三处**直读本目录**、绕过 `load_env()`。硬链接未断时字面等价；
⚠ 断链（编辑器原子保存）后它们会读到旧值，而 `load_env()` 侧会打告警、这三处**不会**。

---

## 1. 决策与被放弃的两条

| 方案 | 为什么没选 |
|---|---|
| ② EFS 磁盘加密 | 证书丢失 = 凭据**全部不可恢复**；且本机是否已启用 BitLocker **未核**（见 §6） |
| ③ 外部 KMS | 需要读取凭据值做迁移 ⇒ 触碰「⛔ 不读凭据值」这条线；且引入一个**新的可用性依赖**（KMS 不可达 ⇒ 08:00 无人值守重启缺凭据） |

⚠ **必须写明的边界**：**ACL ≠ 加密**。ACL 挡的是「**本机其他非管理员用户**」这一层；
它**挡不住**：⑴ 管理员 / SYSTEM（他们本来就在 ACE 里）；⑵ 拿到磁盘的离线读取；
⑶ 以本用户身份运行的任何进程。⇒ 选 ① 是把「能被同机低权限进程顺手读走」这条面关掉，
⛔ **不是**「凭据已加密」。这条边界写在这里，防止下一个人把它读成「加密已完成」。

---

## 2. 实测：改前 / 改后（逐字，`Get-Acl`）

### 2.1 改前（2026-11-06 02:3x，⛔ 未改任何东西时拍的）

```
DIR  InheritanceProtected=False
  NT AUTHORITY\SYSTEM | FullControl | Inherited=True
  BUILTIN\Administrators | FullControl | Inherited=True
  <HOSTNAME>\<USER> | FullControl | Inherited=True
FILE .env  InheritanceProtected=False
  NT AUTHORITY\SYSTEM | FullControl | Inherited=True
  BUILTIN\Administrators | FullControl | Inherited=True
  <HOSTNAME>\<USER> | FullControl | Inherited=True
FILE .env.local  InheritanceProtected=False
  NT AUTHORITY\SYSTEM | FullControl | Inherited=True
  BUILTIN\Administrators | FullControl | Inherited=True
  <HOSTNAME>\<USER> | FullControl | Inherited=True
```

⚠ 改前**没有** `Users` / `Everyone` 这类宽 ACE —— 所以本笔收紧的不是「当前有谁多读了」，
而是**「继承」这个依赖**：父目录（`…\Local\FinAgent` → `…\Local` → 用户配置目录）**任何一层**
将来被加宽（加 `Users`、加 `Authenticated Users`），本目录会**自动跟着变宽，且没有任何告警**。
⇒ 本笔把它切断（准则 20 的形态：隐患不是不存在，是被「父目录恰好没被加宽」挡着）。

### 2.2 改后

```
DIR  InheritanceProtected=True
  NT AUTHORITY\SYSTEM | FullControl | Inherited=False
  BUILTIN\Administrators | FullControl | Inherited=False
  <HOSTNAME>\<USER> | FullControl | Inherited=False
FILE .env  InheritanceProtected=True
  NT AUTHORITY\SYSTEM | FullControl | Inherited=False
  BUILTIN\Administrators | FullControl | Inherited=False
  <HOSTNAME>\<USER> | FullControl | Inherited=False
FILE .env.local  InheritanceProtected=True
  NT AUTHORITY\SYSTEM | FullControl | Inherited=False
  BUILTIN\Administrators | FullControl | Inherited=False
  <HOSTNAME>\<USER> | FullControl | Inherited=False
```

判据：**三个对象的 `Inherited` 全为 `False`** ⇒ 继承已切断、ACE 全是显式的。
（⚠ 反向：只要任何一个回 `True`，就说明有人用 `/inheritance:e` 恢复了继承。）

### 2.3 用的命令（可复跑；⚠ 在 Git Bash 里必须加 `MSYS_NO_PATHCONV=1`）

```bash
export MSYS_NO_PATHCONV=1
D='C:/Users/<USER>\AppData\Local\FinAgent\secrets'
icacls "$D" /inheritance:r \
  /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' \
           '*S-1-5-21-3148585921-1928356654-3643077311-1001:(OI)(CI)F' /T /C
icacls "$D\.env"      /inheritance:r /grant:r '*S-1-5-18:F' '*S-1-5-32-544:F' '*S-1-5-21-3148585921-1928356654-3643077311-1001:F'
icacls "$D\.env.local" /inheritance:r /grant:r '*S-1-5-18:F' '*S-1-5-32-544:F' '*S-1-5-21-3148585921-1928356654-3643077311-1001:F'
```

⚠ **为什么用 SID 而不是名字**：本机是中文 Windows，`icacls` 输出与账户名都有本地化
（本次实测输出就是 GBK 乱码）。SID 不随语言变 ⇒ 命令可复制、可复跑。
⚠ 且 `/grant` 用 `:r`（replace），⛔ 不是 `:g`（append）—— 后者会把旧 ACE 留着。

---

## 3. 复验（三条，都可复跑）

```powershell
# ① ACL（期望：三个对象都 InheritanceProtected=True，且所有 ACE 的 Inherited=False）
powershell -NoProfile -Command "$p='C:/Users/<USER>\AppData\Local\FinAgent\secrets'; $a=Get-Acl $p; 'DIR InheritanceProtected=' + $a.AreAccessRulesProtected; $a.Access | % { $_.IdentityReference + ' | ' + $_.FileSystemRights + ' | Inherited=' + $_.IsInherited }"

# ② 加载入口仍然拿得到（期望：loaded files = 2）
#    见 §4.3 的 Python 片段

# ③ 键名清单（期望：20 个键名已定义 · 16 个有值 · 4 个为空、⛔ 0 个值被打印）
#    见 §4.2 与 §4.3
```

**实测（2026-11-06 02:3x，改完立刻跑的）**：

```
secrets_dir = C:/Users/<USER>\AppData\Local\FinAgent\secrets
loaded files = 2
   C:/Users/<USER>\AppData\Local\FinAgent\secrets\.env
   C:/Users/<USER>\AppData\Local\FinAgent\secrets\.env.local
PATH_EXISTS: True
NO_VALUE_PRINTED: True
```

---

## 4. 恢复流程（凭据丢失 / 换机 / 目录被删）

### 4.1 恢复的形态

⭐ **恢复 = 在同一个路径重新造出这两个文件**，键名照 §4.2，值从发行方重新取。
⛔ **不需要改任何代码** —— `env_boot.py` 的路径由 `LOCALAPPDATA` 推导，⛔ 不写死盘符。

**加载顺序（⛔ 不可反）**：`FINAGENT_SECRETS_DIR`（若有）→ 默认目录下的 `.env` → 同目录 `.env.local`（`override=True`）。
⚠ 仓根 `.env` / `.env.local` 只是**过渡回退**（只在外部目录一份都没加载到时才走）；
它的 SUNSET 核对日是 **2026-11-12**，见 `src/utils/env_boot.py` 文件头。

### 4.2 键名清单（⚠ 只有名字，⛔ 无值；20 个）

```
DEEPSEEK_API_KEY  DINGTALK_WEBHOOK  EM_API_KEY  FEISHU_APP_ID  FEISHU_APP_SECRET
FEISHU_MOBILE  FEISHU_WEBHOOK  HITHINK_FINANCE_API_KEY  ITICK_BASE_URL  ITICK_TOKEN
MAIRUI_LICENCE  OPENAI_API_KEY  QWEN_API_KEY  SERVERCHAN_SENDKEY  TQ_PASSWORD
TQ_USER  TUSHARE_TOKEN  WECHAT_WEBHOOK_URL  WECOM_WEBHOOK  ZZSHARE_TOKEN
```

复跑：`grep -hoE '^[A-Za-z_][A-Za-z0-9_]*=' <两个文件> | sed 's/=$//' | sort -u`

⚠ **来源一列本笔不填**：这些值的发行方（哪家控制台、谁的账号）**本笔未核**，
⛔ 不编。⚠ 而**恢复流程不依赖这张表**：真实来源应记在**运营者自己的密码管理器**里，
⛔ 不该再复制一份进仓库 —— 复制进仓库就是把刚搬出去的东西又搬回来。

### 4.3 恢复后必须跑的两条自证

```bash
# ① 加载入口（只打路径数，⛔ 不打值）
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -c "
import sys; sys.path.insert(0,r'C:/Users/<USER>/finagent')
from src.utils.env_boot import load_env
got = load_env(r'C:/Users/<USER>/finagent')
print('loaded files =', len(got))
for p in got: print('  ', p)
"

# ② 逐键「存在且非空」（只打键名与 OK/MISSING，⛔ 不打值）
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -c "
import sys; sys.path.insert(0,r'C:/Users/<USER>/finagent')
from src.utils.env_boot import load_env
load_env(r'C:/Users/<USER>/finagent')
import os
keys='DEEPSEEK_API_KEY DINGTALK_WEBHOOK EM_API_KEY FEISHU_APP_ID FEISHU_APP_SECRET FEISHU_MOBILE FEISHU_WEBHOOK HITHINK_FINANCE_API_KEY ITICK_BASE_URL ITICK_TOKEN MAIRUI_LICENCE OPENAI_API_KEY QWEN_API_KEY SERVERCHAN_SENDKEY TQ_PASSWORD TQ_USER TUSHARE_TOKEN WECHAT_WEBHOOK_URL WECOM_WEBHOOK ZZSHARE_TOKEN'.split()
bad=[k for k in keys if not (os.environ.get(k) or '').strip()]
print('present = %d/%d' % (len(keys)-len(bad), len(keys)))
print('MISSING =', bad if bad else '（无）')
"
```

判据：**① = 2 份 · ② = 20 个键名全部已定义**。
⚠ **⛔ 不是「20/20 有值」** —— 现状实测 **16/20 有值**，另 4 个是**空串**：

```
present = 16/20
MISSING = ['DINGTALK_WEBHOOK', 'FEISHU_WEBHOOK', 'WECHAT_WEBHOOK_URL', 'WECOM_WEBHOOK']
```

⚠ 这 4 个**不是缺失**，是**渠道未启用**：`src/utils/notify.py:53-55` 的默认值就是 `""`，
`Notifier.send()` 逐条 `if self.dingtalk:` / `if self.feishu:` / `if self.wecom:` 守卫
⇒ 空串 = 该通道**跳过**，⛔ 不会 POST 到空 URL。
⭐ 而**有值**的通道是另外三条：飞书开放平台 API（`FEISHU_APP_ID`/`SECRET`/`MOBILE`）、
`SERVERCHAN_SENDKEY`。⇒ 恢复后的判据应是「**16 个有值 + 4 个已知空**」，⛔ 不是一刀切 20/20。
⚠ 若恢复后那 4 个**变成有值**或**有值那 16 个里任何一个变空**，都要单独说明 —— 前者 = 有人新接了一条通道，
后者 = 真丢了凭据。

### 4.4 恢复后必须重做 ACL

⭐ **新建的文件会继承父目录的 ACL** ⇒ 必须**再跑一次 §2.3 的命令**，
然后用 §3 的 ① 复核 `Inherited=False`。
⚠ 忘了这一步 = 恢复了凭据、同时把刚切断的继承又接回去 —— 而**没有任何报错**。

---

## 5. 本笔踩到并修掉的一个坑（⚠ 复跑者必读）

第一次执行时，目录用了带 `(OI)(CI)` 的授权，两个**文件**也一并 `/T` 处理 ⇒
结果：文件的继承被切断了（`InheritanceProtected=True`），**但一条 ACE 都没继承到**
（`Get-Acl` 的 `Access` 为空）⇒ **空 DACL = 拒绝所有人**，包括加载进程。

修法：**文件必须用不带 `(OI)(CI)` 的 `:(F)` 单独授一次**（见 §2.3 的后两行）。

⭐ 教训形状：`/inheritance:r` 与 `/grant:r` 是**两条独立动作**，
而「继承已切断」这个读数**在两条都成功和只成功第一条时长得一模一样**
（两者都是 `AreAccessRulesProtected=True`）⇒ ⭐ **判据必须同时看 `Inherited` 与 ACE 条数**，
⛔ 不能只看 `InheritanceProtected`。本笔是改完立刻 `Get-Acl` 才发现 Access 列表是空的。

---

## 6. 未核（照实写，⛔ 不写成结论）

1. **BitLocker / 磁盘加密状态未核**：`Get-BitLockerVolume -MountPoint 'C:'` 返回
   `PermissionDenied (0x80041003)`（非管理员）⇒ ⛔ 不能据此说「盘未加密」，也⛔ 不能说「已加密」。
   ⇒ 这条是 §1「ACL ≠ 加密」那条边界的**量化缺口**：磁盘层面到底有没有加密，今天**判不了**。
2. **恢复来源未核**：20 个键各自的发行方 / 账号归属，本笔未核（见 §4.2）。
3. **本文未演练「整目录被删」的恢复**：§4 是流程，⛔ 不是已跑过的演练。
   ⚠ 演练要新建文件 ⇒ 会覆盖现有凭据 ⇒ 属破坏性动作，本笔不做。
