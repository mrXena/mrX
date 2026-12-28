# mrX

<p align="left">
  <a href="https://github.com/mrXena/mrX/stargazers"><img src="https://img.shields.io/github/stars/mrXena/mrX?style=flat-square&logo=github&label=GitHub%20Stars" alt="GitHub stars"></a>
  <a href="https://github.com/mrXena/mrX/network/members"><img src="https://img.shields.io/github/forks/mrXena/mrX?style=flat-square&logo=github&label=GitHub%20Forks" alt="GitHub forks"></a>
  <a href="https://gitee.com/MacRsh/mrX/stargazers"><img src="https://gitee.com/MacRsh/mrX/badge/star.svg?theme=dark" alt="Gitee stars"></a>
  <a href="https://gitee.com/MacRsh/mrX/members"><img src="https://gitee.com/MacRsh/mrX/badge/fork.svg?theme=dark" alt="Gitee forks"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-blue?style=flat-square" alt="License"></a>
  <img src="https://img.shields.io/badge/Language-C-00599C?style=flat-square" alt="Language">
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
  | External chip drivers / Crypto           |  | package / sections / mdk    |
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
├── test/           # Unit test framework and subsystem test suites
├── benchmark/      # Standalone performance & image-size benchmark suite
├── document/       # Full documentation (Chinese)
├── Kconfig         # Top-level Kconfig entry
├── CMakeLists.txt  # CMake integration entry (exports mrX::mrx / mrX::test)
└── sections.toml   # Linker section definitions (initcall / driver / testcase)
```

## Supported Platforms

Platform ports live in separate Git repositories and are installed into `platform/` via
`python scripts package install`:

| Platform             | Package                | Description                                                                           | Docs                                             |
|:---------------------|:-----------------------|:--------------------------------------------------------------------------------------|:-------------------------------------------------|
| **STM32 (Generic)**  | `st,stm32`        | Based on HAL/Cube projects; auto-detects peripheral registers & cache at compile time | [STM32 Port](https://github.com/mrXena/platform-st/blob/main/stm32/README.md)            |
| **WCH CH32**         | `wch,ch32`        | Based on EVT SDK; covers CH32V00x / VM00X / V10x / V20x / V205 / V30x / V4x7          | [WCH CH32 Port](https://github.com/mrXena/platform-wch/blob/main/ch32/README.md)         |
| **Xilinx Zynq-7000** | `xilinx,zynq7000` | Classic Vitis Standalone BSP for CPU0, with GIC and on-chip peripherals               | [Zynq-7000 Port](https://github.com/mrXena/platform-xilinx/blob/main/zynq7000/README.md) |
| **Windows (Host)**   | `win`             | Host simulation and unit test execution                                               | [Windows Port](https://github.com/mrXena/platform-windows/blob/main/README.md)               |

## Optional Components

`drivers/` defines the common peripheral interfaces. For example, the platform
package implements on-chip GPIO, while an external PCA9555 uses a separate
driver from [component-drivers](https://github.com/mrXena/component-drivers).
[component-crypto](https://github.com/mrXena/component-crypto) provides the
`crypto` package. A project can install multiple components and at most one platform package.

Packages that ship documentation install it to `platform/README.md` or
`components/<name>/README.md`. The older tags used below predate this layout;
see the [package index](document/README.md#平台包) for online guides.

## Quick Start

> The commands below assume your working directory is the `mrX/` root and
> **Python 3.11+** is installed on the host.

### 1. Install Host Tool Dependencies

```bash
python -m pip install -r scripts/requirements.txt
```

### 2. Install the Platform and Required Components

Install packages before running Kconfig. The commands below require Git.
Skip the platform package if your application supplies its own port.

```bash
python scripts package install https://github.com/mrXena/platform-st.git --ref v1.0.0 --path stm32

# Optional: install the driver if the board uses a PCA9555
python scripts package install https://github.com/mrXena/component-drivers.git --ref v1.0.0 --path gpio/pca9555
```

If your project already has a `packages.toml`, run `python scripts package sync` instead.
See [Package Management](document/scripts/package/package.md) and the
[Usage Guide](document/usage.md) for setup and migration instructions.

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
  `mrX::mrx mrX::test` when building unit tests).
- **Manual / IDE Integration**: Add `<mrX>/include` to your compiler include
  paths and recursively collect `.c` source files from `kernel/`, `libc/`,
  `drivers/`, `fs/`, `components/`, and `platform/` to link directly (**do not** include
  `test/`, and **do not** archive them into a static library first,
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
synchronization, see [Usage Guide](document/usage.md).

## Host CLI Quick Reference

The unified entry point is `python scripts` (`scripts/__main__.py`; run without
arguments to launch an interactive shell):

| Command                                             | Description                                                   |
|:----------------------------------------------------|:--------------------------------------------------------------|
| `python scripts package install <source>`           | Install a local or Git source package                        |
| `python scripts package sync`                      | Install or update packages from `packages.toml`              |
| `python scripts package status --check`            | Check installed files for changes or missing files           |
| `python scripts kconfig [--no-ui]`                  | Launch menuconfig or generate `mr_config.h` non-interactively |
| `python scripts htc -i <board>.hts`                 | Compile `.hts` / `.htsi` into `mr_hardgen.h`                  |
| `python scripts sections -i <link>.lds`             | Idempotently inject mrX registration sections into GNU ld     |
| `python scripts mdk ...`                            | Synchronize or maintain Keil MDK project files                |
| `python scripts list`                               | List all available subcommands                                |

## Documentation Navigation

For the full index and peripheral `porting.md` guides, see
the [Documentation Index](document/README.md) (documents are currently written
in Chinese):

| Category             | Documents                                                                                                                                                                                                                             | Description                                                                    |
|:---------------------|:--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:-------------------------------------------------------------------------------|
| **Overview & Setup** | [Usage Guide](document/usage.md) · [Documentation Index](document/README.md)                                                                                                                                                          | End-to-end integration, build troubleshooting, Keil MDK sync, full index       |
| **Platform & Arch**  | [Platform Layer](document/platform/platform.md) · [STM32 Port](https://github.com/mrXena/platform-st/blob/main/stm32/README.md) · [WCH CH32 Port](https://github.com/mrXena/platform-wch/blob/main/ch32/README.md) · [Zynq-7000 Port](https://github.com/mrXena/platform-xilinx/blob/main/zynq7000/README.md) · [Windows Port](https://github.com/mrXena/platform-windows/blob/main/README.md) | `package install` spec, `mr_port_*` contracts, platform runtime notes         |
| **Kernel & C Lib**   | [Kernel Services](document/kernel/README.md) · [C Library](document/libc/README.md) · [Malloc](document/libc/malloc.md) · [String](document/libc/string.md) · [Sprintf](document/libc/sprintf.md) · [Sscanf](document/libc/sscanf.md) | Object, Clock, Timer, Work, Wait, IRQ, Slab, FIFO, and standalone C library    |
| **Drivers & FS**     | [Driver Framework](document/drivers/driver.md) · [Driver Examples](document/drivers/examples.md) · [Virtual File System](document/fs/fs.md)                                                                                           | Unified device model, 14 standard peripherals, external ICs, VFS/RootFS/RamFS  |
| **Tools & Tests**    | [Host Scripts](document/scripts/README.md) · [Test Framework](document/test/test.md) · [Benchmarks](benchmark/README.md) · [Doc Style Guide](document/documentation.md)                                                               | `python scripts` CLI, unit tests, performance/size benchmarks, doc conventions |

## License

This project is licensed under the [Apache-2.0](LICENSE) License.
