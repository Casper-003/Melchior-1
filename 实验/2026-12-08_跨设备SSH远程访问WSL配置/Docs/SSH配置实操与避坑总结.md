# 跨设备 SSH 远程访问 WSL 配置：实操、疑惑复盘与避坑总结

> 实验日期：2026-12-08  
> 适用场景：一台 Windows 11（WSL 2 Ubuntu）作为服务端主机，通过 EasyTier 组网，供多台 Windows 10 与安卓设备远程命令行访问。

---

## 一、实验目标与方案选型

### 1.1 目标拓扑

- **服务端主机**：Windows 11 专业版 + WSL 2（默认发行版 `Ubuntu`）
- **虚拟局域网**：EasyTier（所有设备加入同一网络，主机分配 `<EasyTier虚拟IP>`，例如 `10.126.126.x`）
- **客户端设备（共 4 台）**：
  - 2 台 Windows 10 电脑：使用系统自带 **Windows Terminal**（OpenSSH Client）
  - 2 台安卓设备：使用 **Termius**

### 1.2 两种主流方案对比

| 维度 | 方案 A：Windows OpenSSH Server + `DefaultShell=wsl.exe`（**本次采用**） | 方案 B：WSL 内部 `openssh-server` + 镜像网络/端口转发 |
| :--- | :--- | :--- |
| **认证主体** | **Windows 侧**（使用 Windows 用户名与 Windows 公钥文件） | **WSL 侧**（使用 Ubuntu 用户名与 `~/.ssh/authorized_keys`） |
| **WSL 休眠唤醒** | **支持**：即使 Ubuntu 处于 `Stopped` 状态，SSH 连入时自动拉起 | **需先运行**：WSL 与内部 `sshd` 必须处于运行状态 |
| **网络复杂度** | 极简：仅需配置 Windows 防火墙放行 22 端口 | 较复杂：需配置 `.wslconfig` 镜像网络或 `netsh portproxy` |
| **适用场景** | 日常终端 SSH 敲命令、Linux 基础学习、轻量维护 | VS Code Remote-SSH、SFTP/SCP/rsync 直连 Linux 文件系统 |

本次以学习基础 Linux 命令、低维护成本、随时唤醒 WSL 为核心诉求，因此选用 **方案 A**。

---

## 二、配置前状态检查方法

在动手配置前，可先确认本机两侧的 SSH 服务现状。

### 2.1 Windows 侧检查（PowerShell）

```powershell
# 1. 查看 sshd 服务是否存在及运行状态
Get-Service -Name sshd -ErrorAction SilentlyContinue

# 2. 查看 OpenSSH Server 可选功能是否安装（需管理员权限）
Get-WindowsCapability -Online -Name OpenSSH.Server*

# 3. 检查 22 端口是否处于监听状态
Get-NetTCPConnection -LocalPort 22 -State Listen -ErrorAction SilentlyContinue

# 4. 检查现有 SSH 防火墙规则
Get-NetFirewallRule -Name *ssh* -ErrorAction SilentlyContinue | Select-Object Name, Enabled, Profile, Direction, Action
```

### 2.2 WSL（Ubuntu）侧检查（若采用方案 B 时使用）

```bash
dpkg -s openssh-server | grep Status
systemctl status ssh        # 未启用 systemd 时改用：sudo service ssh status
ss -tlnp | grep sshd
```

---

## 三、SSH 配置基本步骤（含命令含义与预计输出）

> 为保障仓库隐私安全，下文中个人主机用户名以 `<Windows用户名>` 替代，EasyTier 分配的虚拟 IP 以 `<EasyTier虚拟IP>`（如 `10.126.126.x`）替代。

### 3.1 Windows 11 服务端配置（管理员 PowerShell）

右键开始菜单打开 **「终端(管理员)」**，依次执行以下步骤：

#### 步骤 1：安装 OpenSSH Server
```powershell
$cap = (Get-WindowsCapability -Online | Where-Object Name -like 'OpenSSH.Server*').Name
Add-WindowsCapability -Online -Name $cap
```
- **含义**：检索 Windows 可选功能中的 `OpenSSH.Server` 完整包名并联网安装。
- **预计输出**：第一行无输出；第二行结束后显示 `Online : True`、`RestartNeeded : False` 且无红字报错即安装成功。

#### 步骤 2：启动服务并设置开机自启
```powershell
Start-Service sshd
Set-Service -Name sshd -StartupType Automatic
```
- **含义**：立即启动 `sshd` 后台服务，并将启动类型设为 `Automatic`（开机自启）。
- **预计输出**：无报错即成功。

#### 步骤 3：放行防火墙 22 端口（适配 EasyTier 虚拟网卡）
```powershell
if (!(Get-NetFirewallRule -Name "OpenSSH-Server-In-TCP" -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -DisplayName 'OpenSSH Server (sshd)' -Enabled True -Direction Inbound -Protocol TCP -Action Allow -LocalPort 22
}
Set-NetFirewallRule -Name "OpenSSH-Server-In-TCP" -Profile Any
```
- **含义**：确保存在入站 TCP 22 端口放行规则，并将其作用范围从仅 `Private` 扩大到 **`Any`**（覆盖专有、公用、域网络），避免 EasyTier 虚拟网卡被识别为公用网络时遭拦截。
- **预计输出**：若规则已自动创建则无输出（或打印新建规则详情）；`Set-NetFirewallRule` 无报错即生效。

#### 步骤 4：设置 SSH 默认 Shell 为 WSL
```powershell
New-ItemProperty -Path "HKLM:\SOFTWARE\OpenSSH" -Name DefaultShell -Value "C:\Windows\System32\wsl.exe" -PropertyType String -Force
```
- **含义**：在注册表写入 `DefaultShell`，让 SSH 登录认证通过后直接拉起 `wsl.exe` 进入默认 Linux 发行版，而非进入 `cmd.exe`。
- **预计输出**：打印写入的注册表键值，`DefaultShell : C:\Windows\System32\wsl.exe`。

#### 步骤 5：验证服务与端口监听
```powershell
Get-Service sshd
Get-NetTCPConnection -LocalPort 22 -State Listen
```
- **预计输出**：`sshd` 的 `Status` 为 `Running`；22 端口出现 `0.0.0.0` 与 `::` 的 `Listen` 记录。

---

### 3.2 服务端本机自测免密登录（推荐）

由于当前 Windows 账户属于 **Administrators 管理员组**，且绑定微软账户后密码登录容易触发认证失败，推荐直接配置 **ED25519 公钥免密登录**。

在服务端 **管理员 PowerShell** 执行：

```powershell
# 1. 生成本机密钥对（提示保存路径和密码短语时，直接连按 3 次回车使用默认空密码短语）
ssh-keygen -t ed25519

# 2. 将公钥登记进管理员专用的免密白名单文件
Get-Content "$env:USERPROFILE\.ssh\id_ed25519.pub" | Add-Content "C:\ProgramData\ssh\administrators_authorized_keys"

# 3. 收紧白名单文件权限（仅执行这一次即可）
icacls.exe "C:\ProgramData\ssh\administrators_authorized_keys" /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"
```

接着进行本机自测：

```powershell
ssh <Windows用户名>@localhost
```

- **首次连接**：提示 `Are you sure you want to continue connecting (yes/no/[fingerprint])?`，输入 `yes` 回车信任主机指纹。
- **成功标志**：无需输入密码，几秒后命令行提示符切换为 Ubuntu 终端（如 `<Ubuntu用户名>@<主机名>:/mnt/c/Users/<Windows用户名>$`）。

---

### 3.3 Windows 10 客户端配置（原生 Windows Terminal）

Windows 10（1809 及以上版本）默认内置 **OpenSSH Client**，**客户端角色无需启动后台服务，也不用修改防火墙**。每台 Win10 按以下 3 步配置：

#### 步骤 1：确认客户端可用并生成密钥对
在 Win10 打开 **Windows Terminal**：
```powershell
# 确认 ssh 命令已内置（若找不到，可在“设置 -> 应用 -> 可选功能”安装 OpenSSH 客户端）
ssh -V

# 生成该 Win10 设备自己的密钥对（连按 3 次回车）
ssh-keygen -t ed25519

# 查看并复制公钥（以 ssh-ed25519 开头的一整行）
Get-Content "$env:USERPROFILE\.ssh\id_ed25519.pub"
```

#### 步骤 2：将公钥加入 Windows 11 主机白名单
把复制出来的那一整行公钥文本发给 Windows 11 主机，在主机的 **管理员 PowerShell** 中执行（注意使用**单引号**包裹，不用重复运行 `icacls`）：
```powershell
'这里粘贴从Win10复制过来的ssh-ed25519整行公钥' | Add-Content "C:\ProgramData\ssh\administrators_authorized_keys"
```

#### 步骤 3：测试连接与配置快捷别名
在 Win10 终端中连接：
```powershell
ssh <Windows用户名>@<EasyTier虚拟IP>
```
为了避免每次手动输入用户名和 IP，建议在 Win10 运行 `notepad "$env:USERPROFILE\.ssh\config"` 新建配置文件，写入：
```text
Host mywsl
    HostName <EasyTier虚拟IP>
    User <Windows用户名>
    IdentityFile ~/.ssh/id_ed25519
```
保存后，以后打开 Windows Terminal 只需执行：
```powershell
ssh mywsl
```

---

### 3.4 安卓客户端配置（Termius）

每台安卓设备按以下 3 步配置（若使用付费/学生包云同步账号，配好一台后可自动同步）：

#### 步骤 1：在 Termius 中生成钥匙并复制公钥
1. 打开 **Keychain（钥匙串）** → 点击右下角 **`+`** → 选择 **Generate Key**。
2. **Label** 填入易区分名称（如 `Android-1`），**Type** 选择 **`ED25519`**，**Passphrase** 留空，保存。
3. 点开刚生成的钥匙，复制 **Public Key** 那一整行（以 `ssh-ed25519 ` 开头）。

#### 步骤 2：将公钥加入 Windows 11 主机白名单
回到 Windows 11 主机 **管理员 PowerShell** 追加一行：
```powershell
'这里粘贴从安卓Termius复制过来的ssh-ed25519整行公钥' | Add-Content "C:\ProgramData\ssh\administrators_authorized_keys"
```
可用 `Get-Content "C:\ProgramData\ssh\administrators_authorized_keys"` 检查白名单行数是否与设备数一致。

#### 步骤 3：在 Termius 中新建主机（New Host）
Termius 新建主机界面字段很多，实际**仅需填写 4 项**，其余全部保持默认或留空：

| 字段 | 填写内容 | 说明 |
| :--- | :--- | :--- |
| **`Alias`** | 自定义名称（如 `Win11-WSL`） | 仅用于界面显示区分 |
| **`Hostname or IP address`** | `<EasyTier虚拟IP>` | 填 Windows 11 在 EasyTier 中的虚拟 IP |
| **`Username`** | `<Windows用户名>` | **必须填 Windows 用户名**，不能填 Ubuntu 用户名 |
| **`Key`** | 选择步骤 1 生成的 ED25519 钥匙 | 用于免密认证 |
| `SSH` / `Mosh`、`Port`、`Password` 等其余字段 | 保持默认 / 留空 | 默认 `SSH`、端口 `22`、`Password` 留空 |

保存后点击主机连接，首次弹窗确认主机指纹时点 **Continue** 即可进入 Ubuntu 终端。

---

### 3.5 日常使用与安全登出

- **安全登出**：在终端输入 `exit` 回车，或直接按键盘快捷键 **`Ctrl + D`**，会先退出 Ubuntu（WSL），再干净断开 SSH 会话。
- **当前命令卡死时**：先按 **`Ctrl + C`** 中断正在运行的命令，待 `$` 提示符恢复后再输入 `exit`。
- **切忌养成强关习惯**：直接划掉 App 或关闭窗口虽不会损坏系统，但会强制中断后台正在进行的任务或文件写入。

---

## 四、本次实践的疑惑点复盘（Q&A）

### Q1：采用方案 A 时，公私钥配对的是 Windows 还是 WSL？
**配对的是 Windows。**  
在方案 A 中，真正接收 22 端口连接、校验身份的是 **Windows OpenSSH Server**；WSL 只是登录认证通过后被拉起的“默认 Shell”。因此：
- 登录用户名必须填写 **Windows 用户名**；
- 客户端公钥必须放在 **Windows 侧白名单**，而不是 WSL 内的 `~/.ssh/authorized_keys`。

### Q2：首次连接时输入 `yes` 和密码，是不是就已经自动配好免密登录的公私钥了？
**不是。** SSH 连接涉及两套完全不同的密钥机制：

| 密钥类型 | 谁生成 | 作用 | 首次连接是否自动完成 |
| :--- | :--- | :--- | :--- |
| **主机密钥（Host Key）** | 服务端在首次启动 `sshd` 时自动生成 | 验证“你连的是不是那台真电脑”，防止中间人劫持 | **是**：输入 `yes` 后客户端将其指纹存入 `known_hosts` |
| **用户密钥（User Key）** | 客户端用 `ssh-keygen` 手动生成 | 验证“你是不是被允许登录的人”，替代密码登录 | **否**：必须手动生成并把公钥放进服务端白名单 |

### Q3：密码登录时到底该输入哪个密码？
- 如果采用方案 A，需要的是 **Windows 账户密码**（若电脑绑定了微软账号，则为 **微软账号登录密码**）。
- **不是**平时解锁电脑的 **Windows Hello PIN 码**（4/6 位数字）。
- **不是**在 Ubuntu 里面设置的 Linux `sudo` 密码。

### Q4：配置免密白名单那两行 PowerShell 命令分别在干什么？
1. **`Get-Content ... | Add-Content "C:\ProgramData\ssh\administrators_authorized_keys"`**：把某台设备的 `.pub` 公钥内容**追加登记**进“管理员免密白名单”中。
2. **`icacls.exe ... /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"`**：给白名单文件“上锁”。OpenSSH 会强制检查权限——如果发现白名单文件可以被普通用户随意修改，就会判定不安全而直接忽略公钥，退回密码认证。该权限收紧操作**只需执行一次**。

### Q5：Windows 10 作为控制端，需要像主机那样启用 SSH 服务和放行防火墙吗？
**不需要。**
- **服务端（被连的 Win11）**：需要运行 `sshd` 后台服务并放行入站 22 端口，等待别人连入。
- **客户端（主动连别人的 Win10）**：只需使用 `ssh` / `ssh-keygen` 两个命令行工具发起出站连接，不监听任何端口，无需开启 `sshd` 服务或设置防火墙。

### Q6：学习体会——“会实操”和“懂原理”一定要同步吗？
**不需要一开始就完全同步。**  
就像会开车不需要先精通内燃机原理一样，初学阶段面对大量概念（对称/非对称加密、Host Key 与 User Key、Windows ACL 权限、虚拟网卡路由等）很容易被劝退。先跟着清晰步骤把 4 台设备全部跑通，获得正反馈并熟悉日常使用动作后，再带着实际遇到的问题回看原理，理解效率反而最高。

---

## 五、易错点与避坑清单

1. **管理员账户公钥放错路径（高频坑）**  
   - **现象**：把公钥放进 `C:\Users\<用户名>\.ssh\authorized_keys` 后依然要求输密码。  
   - **原因**：Windows OpenSSH 默认规则下，只要用户属于 `Administrators` 组，就不读取个人目录下的 `authorized_keys`，而是统一读取 `C:\ProgramData\ssh\administrators_authorized_keys`。
2. **忘记用 `icacls` 收紧白名单权限**  
   - **现象**：公钥已经写进 `administrators_authorized_keys`，但仍报 `Permission denied`。  
   - **解决**：执行 `icacls.exe "C:\ProgramData\ssh\administrators_authorized_keys" /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"`。
3. **微软账户绑定 + Windows Hello PIN 导致密码认证失败**  
   - **现象**：平时只用 PIN/指纹/人脸解锁，从没在锁屏界面用微软账号密码登录过，SSH 输入微软密码也可能报 `Permission denied`。  
   - **解决**：优先改用 **公钥免密登录** 彻底绕过密码认证；若仍需密码登录，需先锁屏并在“登录选项”中选择“密码”登录一次桌面以触发本地凭据缓存。
4. **EasyTier 虚拟网卡被防火墙拦截导致连接超时**  
   - **现象**：本机 `localhost` 可连，但通过 EasyTier 虚拟 IP 一直转圈超时。  
   - **原因**：OpenSSH 自动创建的规则默认只允许 `Private`（专用）网络，而虚拟网卡常被识别为 `Public`（公用）网络。  
   - **解决**：执行 `Set-NetFirewallRule -Name "OpenSSH-Server-In-TCP" -Profile Any`。
5. **代理软件（如 Clash / FlClash TUN 模式）劫持流量**  
   - **现象**：防火墙已放行且 EasyTier 在线，但 SSH 仍连接超时。  
   - **解决**：临时关闭主机或客户端的 TUN / 系统代理验证；确认冲突后将 EasyTier 网段加入代理软件的直连/排除列表。
6. **客户端 `Username` 填成 Ubuntu 用户名**  
   - **现象**：连接时认证失败。  
   - **原因**：方案 A 由 Windows `sshd` 负责鉴权，用户名必须填写 `<Windows用户名>`。
7. **输入密码时屏幕没有任何显示**  
   - **现象**：敲键盘光标不动，误以为终端卡死或没输入进去。  
   - **说明**：这是 SSH 的正常防窥设计（不回显星号或字符），正常输入完直接按回车即可。
8. **主机进入睡眠/休眠导致远程失联**  
   - **说明**：Windows 11 主机休眠后 EasyTier 与 `sshd` 均会停止响应，需要远程访问时应设置插电不睡眠。
