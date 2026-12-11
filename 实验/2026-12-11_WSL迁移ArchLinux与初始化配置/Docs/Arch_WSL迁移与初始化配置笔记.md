# Arch Linux WSL 迁移、精装修实操与待续配置清单

> 实验日期：2026-12-11  
> 实验目标：彻底卸载旧版 WSL Ubuntu（摆脱 `snap` 包管理生态），安装微软与 Arch 官方原生支持的 `archlinux` WSL 2，按 **“理解原理 + 亲手配置”** 的节奏从“毛坯房”逐步打造成高效率 Linux 开发与学习环境。  
> 关联实验：[2026-12-08 跨设备 SSH 远程访问 WSL 配置](../../2026-12-08_跨设备SSH远程访问WSL配置/Docs/SSH配置实操与避坑总结.md)

---

## 一、迁移背景与环境基线

### 1.1 为什么从 Ubuntu 迁移到 Arch Linux？
- **告别 `snap` 生态**：Ubuntu 在新版本中强推 `snap` 封装软件，伴随只读 loopback 挂载、后台静默更新与较高的维护心智负担。
- **Arch Linux 的 KISS 哲学**：默认是极简“毛坯房”，不预装多余守护进程；官方仓库（`pacman`）精简高效，配合社区软件配方库 **AUR**，所有软件都以原生本地包形态统一管理，卸载干净无残留。
- **顺便系统学习 Linux 底层配置**：从软件源、用户与 `wheel`/`sudo` 权限、Shell 配置文件、Locale、到 `makepkg` 构建原理，每一步亲手敲一遍最容易吃透。

### 1.2 迁移前后的环境核查

| 项目 | 迁移前 | 迁移后（当前实测） |
| :--- | :--- | :--- |
| **WSL 版本** | `3.0.5.0`（支持官方 `archlinux`） | `3.0.5.0` |
| **已安装发行版** | `* Ubuntu`（WSL 2）+ Store 应用 `CanonicalGroupLimited.Ubuntu` | `* archlinux`（WSL 2，已自动设为默认） |
| **Systemd 支持** | 开启 | 官方镜像 `/etc/wsl.conf` 默认自带 `[boot] systemd=true` |
| **默认登录身份** | Ubuntu 原用户 | 已从初始 `root` 切换为普通用户 `casper` |
| **默认 Shell** | `bash` | `/usr/bin/zsh` + 语法高亮/联想插件 + `starship` |
| **Windows SSH 服务端** | `sshd` Running + `DefaultShell=wsl.exe` | **无需修改，直接自动拉起 `archlinux`** |

---

## 二、已完成实操记录（阶段 1～4）

> 为保护隐私，下文以 `<Windows用户名>` 替代宿主机的 Windows 个人用户名。

### 阶段 1：彻底卸载 Ubuntu 并安装官方 Arch Linux

在 Windows PowerShell 中执行：

```powershell
# 1. 关闭 WSL、注销 Ubuntu 发行版并卸载对应的 Microsoft Store 壳应用
wsl --shutdown
wsl --unregister Ubuntu
Get-AppxPackage *Ubuntu* | Remove-AppxPackage

# 2. 直接安装 WSL 官方内置的 Arch Linux 镜像（--no-launch 仅下载注册不立即进入）
wsl --install archlinux --no-launch

# 3. 确认发行版状态（* 号代表默认发行版）
wsl --list --verbose
```

**关键现象与知识点**：
- 仅执行 `wsl --unregister Ubuntu` 不会移除开始菜单里对应的商店应用包，必须配合 `Remove-AppxPackage` 才能彻底卸载，否则误点图标会触发重装。
- 首次运行 `wsl` 进入官方 `archlinux` 时，镜像会自动完成 `Generating pacman keys...` 和 `Populating keyring...`，省去了早期第三方 `ArchWSL` 手动初始化 GPG 密钥环的步骤。
- **WSL 2 性能提醒**：进入终端时默认工作目录可能落在 Windows 的 `/mnt/c/Users/<Windows用户名>`；日常 Linux 代码与工程应放在 Linux 文件系统（如 `~/GitHub`），避免跨 NTFS 挂载导致 I/O 显著变慢。

---

### 阶段 2：配置国内镜像源、`pacman` 调优与首次滚动更新

在 Arch 终端（此时仍为 `root` 身份）执行：

```bash
# 1. 备份默认 mirrorlist，写入清华（TUNA）+ 中科大（USTC）国内镜像源
cp /etc/pacman.d/mirrorlist /etc/pacman.d/mirrorlist.bak
cat <<'EOF' > /etc/pacman.d/mirrorlist
Server = https://mirrors.tuna.tsinghua.edu.cn/archlinux/$repo/os/$arch
Server = https://mirrors.ustc.edu.cn/archlinux/$repo/os/$arch
EOF

# 2. 开启 pacman 彩色输出与并发下载（默认 ParallelDownloads = 5）
sed -i 's/^#Color/Color/' /etc/pacman.conf
sed -i 's/^#ParallelDownloads/ParallelDownloads/' /etc/pacman.conf

# 3. 同步软件数据库并执行全系统更新
pacman -Syu
```

> **Arch 滚挂避坑铁律**：  
> 切忌执行 `pacman -Sy 包名`（只刷新索引却不升级旧包，极易引起共享库版本不匹配）。安装软件前，要么直接 `pacman -S 包名`，要么先执行完整的 `pacman -Syu` 再装。

---

### 阶段 3：安装基础工具、创建普通用户 `casper` 与配置 `sudo`

```bash
# 1. 安装基础工具包
# sudo: 提权工具；vim: 编辑器；base-devel: 编译工具组（AUR 必需）；git: 版本控制
pacman -S sudo vim base-devel git

# 2. 创建普通用户并加入 wheel 管理员组，设置登录密码
useradd -m -G wheel -s /bin/bash casper
passwd casper

# 3. 使用独立的 sudoers.d 规则文件为 wheel 组开通 sudo，并用 visudo 校验语法
echo '%wheel ALL=(ALL:ALL) ALL' > /etc/sudoers.d/wheel
chmod 440 /etc/sudoers.d/wheel
visudo -c   # 预期输出 parsed OK

# 4. 配置 WSL 默认启动用户（追加至 /etc/wsl.conf）
cat <<'EOF' >> /etc/wsl.conf

[user]
default = casper
EOF
```

退回 PowerShell 执行 `wsl --shutdown` 再重新执行 `wsl` 登录，验证结果如下：
- 提示符切换为 `[casper@MAGI-2 ~]$`（末尾由 `#` 变为 `$`）；
- 执行 `sudo whoami` 输入密码后输出 `root`，权限体系生效。

![普通用户与sudo验证](../Pics/sudo与普通用户验证.jpg)

> **为什么不能长期使用 `root`？**  
> 除防止误删系统文件外，Arch 的包构建工具 `makepkg` **强制禁止以 `root` 身份运行**，因此使用 AUR 前必须先建好具备 `sudo` 权限的普通用户。

---

### 阶段 4：终端精装修（Zsh + 官方实时反馈插件 + Starship）

原版 Bash 提示符全白且缺少实时交互反馈。Arch 官方仓库直接收录了主流 Zsh 增强插件，无需折腾笨重的 Oh-My-Zsh，一条命令即可装齐：

```bash
sudo pacman -S zsh zsh-syntax-highlighting zsh-autosuggestions zsh-completions starship
```

写入 `~/.zshrc`：

```zsh
# === 1. 命令历史记录（Zsh 默认不持久化历史）===
HISTFILE=~/.zsh_history
HISTSIZE=10000
SAVEHIST=10000
setopt SHARE_HISTORY          # 多窗口共享历史
setopt HIST_IGNORE_DUPS       # 连续重复命令去重

# === 2. 智能 Tab 补全（支持方向键选择彩色菜单）===
autoload -Uz compinit
compinit
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Z}'
eval "$(dircolors -b)"
zstyle ':completion:*' list-colors ${(s.:.)LS_COLORS}

# === 3. 常用快捷键修复 ===
bindkey '^[[3~' delete-char        # Delete
bindkey '^[[H'  beginning-of-line  # Home
bindkey '^[[F'  end-of-line        # End
bindkey '^[[1;5C' forward-word     # Ctrl + →
bindkey '^[[1;5D' backward-word    # Ctrl + ←

# === 4. 常用彩色别名 ===
alias ls='ls --color=auto'
alias ll='ls -lah --color=auto'
alias grep='grep --color=auto'

# === 5. 启用 Starship 彩色提示符 ===
eval "$(starship init zsh)"

# === 6. 实时联想与语法高亮插件（syntax-highlighting 必须放最后加载）===
source /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh
source /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh
```

切换默认 Shell 并立即生效：

```bash
chsh -s /usr/bin/zsh
exec zsh
```

实测效果如下：青色路径、翠绿提示符箭头与实时命令绿色高亮均完美显示，Nerd Font 图标无方框乱码。

![Zsh与Starship终端效果](../Pics/zsh与starship终端效果.jpg)

---

## 三、本次实践的疑惑点复盘（Q&A）

### Q1：`/etc/wsl.conf` 里写成 `default = casper`（等号前后带空格）会报错吗？
**不会。** `/etc/wsl.conf` 与 `/etc/pacman.conf` 属于 **INI 格式配置文件**，解析器会自动去除 `=` 两侧空格。  
但必须牢记区分：**在 Shell 命令、`.zshrc`/`.bashrc` 以及 `/etc/locale.conf` 等环境变量赋值中，等号前后绝对不能加空格**（必须写 `LANG=en_US.UTF-8`，否则 Shell 会把等号左侧当成命令执行）。

### Q2：卸载 Ubuntu 后，之前配好的“跨设备 SSH 自动拉起 WSL”还能直接用吗？
**完全可以直接用，无需修改任何配置。**  
前序实验采用的是 **方案 A（Windows 原生 OpenSSH Server + `DefaultShell=C:\Windows\System32\wsl.exe`）**：
- 身份认证与管理员公钥白名单 `C:\ProgramData\ssh\administrators_authorized_keys` 均存放在 **Windows 宿主机侧**，卸载 Ubuntu 不会影响它们；
- 注册表 `DefaultShell` 仅指定了 `wsl.exe`，未写死 `-d Ubuntu`，因此默认发行版切为 `archlinux` 后，外部 SSH 连入会自动以 `casper` 拉起新的 Arch Linux + Zsh 终端。

### Q3：远程 SSH“被连”和在 Arch 内“主动连 GitHub”有什么区别？
- **别人 SSH 连进本机（服务端方向）**：走 Windows 的 `sshd` → 自动拉起 `archlinux`，**目前已经可用**。
- **在 Arch 里主动 SSH 连 GitHub / 远程服务器（客户端方向）**：需要在 Arch 内部安装 `openssh`，并将 Windows 的私钥复制到 Linux 的 `~/.ssh/` 下并修正权限（见下方待办阶段 7）。

---

## 四、未完成配置清单（精确断点，可随时续作）

以下内容经实测确认**尚未在当前 Arch 系统中执行**，按顺序执行即可完成全部初始化：

### ⬜ 阶段 5：完善语言环境（Locale）

> 现状：时区已由 WSL 自动软链到 `/usr/share/zoneinfo/Asia/Shanghai`（无需修改）；但 `/etc/locale.conf` 目前为 `LANG=C.UTF-8`，`/etc/locale.gen` 中尚未生成 `en_US.UTF-8` 与 `zh_CN.UTF-8`，部分依赖标准 Locale 的工具可能会报 `setlocale` 警告。

在 Arch 终端中执行：

```bash
# 1. 取消英文与中文 UTF-8 的注释
sudo sed -i 's/^#en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen
sudo sed -i 's/^#zh_CN.UTF-8 UTF-8/zh_CN.UTF-8 UTF-8/' /etc/locale.gen

# 2. 生成语言环境
sudo locale-gen

# 3. 写入全局默认语言（推荐终端保持 en_US.UTF-8，等号两侧不要加空格）
echo 'LANG=en_US.UTF-8' | sudo tee /etc/locale.conf
```

下次重开 WSL 后，运行 `locale` 确认 `LANG=en_US.UTF-8` 生效。

---

### ⬜ 阶段 6：理解 AUR 并亲手安装 AUR 助手 `yay-bin`

> **原理**：AUR 不存放二进制成品，而是存放公开透明的 `PKGBUILD` 构建脚本。首次亲手用 `makepkg -si` 编译安装 `yay-bin`（预编译二进制版本，省去本地编译 Go 的时间），之后就能用 `yay` 像 `pacman` 一样一键管理官方源 + AUR 全部软件。

```bash
cd /tmp
git clone https://aur.archlinux.org/yay-bin.git
cd yay-bin

# 先看一眼配方内容，直观理解 PKGBUILD
cat PKGBUILD

# 自动安装依赖、本地打包并安装（最后会提示输入 sudo 密码）
makepkg -si
```

**常用 `yay` 命令速查（均无需加 `sudo`）**：
- `yay -S <包名>`：同时从官方仓库 + AUR 搜索并安装
- `yay`：一键同步更新全部官方包 + AUR 包
- `yay -Rns <包名>`：彻底卸载软件、顺带清理无用依赖及配置文件
- `yay -Sc`：清理旧版本软件包缓存释放磁盘空间

> **网络备选方案**：如果执行 `git clone` 或拉取 GitHub Release 较慢，可先在当前终端临时导出宿主机代理环境变量，或按需启用国内 `archlinuxcn` 社区源直接 `sudo pacman -S yay`。

---

### ⬜ 阶段 7：Arch 侧配置 SSH 客户端（复用 Windows 密钥）与 Git 全局身份

> 现状：Windows 宿主机 `C:\Users\<Windows用户名>\.ssh\` 中已有现成的 `id_ed25519` / `id_ed25519.pub` 与 `known_hosts`；Arch 内部目前尚未安装 `openssh`，且 `~/.ssh` 与 Git 全局身份均为空。

```bash
# 1. 安装 OpenSSH 客户端
sudo pacman -S openssh

# 2. 复制 Windows 宿主机的 ED25519 密钥对到 Linux 家目录
# 注意：不要直接软链接 /mnt/c/... 下的私钥，NTFS 挂载权限过宽会被 ssh 拒绝！
mkdir -p ~/.ssh
cp /mnt/c/Users/<Windows用户名>/.ssh/id_ed25519* ~/.ssh/
cp /mnt/c/Users/<Windows用户名>/.ssh/known_hosts ~/.ssh/

# 3. 收紧为 Linux OpenSSH 强制要求的权限
chmod 700 ~/.ssh
chmod 600 ~/.ssh/id_ed25519
chmod 644 ~/.ssh/id_ed25519.pub ~/.ssh/known_hosts

# 4. 测试 GitHub SSH 连通性
ssh -T git@github.com

# 5. 配置 Arch 内的 Git 全局提交身份
git config --global user.name "你的名字"
git config --global user.email "你的邮箱"
```

---

### ⬜ 阶段 8：跨设备 SSH 复测与后续可选进阶

1. **实测跨设备 SSH 链路**：
   - 本机自测（PowerShell）：`ssh <Windows用户名>@localhost`
   - Win10 客户端：`ssh mywsl`
   - 安卓 Termius：直接点既有 Host 连接；若移动端字体不支持 Starship 默认图标而出现小方框 `▯`，可在 Arch 中运行下面命令切换纯净无图标彩色预设：
     ```bash
     mkdir -p ~/.config && starship preset no-nerd-font -o ~/.config/starship.toml
     ```
2. **后续可选命令行效率工具（全在官方源，按需安装）**：
   - `fastfetch`：查看系统信息（Arch 仪式感必备）
   - `btop`：高颜值终端系统资源监控
   - `bat` / `eza` / `ripgrep` / `fd`：`cat` / `ls` / `grep` / `find` 的现代彩色替代品
   - `tmux`：远程 SSH 断线不丢任务的终端复用器（配合跨设备 SSH 体验极佳）
   - `man-db` + `man-pages`：本地完整手册页（Arch 毛坯房默认也不装 `man`）
3. **可选网络代理配置**：
   - 若希望 Arch 终端内自动复用宿主机代理（例如端口 `7890`），后续可在 Windows 用户目录配置 `%USERPROFILE%\.wslconfig` 开启 `networkingMode=mirrored`（WSL 镜像网络模式），或按需在 `~/.zshrc` 中封装开关函数设置 `http_proxy` / `https_proxy`。
