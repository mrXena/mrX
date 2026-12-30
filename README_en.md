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

[简体中文](README.md) | English

**mrX** is a modular C infrastructure framework and toolchain for embedded
systems. Through unified port contracts and device models, it abstracts
underlying hardware and vendor SDK differences to provide kernel primitives, a
standalone C library, standard peripheral drivers, and a virtual file system for
bare-metal and RTOS firmware.

## Architecture Overview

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

## Key Features

- **On-Demand Configuration & Low Intrusion**: Every feature and resource budget
  is controlled via Kconfig (`MR_USE_*` / `MR_CFG_*`). Your project keeps its
  original directory layout, vendor SDK, and build system—just add the include
  path, compile the framework `.c` files, and call `mr_user_init()` at startup.
- **Unified Object Model & Linker Section Registration**: Built on `mr_object_t`
  with reference counting, class inheritance, and static/dynamic lifecycles.
  Initcalls, drivers, and unit test cases are automatically collected via linker
  sections (`sections.toml`).
- **Hardware Description Decoupled from Drivers**: Includes a DTS-like Hardware
  Tree Compiler (HTC) that compiles board-level `.hts` / `.htsi` files into
  `mr_hardgen.h`. Drivers instantiate by node path, `compatible`, `label`, and
  `alias`.
- **Unified Device Driver Framework**: Provides standardized device interfaces
  and lifecycle management across 14 peripheral classes (GPIO, UART, I2C, SPI,
  ADC, DAC, DMA, TMR, PWM, WDT, FLASH, ETH, CAN, RAM), supporting decoupled
  platform backends, GPIO bit-banged buses, and seamless integration of external
  expansion IC drivers.
- **Lightweight Virtual File System**: Provides uniform file and directory
  interfaces, RootFS, and the in-memory RamFS.
- **Comprehensive Tests & Documentation**: Built-in gtest-style unit test
  framework covering all subsystems, paired with structured documentation (quick
  start, API references, and peripheral `porting.md` contracts).

## Directory Structure

```text
mrX/
├── kernel/         # Kernel services: object, clock, timer, work, wait, FIFO, slab, hashmap, log, etc.
├── libc/           # Standalone C library: malloc, string, sprintf, sscanf
├── drivers/        # Device driver framework and standard peripheral classes
├── fs/             # Virtual file system (VFS), RootFS, and RamFS
├── components/     # Installed optional components and external chip driver sources
├── include/        # Public headers and subsystem Kconfig files
├── platform/       # Active installed platform working copy (compiled into target)
├── scripts/        # Host-side Python CLI toolchain (Python 3.11+)
├── tests/          # Unit test framework and subsystem test suites
├── benchmark/      # Standalone performance & image-size benchmark suite
├── documents/      # Full documentation (Chinese)
├── Kconfig         # Top-level Kconfig entry
├── CMakeLists.txt  # CMake integration entry (exports mrX::mrx / mrX::tests)
└── sections.toml   # Linker section definitions (initcall / driver / testcase)
```

## Supported Platforms

| Platform & Setup Guide                                                                     | Processor / Environment | Project Type                                                               | Package           |
|:-------------------------------------------------------------------------------------------|:------------------------|:---------------------------------------------------------------------------|:------------------|
| [ST STM32](https://github.com/mrXena/platform-st/blob/main/stm32/README.md)                | Arm Cortex-M            | STM32Cube HAL projects across STM32 families                               | `st,stm32`        |
| [WCH CH32](https://github.com/mrXena/platform-wch/blob/main/ch32/README.md)                | RISC-V                  | CH32V projects using the WCH EVT SDK                                       | `wch,ch32`        |
| [Xilinx Zynq-7000](https://github.com/mrXena/platform-xilinx/blob/main/zynq7000/README.md) | Arm Cortex-A9 (CPU0)    | Bare-metal projects using the classic Vitis Standalone BSP                 | `xilinx,zynq7000` |
| [Windows](https://github.com/mrXena/platform-windows/blob/main/README.md)                  | Windows host            | Application development, peripheral simulation, and driver testing on a PC | `win`             |

## Optional Components

| Category     | Package & Setup Guide                                                                     | Function                                                                    |
|:-------------|:------------------------------------------------------------------------------------------|:----------------------------------------------------------------------------|
| GPIO         | [hc165](https://github.com/mrXena/component-drivers/blob/main/gpio/hc165/README.md)       | 74HC165 8-bit input expander                                                |
| GPIO         | [hc595](https://github.com/mrXena/component-drivers/blob/main/gpio/hc595/README.md)       | 74HC595 8-bit output expander                                               |
| GPIO         | [mcp23x17](https://github.com/mrXena/component-drivers/blob/main/gpio/mcp23x17/README.md) | MCP23017 (I2C) / MCP23S17 (SPI) 16-bit I/O expander                         |
| GPIO         | [pca9555](https://github.com/mrXena/component-drivers/blob/main/gpio/pca9555/README.md)   | PCA9555 16-bit I2C I/O expander                                             |
| GPIO         | [pcf8574](https://github.com/mrXena/component-drivers/blob/main/gpio/pcf8574/README.md)   | PCF8574 / PCF8574A 8-bit I2C I/O expander                                   |
| ADC          | [ads1x15](https://github.com/mrXena/component-drivers/blob/main/adc/ads1x15/README.md)    | ADS1015 / ADS1115 4-channel I2C ADC                                         |
| ADC          | [mcp3008](https://github.com/mrXena/component-drivers/blob/main/adc/mcp3008/README.md)    | MCP3008 8-channel 10-bit SPI ADC                                            |
| DAC          | [mcp4725](https://github.com/mrXena/component-drivers/blob/main/dac/mcp4725/README.md)    | MCP4725 single-channel 12-bit I2C DAC                                       |
| DAC          | [mcp4922](https://github.com/mrXena/component-drivers/blob/main/dac/mcp4922/README.md)    | MCP4922 dual-channel 12-bit SPI DAC                                         |
| PWM          | [pca9685](https://github.com/mrXena/component-drivers/blob/main/pwm/pca9685/README.md)    | PCA9685 16-channel 12-bit I2C PWM output                                    |
| Flash        | [spi-nor](https://github.com/mrXena/component-drivers/blob/main/flash/spi-nor/README.md)  | Generic JEDEC SPI NOR flash driver                                          |
| Cryptography | [crypto](https://github.com/mrXena/component-crypto)                                      | SHA-256, HMAC-SHA-256, P-256 curve operations, and ECDSA P-256 verification |
| Virtual machine | [xvm](https://github.com/mrXena/component-xvm) · [xvm-isa-riscv32](https://github.com/mrXena/component-xvm/tree/main/isa/riscv32) | VM core, VIDL compiler and optional RV32 backend |

## Quick Start

- **Host tools**: run the commands below from the `mrX/` root with Python 3.11+.
- **Target compiler**: the core uses C99 and GNU-style attributes.
  See [toolchain requirements](documents/usage.md#工具链要求) for GCC, Clang, and
  Arm Compiler (Keil MDK).

### 1. Install Host Tool Dependencies

```bash
python -m pip install -r scripts/requirements.txt
```

### 2. Install the Platform and Required Components

Install packages before running Kconfig. The commands below require Git.
Skip the platform package if your application supplies its own port.

```bash
python scripts package install https://github.com/mrXena/platform-st.git --ref v1.0.0 --path stm32

# Optional: install the driver for a 74HC595 output expander
python scripts package install https://github.com/mrXena/component-drivers.git --ref v1.0.0 --path gpio/hc595
```

If your project already has a `packages.toml`, run `python scripts package sync`
instead.
See [Package Management](documents/scripts/package/package.md) and the
[Usage Guide](documents/usage.md) for setup and migration instructions.

### 3. Configure Features & Generate Headers

```bash
# Open interactive menuconfig and generate include/mrX/mr_config.h
python scripts kconfig

# Required with MR_USE_DRIVER: substitute your board file
python scripts htc -i board.hts
```

### 4. Integrate into Your Build & Linker Script

- **CMake Integration (recommended, CMake ≥ 3.20)**: Set `MRX_PORT_TARGET`,
  `MRX_PLATFORM_DIR`, `MRX_INCLUDE_DIRS`, and `MRX_BUILD_TESTS` as needed before
  `add_subdirectory(<mrX> ...)`, then link `mrX::mrx` (or both
  `mrX::mrx mrX::tests` when building unit tests).
- **Manual / IDE Integration**: Add `<mrX>/include` to your compiler include
  paths and recursively collect `.c` source files from `kernel/`, `libc/`,
  `drivers/`, `fs/`, `components/`, and `platform/` to link directly (**do not**
  include
  `tests/`, and **do not** archive them into a static library first,
  or linker-section registrations will be stripped).
- **GNU ld Linker Script** (not needed for Keil MDK / armlink):

```bash
python scripts sections -i <linker_script>.lds
```

### 5. Initialize the Framework in Your Application

Call `mr_user_init()` once after low-level clocks and basic hardware
initialization are complete:

```c
#include <mrX.h>

int main(void) {
    /* 1. Complete board-level clock and startup initialization */

    /* 2. Initialize platform, enabled kernel services, and all registered initcalls */
    mr_user_init();

    /* 3. Enter application main loop */
    while (1) {
    }
}
```

For the complete integration guide, troubleshooting checklist, and Keil MDK
synchronization, see [Usage Guide](documents/usage.md).

## Documentation Navigation

For the full index and peripheral `porting.md` guides, see
the [Documentation Index](documents/README.md) (documents are currently written
in Chinese):

| Category               | Documents                                                                                                                                                                                                                             | Description                                                                   |
|:-----------------------|:--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:------------------------------------------------------------------------------|
| **Overview & Setup**   | [Usage Guide](documents/usage.md) · [Documentation Index](documents/README.md)                                                                                                                                                          | End-to-end integration, build troubleshooting, Keil MDK sync, full index      |
| **Porting**            | [Platform Layer](documents/platform/platform.md)                                                                                                                                                                                       | Package layout and `mr_port_*` interfaces                                     |
| **Host Tools**         | [CLI Quick Reference](documents/scripts/README.md#入口与命令列表)                                                                                                                                                                      | `python scripts` commands and examples                                        |
| **Kernel & C Lib**     | [Kernel Services](documents/kernel/README.md) · [C Library](documents/libc/README.md) · [Malloc](documents/libc/malloc.md) · [String](documents/libc/string.md) · [Sprintf](documents/libc/sprintf.md) · [Sscanf](documents/libc/sscanf.md) | Object, Clock, Timer, Work, Wait, IRQ, Slab, FIFO, and standalone C library   |
| **Drivers & FS**       | [Driver Framework](documents/drivers/driver.md) · [Driver Examples](documents/drivers/examples.md) · [Virtual File System](documents/fs/fs.md)                                                                                           | Unified device model, 14 standard peripherals, external ICs, VFS/RootFS/RamFS |
| **Tests & Guidelines** | [Test Framework](documents/tests/test.md) · [Benchmarks](benchmark/README.md) · [Doc Style Guide](documents/documentation.md)                                                                                                            | Unit tests, performance and size benchmarks, documentation conventions        |

## License

This project is licensed under the [Apache-2.0](LICENSE) License.
