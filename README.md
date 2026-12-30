# mrX

<p align="left">
  <a href="https://github.com/mrXena/mrX/stargazers"><img src="https://img.shields.io/github/stars/mrXena/mrX?style=flat-square&logo=github&label=GitHub%20Stars" alt="GitHub stars"></a>
  <a href="https://github.com/mrXena/mrX/network/members"><img src="https://img.shields.io/github/forks/mrXena/mrX?style=flat-square&logo=github&label=GitHub%20Forks" alt="GitHub forks"></a>
  <a href="https://gitee.com/MacRsh/mrX/stargazers"><img src="https://gitee.com/MacRsh/mrX/badge/star.svg?theme=dark" alt="Gitee stars"></a>
  <a href="https://gitee.com/MacRsh/mrX/members"><img src="https://gitee.com/MacRsh/mrX/badge/fork.svg?theme=dark" alt="Gitee forks"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-blue?style=flat-square" alt="License"></a>
  <img src="https://img.shields.io/badge/Language-C99-00599C?style=flat-square" alt="Language">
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
  | External chip drivers / Crypto / XVM     |  | package / sections / mdk    |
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
├── tests/          # 单元测试框架与各子系统测试用例
├── benchmark/      # 性能基准套件与镜像体积测量（独立应用）
├── ci/             # CI 配置、外部消费示例（consumer/）与跨仓集成验证
├── documents/      # 完整文档体系
├── Kconfig         # 顶层配置入口
├── CMakeLists.txt  # CMake 集成入口（导出 mrX::mrx / mrX::tests）
└── sections.toml   # 注册段定义（initcall / driver / testcase）
```

## 已支持平台

| 平台与接入文档                                                                             | 处理器 / 运行环境     | 适用工程                                   | 包名              |
|:-------------------------------------------------------------------------------------------|:----------------------|:-------------------------------------------|:------------------|
| [ST STM32](https://github.com/mrXena/platform-st/blob/main/stm32/README.md)                | Arm Cortex-M          | 基于 STM32Cube HAL 的多系列 STM32 工程     | `st,stm32`        |
| [WCH CH32](https://github.com/mrXena/platform-wch/blob/main/ch32/README.md)                | RISC-V                | 基于 WCH EVT SDK 的 CH32V 系列工程         | `wch,ch32`        |
| [Xilinx Zynq-7000](https://github.com/mrXena/platform-xilinx/blob/main/zynq7000/README.md) | Arm Cortex-A9（CPU0） | 使用经典版 Vitis Standalone BSP 的裸机工程 | `xilinx,zynq7000` |
| [Windows](https://github.com/mrXena/platform-windows/blob/main/README.md)                  | Windows 主机          | 在 PC 上运行应用、仿真外设和测试驱动       | `win`             |

## 可选组件

| 类别   | 包名与接入文档                                                                            | 功能                                                     |
|:-------|:------------------------------------------------------------------------------------------|:---------------------------------------------------------|
| GPIO   | [hc165](https://github.com/mrXena/component-drivers/blob/main/gpio/hc165/README.md)       | 74HC165，8 路输入扩展                                    |
| GPIO   | [hc595](https://github.com/mrXena/component-drivers/blob/main/gpio/hc595/README.md)       | 74HC595，8 路输出扩展                                    |
| GPIO   | [mcp23x17](https://github.com/mrXena/component-drivers/blob/main/gpio/mcp23x17/README.md) | MCP23017（I2C）/ MCP23S17（SPI），16 路输入输出扩展      |
| GPIO   | [pca9555](https://github.com/mrXena/component-drivers/blob/main/gpio/pca9555/README.md)   | PCA9555，16 路 I2C 输入输出扩展                          |
| GPIO   | [pcf8574](https://github.com/mrXena/component-drivers/blob/main/gpio/pcf8574/README.md)   | PCF8574 / PCF8574A，8 路 I2C 输入输出扩展                |
| ADC    | [ads1x15](https://github.com/mrXena/component-drivers/blob/main/adc/ads1x15/README.md)    | ADS1015 / ADS1115，4 通道 I2C 模数转换                   |
| ADC    | [mcp3008](https://github.com/mrXena/component-drivers/blob/main/adc/mcp3008/README.md)    | MCP3008，8 通道 10 位 SPI 模数转换                       |
| DAC    | [mcp4725](https://github.com/mrXena/component-drivers/blob/main/dac/mcp4725/README.md)    | MCP4725，单通道 12 位 I2C 数模转换                       |
| DAC    | [mcp4922](https://github.com/mrXena/component-drivers/blob/main/dac/mcp4922/README.md)    | MCP4922，双通道 12 位 SPI 数模转换                       |
| PWM    | [pca9685](https://github.com/mrXena/component-drivers/blob/main/pwm/pca9685/README.md)    | PCA9685，16 通道 12 位 I2C PWM 输出                      |
| Flash  | [spi-nor](https://github.com/mrXena/component-drivers/blob/main/flash/spi-nor/README.md)  | 通用 JEDEC SPI NOR Flash 驱动                            |
| 密码学 | [crypto](https://github.com/mrXena/component-crypto)                                      | SHA-256、HMAC-SHA-256、P-256 曲线运算与 ECDSA P-256 验签 |
| 虚拟机 | [xvm](https://github.com/mrXena/component-xvm) · [xvm-isa-riscv32](https://github.com/mrXena/component-xvm/tree/main/isa/riscv32) | 虚拟机核心、VIDL 编译器与可选 RV32 后端 |

## 快速开始

- **主机工具**：使用 Python 3.11+，在 `mrX/` 根目录执行以下命令。
- **目标编译器**：框架核心使用 C99 和 GNU 风格的编译器属性，支持 GCC、Clang 和 Arm Compiler（Keil MDK）。详见[工具链要求](documents/usage.md#工具链要求)。

### 1. 安装主机工具依赖

```bash
python -m pip install -r scripts/requirements.txt
```

### 2. 安装目标平台和所需组件

在 Kconfig 配置前安装所需的包。以下命令需要 Git；自备平台端口的工程可跳过平台安装。

```bash
python scripts package install https://github.com/mrXena/platform-st.git --ref v1.0.0 --path stm32

# 可选：使用 74HC595 扩展输出时安装其驱动
python scripts package install https://github.com/mrXena/component-drivers.git --ref v1.0.0 --path gpio/hc595
```

已有 `packages.toml` 的工程可直接执行 `python scripts package sync`。首次接入或从旧版迁移时，参见[源码包管理](documents/scripts/package/package.md) 和[框架使用指南](documents/usage.md)。

### 3. 配置功能与生成头文件

```bash
# 打开 menuconfig 交互配置并生成 include/mrX/mr_config.h
python scripts kconfig

# 启用 MR_USE_DRIVER 时必需，请替换为实际板级文件（示例格式见 ci/consumer/board.hts）
python scripts htc -i board.hts
```

### 4. 纳入应用构建与链接段

- **CMake 接入（推荐，CMake ≥ 3.20）**：在 `add_subdirectory(<mrX> ...)` 之前按需设置 `MRX_PORT_TARGET`、`MRX_PLATFORM_DIR`、`MRX_INCLUDE_DIRS`、`MRX_BUILD_TESTS`，随后直接链接 `mrX::mrx`（跑单元测试时同时链接 `mrX::mrx mrX::tests`）：

```cmake
add_subdirectory("<mrX>" "${CMAKE_CURRENT_BINARY_DIR}/mrX_build")
target_link_libraries(app PRIVATE mrX::mrx)
```

- **手工 / IDE 接入**：将 `<mrX>/include` 加入头文件搜索路径，并递归收集 `kernel/`、`libc/`、`drivers/`、`fs/`、`components/`、`platform/` 下的 `.c` 源文件直接参与链接（**不要**收集 `tests/`，也 **不要**先打成静态库，否则注册段会被链接器丢弃）。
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

完整接入流程、排错顺序与 Keil MDK 同步方法见 [框架使用指南](documents/usage.md)。

## 文档导航

完整文档索引与各外设 `porting.md` 移植文档见 [文档总入口](documents/README.md)，按主题可直接从下表切入：

| 分类               | 文档                                                                                                                                                                                                                          | 说明                                                                 |
|:-------------------|:------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:---------------------------------------------------------------------|
| **总览与接入**     | [框架使用指南](documents/usage.md) · [文档总入口](documents/README.md)                                                                                                                                                          | 从零接入工程、构建排查、Keil MDK 同步与全量文档索引                  |
| **平台移植**       | [平台移植层](documents/platform/platform.md)                                                                                                                                                                                   | 平台包结构与 `mr_port_*` 接口                                        |
| **主机工具**       | [CLI 速查](documents/scripts/README.md#入口与命令列表)                                                                                                                                                                         | `python scripts` 子命令与使用示例                                    |
| **内核与 C 库**    | [内核服务](documents/kernel/README.md) · [C 基础库](documents/libc/README.md) · [Malloc](documents/libc/malloc.md) · [String](documents/libc/string.md) · [Sprintf](documents/libc/sprintf.md) · [Sscanf](documents/libc/sscanf.md) | Object / Clock / Timer / Work / Wait / IRQ / Slab / FIFO 及独立 C 库 |
| **驱动与文件系统** | [设备驱动框架](documents/drivers/driver.md) · [驱动组合示例](documents/drivers/examples.md) · [虚拟文件系统](documents/fs/fs.md)                                                                                                 | 统一设备模型、14 类标准外设、外扩芯片与 VFS / RootFS / RamFS         |
| **测试与规范**     | [测试框架](documents/tests/test.md) · [性能基准](benchmark/README.md) · [文档规范](documents/documentation.md)                                                                                                                   | 单元测试、性能与体积基准、文档维护约定                               |

## 许可证

本项目基于 [Apache-2.0](LICENSE) 许可证开源。
