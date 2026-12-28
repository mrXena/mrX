# mrX

<p align="left">
  <a href="https://github.com/mrXena/mrX/stargazers"><img src="https://img.shields.io/github/stars/mrXena/mrX?style=flat-square&logo=github&label=GitHub%20Stars" alt="GitHub stars"></a>
  <a href="https://github.com/mrXena/mrX/network/members"><img src="https://img.shields.io/github/forks/mrXena/mrX?style=flat-square&logo=github&label=GitHub%20Forks" alt="GitHub forks"></a>
  <a href="https://gitee.com/MacRsh/mrX/stargazers"><img src="https://gitee.com/MacRsh/mrX/badge/star.svg?theme=dark" alt="Gitee stars"></a>
  <a href="https://gitee.com/MacRsh/mrX/members"><img src="https://gitee.com/MacRsh/mrX/badge/fork.svg?theme=dark" alt="Gitee forks"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-blue?style=flat-square" alt="License"></a>
  <img src="https://img.shields.io/badge/Language-C11-00599C?style=flat-square" alt="Language">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
</p>

简体中文 | [English](README_en.md)

**mrX** 是面向嵌入式系统的模块化 C 基础框架与工具链，通过统一的端口契约与设备模型屏蔽底层硬件及 SDK 差异，为裸机与 RTOS 工程提供内核原语、独立 C 库、标准外设驱动和虚拟文件系统。

## 架构概览

```text
  +---------------------------------------------------------------------------+
  |              Your Application Project (Business Code / Build)             |
  +-----------------------------+-------------------------------+-------------+
                                | Call API / mr_user_init()     ^ Generate
                                v                               | headers &
  +-------------------------------------------------------------+ linker -----+
  |                               mrX Framework                               |
  |                                                                           |
  |  +---------------------------------------+-----------------------------+  |
  |  | Device Drivers (drivers/)             | File System (fs/)           |  |
  |  | GPIO/UART/I2C/SPI/ADC/DAC/DMA/TMR/PWM | VFS / RootFS / RamFS        |  |
  |  | WDT/FLASH/ETH/CAN/RAM                 |                             |  |
  |  +---------------------------------------+-----------------------------+  |
  |  | Kernel Services (kernel/)             | C Library (libc/)           |  |
  |  | Object/Clock/Timer/Work/Wait/IRQ      | malloc / string             |  |
  |  | FIFO/Slab/Hashmap/Log/Printf/Initcall | sprintf / sscanf            |  |
  |  +---------------------------------------+-----------------------------+  |
  |  +---------------------------------------------------------------------+  |
  |  | Installed sources                                                   |  |
  |  | platform/    : mr_port_* and on-chip driver backends                |  |
  |  | components/  : external chip drivers and optional libraries         |  |
  |  +---------------------------------------------------------------------+  |
  +-----------------------------------^-------------------------^-------------+
                                      | package install / sync  | Pre-build
  +-----------------------------------+------+  +---------------+-------------+
  | Source packages                          |  | Host CLI (python scripts)   |
  | STM32 / CH32 / Zynq-7000 / Windows       |  | kconfig / htc               |
  | External chip drivers / Crypto           |  | package / sections / mdk    |
  +------------------------------------------+  +-----------------------------+
```

## 核心特性

- **按需裁剪与低侵入接入**：所有功能通过 Kconfig（`MR_USE_*` / `MR_CFG_*`）控制开关与资源预算；应用工程保留原有目录、SDK 与构建方式，仅需加入头文件路径和框架 `.c` 文件，并在入口调用 `mr_user_init()`。
- **统一对象模型与注册段机制**：基于 `mr_object_t` 提供引用计数、类继承以及静态/动态双生命周期；Initcall、驱动与单元测试用例均通过链接器段（`sections.toml`）自动收集注册。
- **硬件描述与驱动解耦**：内置类 DTS 语法的硬件树编译器（HTC），将板级 `.hts` / `.htsi` 编译为 C 宏头文件 `mr_hardgen.h`，驱动按节点路径、`compatible`、`label` 与 `alias` 实例化。
- **统一设备驱动框架与外设抽象**：提供标准化的设备接口与生命周期管理，覆盖 GPIO、UART、I2C、SPI、ADC、DAC、DMA、TMR、PWM、WDT、FLASH、ETH、CAN、RAM 等 14 类标准外设模型，支持平台 Backend 解耦移植、GPIO 模拟总线及各类外扩芯片驱动的无缝接入。
- **轻量级虚拟文件系统**：提供统一的文件与目录接口、RootFS 和内存文件系统 RamFS。
- **完整测试与文档体系**：内置 gtest 风格轻量单元测试框架与覆盖全子系统的测试用例，配套结构化中文文档（快速上手、API 速查与外设 `porting.md` 移植契约）。

## 目录结构

```text
mrX/
├── kernel/         # 内核服务：对象、时钟、软定时器、工作队列、等待队列、FIFO、Slab、哈希表、日志等
├── libc/           # 独立 C 库：内存分配、字符串、格式化输入输出
├── drivers/        # 设备驱动框架与标准外设类
├── fs/             # 虚拟文件系统 VFS、RootFS 与 RamFS
├── components/     # 已安装的可选组件与外扩芯片驱动源码（初始为空，通过 package install 填充）
├── include/        # 公共头文件与各子系统 Kconfig
├── platform/       # 当前已安装平台的工作副本（初始为空，通过 package install 填充，参与编译）
├── scripts/        # 主机端 Python CLI 工具链（Python 3.11+）
├── test/           # 单元测试框架与各子系统测试用例
├── benchmark/      # 性能基准套件与镜像体积测量（独立应用）
├── ci/             # CI 配置、外部消费示例（consumer/）与跨仓集成验证
├── document/       # 完整文档体系
├── Kconfig         # 顶层配置入口
├── CMakeLists.txt  # CMake 集成入口（导出 mrX::mrx / mrX::test）
└── sections.toml   # 注册段定义（initcall / driver / testcase）
```

## 已支持平台

平台适配由独立 Git 仓库发布，使用前通过 `python scripts package install` 安装到 `platform/`：

| 平台                 | 包名                   | 说明                                                                   | 文档                                                 |
|:---------------------|:-----------------------|:-----------------------------------------------------------------------|:-----------------------------------------------------|
| **STM32（通用）**    | `st,stm32`        | 基于 HAL/Cube 工程，编译期自动探测不同系列外设寄存器与缓存差异         | [STM32 平台适配](https://github.com/mrXena/platform-st/blob/main/stm32/README.md)            |
| **WCH CH32**         | `wch,ch32`        | 基于 EVT SDK，覆盖 CH32V00x / VM00X / V10x / V20x / V205 / V30x / V4x7 | [WCH CH32 平台适配](https://github.com/mrXena/platform-wch/blob/main/ch32/README.md)         |
| **Xilinx Zynq-7000** | `xilinx,zynq7000` | 面向 CPU0 的 classic Vitis Standalone BSP，支持 GIC 与片上外设         | [Zynq-7000 平台适配](https://github.com/mrXena/platform-xilinx/blob/main/zynq7000/README.md) |
| **Windows（宿主）**  | `win`             | 用于主机端仿真开发与单元测试运行                                       | [Windows 平台适配](https://github.com/mrXena/platform-windows/blob/main/README.md)               |

## 可选组件

`drivers/` 提供通用外设接口。以 GPIO 为例，片上 GPIO 由平台包实现，外接 PCA9555 则从 [component-drivers](https://github.com/mrXena/component-drivers) 按芯片安装。[component-crypto](https://github.com/mrXena/component-crypto) 提供加密算法包 `crypto`。同一工程可以安装多个组件包，平台包只能选一个。

随包安装的文档位于 `platform/README.md` 和 `components/<包名>/README.md`。下方示例固定的早期标签未包含这些文件，可通过[包索引](document/README.md#平台包)查阅在线文档。

## 快速开始

> 以下主机命令均假设当前工作目录为 `mrX/` 根目录，主机需要 **Python 3.11+**；目标代码编译需要支持 **C11** 的 **GCC / Clang / Arm Compiler（Keil MDK）**（不支持 MSVC）。

### 1. 安装主机工具依赖

```bash
python -m pip install -r scripts/requirements.txt
```

### 2. 安装目标平台和所需组件

在 Kconfig 配置前安装所需的包。以下命令需要 Git；自备平台端口的工程可跳过平台安装。

```bash
python scripts package install https://github.com/mrXena/platform-st.git --ref v1.0.0 --path stm32

# 可选：板上有 PCA9555 时安装其驱动
python scripts package install https://github.com/mrXena/component-drivers.git --ref v1.0.0 --path gpio/pca9555
```

已有 `packages.toml` 的工程可直接执行 `python scripts package sync`。首次接入或从旧版迁移时，参见[源码包管理](document/scripts/package/package.md)和[框架使用指南](document/usage.md)。

### 3. 配置功能与生成头文件

```bash
# 打开 menuconfig 交互配置并生成 include/mrX/mr_config.h
python scripts kconfig

# 启用 MR_USE_DRIVER 时必需，请替换为实际板级文件（示例格式见 ci/consumer/board.hts）
python scripts htc -i board.hts
```

### 4. 纳入应用构建与链接段

- **CMake 接入（推荐，CMake ≥ 3.20）**：在 `add_subdirectory(<mrX> ...)` 之前按需设置 `MRX_PORT_TARGET`、`MRX_PLATFORM_DIR`、`MRX_INCLUDE_DIRS`、`MRX_BUILD_TESTS`，随后直接链接 `mrX::mrx`（跑单元测试时同时链接 `mrX::mrx mrX::test`）：

```cmake
add_subdirectory("<mrX>" "${CMAKE_CURRENT_BINARY_DIR}/mrX_build")
target_link_libraries(app PRIVATE mrX::mrx)
```

- **手工 / IDE 接入**：将 `<mrX>/include` 加入头文件搜索路径，并递归收集 `kernel/`、`libc/`、`drivers/`、`fs/`、`components/`、`platform/` 下的 `.c` 源文件直接参与链接（**不要**收集 `test/`，也**不要**先打成静态库，否则注册段会被链接器丢弃）。
- **GNU ld 链接脚本处理**（Keil MDK / armlink 无需此步骤）：

```bash
python scripts sections -i <linker_script>.lds
```

### 5. 在应用中启动框架

在底层时钟与硬件基础初始化完成后调用一次 `mr_user_init()`：

```c
#include <mrX.h>

int main(void) {
    /* 1. 完成板级基础时钟与启动初始化 */

    /* 2. 初始化平台、已启用内核服务及所有注册的 initcall */
    mr_user_init();

    /* 3. 进入应用主循环 */
    while (1) {
    }
}
```

完整接入流程、排错顺序与 Keil MDK 同步方法见 [框架使用指南](document/usage.md)。

## 主机端 CLI 速查

统一入口为 `python scripts`（`scripts/__main__.py`），不带参数运行可进入交互式 Shell：

| 命令                                                | 用途                                       |
|:----------------------------------------------------|:-------------------------------------------|
| `python scripts package install <来源>`             | 从本地目录、描述文件或 Git 仓库安装源码包 |
| `python scripts package sync`                       | 按 `packages.toml` 安装或更新工程依赖 |
| `python scripts package status --check`             | 检查已安装文件是否被修改或缺失 |
| `python scripts kconfig [--no-ui]`                  | 打开 menuconfig 或非交互生成 `mr_config.h` |
| `python scripts htc -i <board>.hts`                 | 将 `.hts` / `.htsi` 编译为 `mr_hardgen.h`  |
| `python scripts sections -i <link>.lds`             | 为 GNU ld 链接脚本幂等注入 mrX 注册段      |
| `python scripts mdk ...`                            | 同步或维护 Keil MDK 工程文件               |
| `python scripts list`                               | 列出所有可用子命令                         |

## 文档导航

完整文档索引与各外设 `porting.md` 移植文档见 [文档总入口](document/README.md)，按主题可直接从下表切入：

| 分类                 | 文档                                                                                                                                                                                                                          | 说明                                                                 |
|:---------------------|:------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:---------------------------------------------------------------------|
| **总览与接入**       | [框架使用指南](document/usage.md) · [文档总入口](document/README.md)                                                                                                                                                          | 从零接入工程、构建排查、Keil MDK 同步与全量文档索引                  |
| **平台与芯片**       | [平台移植层](document/platform/platform.md) · [STM32 平台适配](https://github.com/mrXena/platform-st/blob/main/stm32/README.md) · [WCH CH32 平台适配](https://github.com/mrXena/platform-wch/blob/main/ch32/README.md) · [Zynq-7000 平台适配](https://github.com/mrXena/platform-xilinx/blob/main/zynq7000/README.md) · [Windows 平台适配](https://github.com/mrXena/platform-windows/blob/main/README.md) | `package install` 规范、`mr_port_*` 端口契约与各平台运行期说明 |
| **内核与 C 库**      | [内核服务](document/kernel/README.md) · [C 基础库](document/libc/README.md) · [Malloc](document/libc/malloc.md) · [String](document/libc/string.md) · [Sprintf](document/libc/sprintf.md) · [Sscanf](document/libc/sscanf.md) | Object / Clock / Timer / Work / Wait / IRQ / Slab / FIFO 及独立 C 库 |
| **驱动与文件系统**   | [设备驱动框架](document/drivers/driver.md) · [驱动组合示例](document/drivers/examples.md) · [虚拟文件系统](document/fs/fs.md)                                                                                                 | 统一设备模型、14 类标准外设、外扩芯片与 VFS / RootFS / RamFS              |
| **工具、测试与规范** | [主机脚本](document/scripts/README.md) · [测试框架](document/test/test.md) · [性能基准](benchmark/README.md) · [文档规范](document/documentation.md)                                                                          | `python scripts` 各子命令、单元测试、性能/体积基准与文档维护约定          |

## 许可证

本项目基于 [Apache-2.0](LICENSE) 许可证开源。
