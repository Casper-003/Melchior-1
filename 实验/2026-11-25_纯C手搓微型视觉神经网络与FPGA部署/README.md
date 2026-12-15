# 纯 C 手搓微型视觉神经网络与 FPGA 部署

开始日期：2026-11-25。

从 0 到 1 用纯 C（不依赖任何 AI 框架或数学库）手写神经网络的底层训练与推理引擎，依次打通单神经元梯度下降、多层 ReLU 非线性拟合、微型卷积神经网络（CNN）图像识别以及 INT8/低比特量化剪枝，最终目标是将数 KB 级的定点推理模型部署到 **凌智 FPGA+C8051F 核心板 V1.0**（`EP2C8T144C8N` + `C8051F020`）上运行硬件加速推理。

## 跨设备接续说明

在新电脑或新对话窗口继续实验时，直接查看：

- **[跨设备交接文档（HANDOFF.md）](Docs/HANDOFF.md)** — 包含完整项目目标、硬件资源账、已打通原理清单、编译/防乱码配置以及当前精确代码断点。
- **[第 1 关复盘笔记（lesson1.md）](Docs/lesson1.md)** — 单神经元梯度下降与学习率、归一化等核心推导总结。
- **[第 2 关复盘笔记（lesson2.md）](Docs/lesson2.md)** — 两层 ReLU 网络正反向传播、更新顺序、Dead ReLU 与内插/外推泛化总结。
- **[第 3 关前半段复盘笔记（lesson3.md）](Docs/lesson3.md)** — `8×8` 纯 C 多分类 MLP 原理、10 个真实踩坑排雷清单、开放权重与 MLP/CNN 区别、UCI `95.38%` 实测归档。
- **[2 层 ReLU 交互可视化实验板（离线 HTML）](Docs/relu_piecewise_visualizer.html)** — 下载或本地打开即可在浏览器离线运行，直观拖动 6 个神经元的 `w1 / b1 / w2 / b2` 与实时自动训练。
- **[8×8 手写数字点阵转换器（离线 HTML，辅助工具）](Docs/digit_8x8_converter.html)** — 上传照片、粘贴截图或鼠标手绘，一键转为 `8×8` C 语言测试数组（**注：此为 AI 助手辅助制作的测试小工具，并非本人手写代码**）。

## 当前实验进度

| 阶段 | 状态 | 内容 | 对应文件 |
| :--- | :--- | :--- | :--- |
| `00test` | 归档参考 | 早期纯 Python 演示脚本与参考模型 | [00test 目录](Files/tiny_ai_lab/00test/) |
| `01test` | **已完成** | 纯 C 单神经元拟合 `y = 1.8x + 32`（20000 轮精准收敛） | [tinymod.c](Files/tiny_ai_lab/01test/tinymod.c) |
| `02test` | **已完成** | 纯 C 两层 6 神经元 ReLU 网络拟合 `y = x²`（20000 轮对称收敛，`MSE ≈ 0.000578`，已整理 [lesson2.md](Docs/lesson2.md)） | [curve.c](Files/tiny_ai_lab/02test/curve.c) |
| `03test` | **前半段已完成** | 纯 C `8×8` 多分类 MLP（UCI 真手写测试集 **`95.38%`**，1,210 参数）；下一步进阶 `28×28` 极简 3 层 CNN | [tinynerv.c](Files/tiny_ai_lab/03test/tinynerv.c) ｜ [tinynerv_real.c](Files/tiny_ai_lab/03test/tinynerv_real.c) |
| `04-05` | 规划中 | INT8 / INT4 / 三值化定点量化、剪枝与 `C8051F020 + EP2C8` 上板部署 | — |

## 编译运行（跨平台）

在源码所在目录执行（Windows 若终端中文乱码，推荐编译时附加 `-fexec-charset=GBK` 或先执行 `chcp 65001`）：

```powershell
# Windows (WinLibs GCC)
gcc -fexec-charset=GBK curve.c -o curve.exe; .\curve.exe
```

```bash
# Linux / macOS
gcc curve.c -o curve && ./curve
```

## 目标硬件实拍（凌智 FPGA+C8051F 核心板 V1.0）

主控与算力组合：`Altera Cyclone II EP2C8T144C8N`（8,256 LE、20.25 KB 片内 M4K RAM、18 个 `18×18` 乘法器可拆为 36 路 `9×9` 乘法器） + `Silicon Labs C8051F020`（64 KB Flash、4.25 KB RAM、8 路 12 位 ADC）。

![核心板正面](Pics/核心板正面_EP2C8_C8051F020.jpg)

![核心板背面](Pics/核心板背面_EPCS_50MHz晶振.jpg)
