# WSL 迁移 Arch Linux 与初始化配置

开始日期：2026-12-11。

为彻底告别 Ubuntu 的 `snap` 软件包生态并系统学习原生 Linux 环境配置，将 Windows 11 主机上的 WSL 2 默认发行版从 `Ubuntu` 完整卸载并迁移至微软官方原生支持的 **`Arch Linux`（`archlinux`）**。同时完成国内镜像源切换、普通用户与 `sudo` 权限体系搭建、以及 **Zsh + 官方语法高亮/自动补全插件 + Starship** 终端精装修，并验证了与 [2026-12-08 跨设备 SSH 远程访问 WSL 配置](../2026-12-08_跨设备SSH远程访问WSL配置/) 的无缝兼容。

> **当前状态**：基础环境与终端精装修已完成（阶段 1～3），剩余 Locale 完善、AUR 助手（`yay-bin`）编译安装、Arch 侧 SSH 客户端密钥复用与 Git 身份配置（阶段 4～5）已整理为明确续作清单，可随时在本机或通过 SSH 跨设备继续推进。

## 实验文档

- **[Arch Linux WSL 迁移、精装修实操与待续配置清单](Docs/Arch_WSL迁移与初始化配置笔记.md)** — 涵盖卸载旧 Ubuntu、安装官方 Arch Linux、换源与 `pacman` 调优、用户与 `sudo` 配置、Zsh + Starship 终端美化、实操 Q&A 复盘，以及**未完成配置的精确断点与完整实操指令**。

## 当前配置进度总览

| 阶段 | 内容 | 状态 | 说明 |
| :--- | :--- | :---: | :--- |
| **阶段 1** | 彻底卸载 `Ubuntu`（含 Store 应用）并安装官方 `archlinux` | ✅ 已完成 | WSL `3.0.5.0`，默认发行版 `* archlinux`，自动开启 `systemd=true` 与密钥环初始化 |
| **阶段 2** | 更换国内镜像源（TUNA / USTC）、开启 `pacman` 彩色与并发并全系统更新 | ✅ 已完成 | `Color`、`ParallelDownloads = 5`，完成首次 `pacman -Syu` |
| **阶段 3** | 装基础工具、建普通用户 `casper`、配置 `sudo` 并设 WSL 默认用户 | ✅ 已完成 | `sudo`、`vim`、`base-devel`、`git` 已装，`/etc/sudoers.d/wheel` 与 `/etc/wsl.conf` 生效 |
| **阶段 4** | 终端精装修：`Zsh` + 官方实时反馈三件套 + `Starship` | ✅ 已完成 | 默认 Shell 已切换为 `/usr/bin/zsh`，实时红绿高亮、历史联想与彩色提示符均生效 |
| **阶段 5** | 语言环境（Locale）生成 `en_US.UTF-8` / `zh_CN.UTF-8` | ⬜ 待完成 | 时区已自动为 `Asia/Shanghai`，`/etc/locale.conf` 目前仍为 `C.UTF-8` |
| **阶段 6** | 亲手用 `makepkg -si` 安装 AUR 助手 `yay-bin` | ⬜ 待完成 | 解锁 AUR 社区生态的核心步骤 |
| **阶段 7** | Arch 侧安装 `openssh`、复用 Windows 密钥与配置 Git 身份 | ⬜ 待完成 | 用于在 Arch 内主动 `git push` / SSH 连外部主机（远程被连已通过 Windows `sshd` 自动兼容） |
| **阶段 8** | 跨设备 SSH 实测与可选进阶工具 | ⬜ 待完成 | 实测 `ssh mywsl` / Termius 直连 Arch，按需扩展效率工具 |

## 实测效果预览

| 普通用户与 `sudo` 验证 | Zsh + Starship 终端效果 |
| :---: | :---: |
| ![普通用户与sudo验证](Pics/sudo与普通用户验证.jpg) | ![Zsh与Starship终端效果](Pics/zsh与starship终端效果.jpg) |

## 环境速查

- **宿主系统**：Windows 11 + WSL `3.0.5.0`
- **发行版**：官方 `archlinux`（WSL 2，默认发行版）
- **日常用户**：`casper`（UID 1000，隶属 `wheel` 组，默认 Shell `/usr/bin/zsh`）
- **远程 SSH 兼容性**：Windows 侧 `sshd` 的 `DefaultShell` 为 `C:\Windows\System32\wsl.exe`，未绑定具体发行版名称；切换默认发行版后，既有跨设备免密 SSH 链路**零修改自动生效**。
