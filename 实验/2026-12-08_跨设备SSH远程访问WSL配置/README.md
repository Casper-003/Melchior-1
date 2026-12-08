# 跨设备 SSH 远程访问 WSL 配置

开始日期：2026-12-08。

在 Windows 11 主机上启用原生 OpenSSH Server，并将 SSH 登录后的默认 Shell 配置为 `wsl.exe`；结合 EasyTier 虚拟局域网组网，实现 **2 台 Windows 10 电脑（原生 Windows Terminal）** 与 **2 台安卓设备（Termius）** 通过 ED25519 公钥免密直连主机上的 Ubuntu（WSL 2）。

## 实验报告

- **[SSH 配置实操、疑惑复盘与避坑总结](Docs/SSH配置实操与避坑总结.md)** — 涵盖方案选型、状态自检、Windows 11 服务端与多端客户端完整实操步骤、配置过程中的核心疑惑 Q&A 以及踩坑避雷清单。

## 设备拓扑与角色

| 角色 | 系统 / 工具 | 核心配置 |
| :--- | :--- | :--- |
| **被控主机（服务端）** | Windows 11 + WSL 2 (`Ubuntu`) | 安装 `OpenSSH.Server`，开启 `sshd` 自启，防火墙放行 TCP 22（`Profile Any`），注册表设 `DefaultShell=wsl.exe`，维护管理员公钥白名单 |
| **组网层** | EasyTier | 跨设备组建虚拟局域网，统一通过 `<EasyTier虚拟IP>`（如 `10.126.126.x`）访问 |
| **PC 客户端 × 2** | Windows 10 + 原生 Windows Terminal | 自带 OpenSSH Client，生成 ED25519 密钥对，配置 `~/.ssh/config` 别名一键登录 |
| **移动端客户端 × 2** | Android + Termius | 在 Keychain 生成 ED25519 密钥并提交公钥，Host 仅填 `Alias`、`Hostname`、`Username`、`Key` 四项 |

## 日常高频命令速查

```powershell
# 登录（在已配置 ~/.ssh/config 别名的 Win10 客户端）
ssh mywsl

# 登录（未配置别名时）
ssh <Windows用户名>@<EasyTier虚拟IP>
```

```bash
# 中断当前卡住的命令
Ctrl + C

# 安全退出 WSL 与 SSH 会话（或按 Ctrl + D）
exit
```
