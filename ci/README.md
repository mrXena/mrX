# mrX CI 说明

本目录提供框架测试、包集成检查和各子仓库共用的构建工具。各仓库可从自己的 `ci/run.py` 启动测试。平台 SDK 参数、板级 HardTree 和组件用例由对应仓库维护。

## 目录结构

```text
ci/
├── README.md                   # 本文档
├── constraints.txt             # CI Python 依赖版本（包含覆盖率工具及传递依赖）
├── coveragerc                  # Python 覆盖率范围与门槛（scripts/ci >= 60%）
├── run.py                      # 统一 CI 入口及单目标构建执行器
├── dependencies.toml           # mrXena 平台、组件的仓库名和包路径
├── dependencies.py             # CI、测试和基准共用的包来源与安装命令
├── common/                     # 共用调度、工具链、工作区和构建工具
│   ├── scheduler.py                # 本地 CI 矩阵、预检及调度
│   ├── build.py                    # 并发参数与厂商平台对象编译
│   ├── fixtures.py                 # 独立安装包与 HardTree 测试辅助函数
│   ├── report.py                   # 简洁日志摘要与耗时格式
│   ├── display.py                  # 简洁的阶段及心跳输出
│   ├── toolchain.py                # 编译器发现、能力探测和独立进程环境
│   ├── toolchains.toml             # 自动安装规则及固定归档摘要
│   ├── install.py                  # 显式授权的缺失工具链与依赖安装
│   ├── sdk_cache.py                # 厂商 SDK 头文件缓存及网络重试
│   └── workspace.py                # CI 私有源码快照与输出目录互斥保护
├── baremetal/                  # 裸机交叉编译资源（无厂商 SDK）
│   ├── Kconfig                 # 裸机 CI 专用 Kconfig（扩展 D/I-cache stub 选项）
│   ├── baremetal.lds           # 裸机交叉编译链接脚本
│   ├── stub.c                  # 裸机最小 port 层桩实现
│   └── configs/
│       ├── minimal.config      # 仅核心内核的最小配置
│       ├── test.config         # 全功能（含驱动、文件系统与测试）32 位裸机配置
│       └── extra.config        # 扩展配置（启用 D/I-cache stub 与内核 trace）
├── consumer/                   # 仓库外部 CMake 消费 mrX::mrx 的最小验证工程
│   ├── CMakeLists.txt          # 外部工程 CMakeLists（add_subdirectory + MRX_* 参数）
│   ├── app.config              # 外部消费最小 Kconfig 配置
│   ├── board.hts               # 外部消费最小 HardTree 描述
│   ├── port.c                  # 应用侧自备最小端口实现
│   ├── main.c                  # 启动与 initcall 注册段验证入口
│   └── run.py                  # 在仓库外临时目录执行生成、配置、编译、链接与启动测试
├── win/                        # Windows 仿真与单元测试资源
│   ├── main.c                  # Windows 测试入口（初始化 mr_user_init 并运行 MR_TEST）
│   └── configs/
│       ├── test.config         # Win64 全功能测试（内部 libc 实现）
│       ├── win32.config        # Win32 全功能测试（内部 libc 实现）
│       └── host_libc.config    # Win64 全功能测试（宿主机标准库 libc 回退实现）
└── integration/
    ├── run.py                  # 单仓库测试入口，默认使用最新 main，支持本地源码
    ├── sources.py              # 解析测试资源并复用包缓存
    ├── host.py                 # 在隔离工作区准备 Windows 和组件测试
    └── vendor.py               # 加载对应平台仓库的交叉编译脚本
```

## GitHub Actions 流水线

| 工作流 | 触发 | 测试内容 |
|---|---|---|
| [CI](../.github/workflows/ci.yml) | PR、推送、手动 | actionlint、Python 测试、Windows、ARM/RV32 裸机、CMake 外部工程；PR 和手动额外运行 ASan + UBSan |
| [Integration](../.github/workflows/integration.yml) | PR、推送、手动 | F407、CH32V003、ZedBoard CPU0 和 4 个宿主任务（Windows、外扩驱动、Crypto、XVM）；PR 选 Win64，其他运行增加 Win32 |
| [Nightly](../.github/workflows/nightly.yml) | 每日 00:00 UTC、手动 | 调用 Integration，显式检出框架 `develop`，逐仓解析 `main` 的实际 SHA，宿主任务运行 Win64 和 ASan + UBSan |

PR 和推送覆盖 `master`、`main`、`develop`。GitHub 只从默认分支启动定时任务；`nightly.yml` 和它调用的 `integration.yml` 需同时存在于默认分支。任务启动后才会检出 `develop`。

Python 语句覆盖率门槛为 60%，Win64 默认和宿主 libc 两种配置的 C 行覆盖率门槛分别为 80%、83%。框架 CI 上传覆盖率报告和 Sanitizer 日志。芯片检查仅编译对象，不链接固件、不上板。

### 跨仓库版本

[dependencies.toml](dependencies.toml) 列出仓库和包路径。框架 CI 默认跟踪各平台和组件的 `main`，各子仓库 CI 跟踪框架的 `develop`。应用工程使用独立的 [`packages.toml`](../documents/scripts/package/package.md#工程清单-packagestoml) 选择版本。

每次运行只解析所需仓库的分支头，并打印实际提交 SHA。同一次命令启动的子任务共享解析结果，包、测试和构建脚本来自同一提交。GitHub Actions 的矩阵任务各自独立运行。远端查询失败时会报错；要复现某次构建，可检出日志中的提交并指定本地路径。`--latest` 仍可用于兼容旧命令。

厂商平台提供 `ci/<平台>/compile.py`，Windows 提供 `tests/sim_test.c`，组件提供 `tests/*.c`，驱动组件还需提供 `tests/drivers.hts`。厂商平台的定时任务检查最新 SDK，框架 Nightly 使用已验证的 SDK。

宿主测试统一包含 `<mrX/tests/mr_test.h>`。为兼容旧包，CI 仅在临时工作区生成旧路径的转发头。驱动和 XVM 任务先运行 `tests/test_*.py`，然后编译 C 套件。包含 `tests/syscall.vidl` 的 XVM 版本通过已安装的 `vidlc` 生成绑定；可加 `--rv32-guest` 编译真实的 RV32 测试程序。

XVM 核心包和 `isa/riscv32` 包取自同一仓库。发布前可以在框架根目录用 `python ci/run.py --only-scripts --component xvm=../mrX-component-xvm` 验证本地两个包和其余远端依赖。

本地覆盖和最新分支检查会加载对应仓库的 Python 和 C 测试代码，请只使用可信来源。测试版本选择示例（在框架根目录执行）：

```bash
python ci/integration/run.py platform-st --job f407
python ci/integration/run.py platform-wch --job ch32v003
python ci/integration/run.py component-drivers --source ../component-drivers --job win64
python ci/integration/run.py component-crypto --source ../component-crypto --job sha256-only
python ci/integration/run.py component-xvm --source ../component-xvm --job win64
```

各仓库的完整矩阵：[STM32](https://github.com/mrXena/platform-st/tree/main/ci)、[CH32](https://github.com/mrXena/platform-wch/tree/main/ci)、[Zynq-7000](https://github.com/mrXena/platform-xilinx/tree/main/ci)、[Windows](https://github.com/mrXena/platform-windows/tree/main/ci)、[外扩驱动](https://github.com/mrXena/component-drivers/tree/main/ci)、[加密组件](https://github.com/mrXena/component-crypto/tree/main/ci)、[XVM](https://github.com/mrXena/component-xvm/tree/main/ci)。

CI 使用 [constraints.txt](constraints.txt) 固定 Python 包版本，外部 GitHub Actions 固定到完整提交 SHA；runner 固定 OS 系列，系统镜像和 apt/MSYS2 包版本会在日志中记录。

## Kconfig 预设说明

| 预设路径                              | 适用目标                    | 说明                                                                |
|---------------------------------------|-----------------------------|---------------------------------------------------------------------|
| `ci/win/configs/test.config`          | `win64`                     | Win64 默认全功能测试，启用内部 libc、驱动、文件系统与 `MR_USE_TEST` |
| `ci/win/configs/win32.config`         | `win32`                     | Win32 全功能测试，关闭 `MR_USE_ARCH_64B`，验证 32 位指针与对齐逻辑  |
| `ci/win/configs/host_libc.config`     | `win64`                     | 切换至宿主机标准库 libc 回退实现（`*_STD`），同时开启内核 trace     |
| `ci/baremetal/configs/test.config`    | `arm-none-eabi` / `riscv32` | 32 位裸机全功能交叉编译检查（无厂商 SDK）                           |
| `ci/baremetal/configs/minimal.config` | `arm-none-eabi`             | 最小内核裁剪配置（关闭高分辨率时钟、驱动和文件系统）                |
| `ci/baremetal/configs/extra.config`   | `arm-none-eabi`             | 额外启用 `MR_USE_DCACHE`/`MR_USE_ICACHE` stub 与内核 trace          |

Windows 预设均运行 `can` 公共层测试和 `win_sim` 中的 CAN 仿真测试。Win64 默认预设启用 CAN-FD，Win32 和 Win64 `host_libc` 预设仅启用 Classic CAN。裸机 `test` 和 `extra` 预设分别交叉编译 CAN-FD 和 Classic CAN。

## 本地运行指南

所有命令均在仓库根目录执行。本地 CI 需要 Git（检出目录，不要求提交当前修改）。平台编译、Win64 基准和脚本集成测试每次运行都会向 GitHub 查询所需仓库的 `main`，已下载的对象可从 `~/.cache/mrx/package/` 复用。各平台分别安装到临时工作区，不改动当前工程的平台。Python 3.11+ 和 Git 是基础前提。无参数运行完整本地矩阵，默认只复用本机工具链：

```bash
python ci/run.py
python ci/run.py --check
python ci/run.py --list
python ci/run.py --dry-run
python ci/run.py --parallel 2 --jobs 4
python ci/run.py --verbose
python ci/run.py --plain
python ci/run.py --job win64 --job f407
python ci/run.py --install-missing
```

### 多仓库联调

`--platform NAME=DIR` 和 `--component NAME=DIR` 可重复指定。`NAME` 是仓库名去掉 `platform-` 或 `component-` 后的部分，`DIR` 指向仓库根目录，相对路径从命令执行目录解析。目录名可以自定义。以下示例假设各仓库按 GitHub 名称并排检出：

```bash
python ci/run.py --job f407 --platform st=../platform-st
python ci/run.py --target win64 --skip-scripts --platform windows=../platform-windows
python ci/run.py --job scripts --component drivers=../component-drivers --component crypto=../component-crypto
```

平台可选 `windows`、`st`、`wch`、`xilinx`，组件可选 `drivers`、`crypto`、`xvm`。指定的仓库直接从工作目录安装，包含未提交修改；其余仓库使用最新 `main`。启动前校验该仓库所有包的清单和名称。参数只改变包来源，测试目标仍由 `--job`、`--target` 等参数决定。`--upstream-sdk` 只控制厂商 SDK 版本。

`scripts` 任务会逐一验证配置中的包能否安装，并核对实际来源、提交和子目录。单独检查默认依赖可执行 `python -m unittest scripts.tests.test_ci_dependencies`。

### 本地矩阵与日志

默认矩阵共 18 个验证任务，覆盖 Python 单元测试（含 60% 覆盖率门槛）、Windows 三种配置、Sanitizer、ARM 三种配置、RV32、四种 STM32、三种 CH32、Zynq 和 CMake Consumer。本地 Windows x64 支持原生 Windows 测试；其他宿主系统不执行 Windows EXE。CMake Consumer 在 Windows/Linux x64 上运行。SDK 默认采用固定提交，`--upstream-sdk` 显式选择上游 HEAD。GitHub Actions 专用的 actionlint、上传产物等步骤不属于本地矩阵。

每个 Job 保留独立工作区，完整日志位于 `build/ci/suites/suite-*/<job>.log`。终端使用类似 CMake/Ninja 的逐行文本输出：`--` 表示状态信息，`[n/total] PASS/FAIL` 表示已结束的 Job，附耗时及可识别的测试/覆盖率指标。任务阶段发生变化时及时输出状态，例如平台安装、指定 SDK 仓库的获取与检出、配置生成、编译、链接和测试；同一阶段的编译计数与等待提示间隔至少 10 秒。预检仍每 10 秒输出心跳。没有新日志不代表任务故障，也不代表重复执行了测试。不使用动态面板、进度条或控制字符；交互式终端与重定向输出使用同一格式，`--plain` 保留为兼容参数。默认仅在 `--check` 或 `--verbose` 时列出编译器完整路径。失败时优先显示实际错误，省略内部 Runner 前缀及不必要的 Traceback 帧。安装缓存被占用等预检失败归入 BLOCKED。最终结果另存 `summary.txt`，原始日志不截断。若需在终端查看完整日志，可加 `--verbose`，每个 Job 完成后集中输出其日志，避免并行任务交错。缺失依赖的 BLOCKED 和执行失败的 FAIL 均使入口返回非零；不支持的宿主目标标记 SKIP（不计为通过）。`--fail-fast` 遇到预检失败时不启动构建；执行失败后停止调度新任务，已启动任务正常结束。`--parallel` 默认 1，`--jobs` 控制每个构建任务的编译并发数，包括 Windows、裸机、厂商平台和 CMake Consumer。矩阵模式下未指定 `--jobs` 时，按逻辑 CPU 数除以 `--parallel` 向下取整，限制在 1～8；例如 `--parallel 2 --jobs 4` 最多同时运行两个任务，每个任务最多并发编译 4 个源文件。平台和 Consumer 独立入口也支持 `--jobs` / `-j`。

同一次预检中，相同 Python 依赖组合只复用成功的检查结果；安装依赖或工具链时清空记录。检查失败的任务仍单独报告，后续任务会重新检查。

### 厂商 SDK 缓存

STM32、CH32、Zynq 的 SDK 头文件共享 `build/ci/sdk-cache/` 缓存，按仓库 URL、实际 Git commit、头文件选择范围及子模块元数据需求区分条目。每次先校验清单和文件 SHA256，再将完整头文件复制到独立 Job；缓存不保留 Git 对象库，不依赖后续懒加载。固定 commit 的有效缓存可以离线复用，`--upstream-sdk` 则每次联网解析实际 HEAD，不会把旧缓存误当成最新版本。STM32 的 CMSIS、HAL、Device 分别缓存。

首次获取或缓存损坏时重新下载，网络相关 fetch/checkout/元数据读取失败最多尝试 3 次，带退避等待；证书验证错误及非网络错误不盲目重试。Git SSL 验证保持开启，不修改全局配置。相同缓存键由文件锁保护，下载和校验成功后原子发布；其他 SDK 可并行获取。损坏条目保留为 `invalid-*`，不会被使用。需要清理缓存时，先停止所有 CI，再删除 `build/ci/sdk-cache/`。此缓存不包含编译产物。终端显示下载、等待或重试状态，结果行注明 SDK 缓存命中数量，完整诊断保留在 Job 日志中。

### 工具链发现与自动安装

- 优先使用显式 `--cc`、目标环境变量 `MRX_CC_WIN64`、`MRX_CC_WIN32`、`MRX_CC_SANITIZE`、`MRX_CC_ARM_NONE_EABI`、`MRX_CC_RISCV32`、`MRX_CC_CH32`、`MRX_CC_NATIVE`，其次扫描 PATH 和现有 MSYS2。自定义 MSYS2 目录可设置 `MSYS2_ROOT` 或 `MSYS2_LOCATION`。
- 显式编译器及环境变量指定的路径在切换独立工作区前解析为绝对路径。先校验编译目标和最小编译/链接/运行能力（交叉编译不运行固件），Windows 子进程排除识别出的冲突工具链 bin 目录并尽量避免系统错误弹窗。不会修改全局 PATH。Job 启动后仅追加所需的 Python 依赖路径，不重新插入其他缓存工具链目录。
- `--install-missing` 仅在全量或 `--job` 模式下授权安装；`--check`、`--list`、`--dry-run` 不安装。默认不自动修改机器环境。安装阶段沿用 `--` 状态行和 10 秒心跳，显示下载、校验、解压或包管理器操作；pip、pacman、apt 的完整输出保存在 `build/ci/install-logs/`。
- Python 缺失依赖按 `ci/constraints.txt` 安装到 `build/ci/python-deps/`，不修改全局 site-packages。已安装的 Python 依赖优先复用。
- Windows 利用现有 MSYS2 的 pacman 安装 GCC、Clang、交叉工具链等。Linux 支持已具备权限的 apt-get，不调用 sudo；无权限或没有支持的包管理器时，明确提示用户手动准备环境。包管理器验证仓库签名，具体版本取决于本机仓库；不自动升级整个 MSYS2 或操作系统。
- WCH GCC12 的 x64 Linux 1.92 和 Windows 1.91 归档固定下载地址和 SHA256 （见 `ci/common/toolchains.toml`），安装到 `build/ci/toolchains/`。Windows 1.92 未提供可核对的摘要，故采用有摘要的 1.91；亦可通过 `MRX_CC_CH32` 指定其他经能力验证的版本。所有安装完成后重新验证，不将安装成功等同于测试通过。请不要在其他 CI 正在使用同一系统工具链时进行包管理器安装。

也可以手动准备 Python 依赖：

```bash
python -m pip install -c ci/constraints.txt -r scripts/requirements.txt coverage gcovr
```

运行注意事项：

- `ci/run.py`、芯片平台编译入口与外部 CMake 消费检查为每次执行创建独立源码快照，复制当前检出目录中的已跟踪文件及未被 Git 忽略的新增文件，包含尚未提交的修改，不使用 Git HEAD 的内容。准备快照期间不要修改源码。
- 快照不复制原仓库已安装的平台、安装状态及生成配置/硬件头文件。Windows 和厂商平台在各自快照内自动安装，裸机目标使用干净快照；原仓库的安装状态不受影响。任务完成后自动删除快照。
- 默认输出目录为 `build/ci/<target>/job-*`（Sanitizer 为 `build/ci/win64-sanitizers/job-*`，仅脚本测试为 `build/ci/scripts/job-*`）。可并行运行多个任务；显式指定相同 `--build-dir` 的并发任务会被拒绝，而不是覆盖对方的产物。日志打印实际输出目录。`--jobs` 仍可控制单次构建内部的并行编译。
- 仓库内的输出路径必须是 `build/` 的子目录，不能使用源码目录、仓库根目录或其祖先目录。外部输出路径必须是尚不存在、空的或已由 CI 使用的专用目录；输出目录内的符号链接、Windows 重解析点及硬链接文件会被拒绝。请勿手动将多个 Job 的输出目录设置成父子关系。
- 使用 `--keep-workspace` 可保留快照，便于调试构建产物或检查已安装平台；旧参数 `--keep-platform` 是其别名，不再保留或修改原仓库中的平台。默认清理快照后，构建产物中记录的临时源码路径可能不存在。
- 复用 `--build-dir` 并启用 `--coverage` 时，脚本会在构建前清理旧的 `coverage.xml` 与 `coverage/`，避免构建失败后误读历史报告。

### 1. 仅运行 Python CLI 单元测试

```bash
python ci/run.py --only-scripts
```

### 2. 运行 Windows C 测试套件（需要 MSYS2 MinGW-w64 或 CLANG64）

```powershell
# 单独运行 win64（动态探测兼容工具链）
python ci/run.py --target win64

# 指定配置与编译选项（如 host-libc + -O2 + -Werror）
python ci/run.py --skip-scripts --target win64 --config ci/win/configs/host_libc.config --optimize --werror

# 使用 CLANG64 运行 ASan + UBSan 检查
python ci/run.py --skip-scripts --sanitize

# 运行单个测试套件或用例
python ci/run.py --skip-scripts --target win64 --suite fifo
python ci/run.py --skip-scripts --target win64 --case fifo push_pop
```

### 3. 裸机交叉编译检查

```bash
python ci/run.py --skip-scripts --target arm-none-eabi --config ci/baremetal/configs/test.config
python ci/run.py --skip-scripts --target riscv32 --config ci/baremetal/configs/test.config
```

### 4. 芯片平台编译检查

需先安装对应交叉工具链。脚本会在各自的临时源码快照中自动安装 mrX 平台包，不需要手动安装或卸载原仓库的平台：

```bash
# STM32（支持目标：f103 / f407 / h563 / h743）
python ci/integration/vendor.py h563

# CH32（支持目标：ch32v003 / ch32v203 / ch32v307）
python ci/integration/vendor.py ch32v003

# Zynq-7000（支持目标：zed）
python ci/integration/vendor.py zed
```

在任一平台编译命令后追加 `--upstream-sdk`，即可在本地复现与每日定时任务相同的上游默认分支 `HEAD` SDK 检查；也可用 `--cc` 显式指定交叉编译器路径。

### 5. 外部 CMake 消费检查

安装 CMake、宿主机 GCC 和 Python 依赖后运行：

```bash
python ci/consumer/run.py
```

脚本在干净的源码快照和仓库外临时目录完成配置、构建和启动验证，不读取或修改原仓库已安装的平台。显式指定 `--work-dir` 时，保留外部构建目录及该次源码快照，以便 CMake 后续访问源码；同一外部工作目录不允许并发写入。

## 常用脚本参数速查

### `ci/run.py`

| 参数                                           | 说明                                                                                 |
|------------------------------------------------|--------------------------------------------------------------------------------------|
| `--target {arm-none-eabi,riscv32,win32,win64}` | 单目标配置（无参数则运行完整矩阵）                                                   |
| `--platform NAME=DIR` / `--component NAME=DIR` | 使用本地仓库源码，可重复指定，见[多仓库联调](#多仓库联调)                            |
| `--cc CC`                                      | 指定 C 编译器可执行文件路径                                                          |
| `--config CONFIG`                              | 指定 Kconfig `.config` 预设路径                                                      |
| `--build-dir BUILD_DIR`                        | 指定构建输出目录（默认在目标目录下自动创建唯一的 `job-*` 子目录）                    |
| `--jobs`, `-j JOBS`                            | 并行编译任务数                                                                       |
| `--skip-scripts` / `--only-scripts`            | 跳过或仅运行 Python `scripts/tests`                                                  |
| `--python-coverage`                            | 与 `--only-scripts` 配合，执行 Python 覆盖率检查（≥ 60%）                             |
| `--keep-workspace` / `--keep-platform`         | 保留本次任务的私有源码快照和平台（不影响原仓库）                                     |
| `--pthread` / `--no-pthread`                   | 启用（默认）或关闭 `MR_USE_TEST_PTHREAD` 并发测试（仅宿主机目标）                    |
| `--coverage` / `--coverage-min-lines PERCENT`  | 生成 gcov/gcovr C 行覆盖率报告；最低百分比参数需配合 `--coverage`（仅 Windows 目标） |
| `--sanitize`                                   | 使用 MSYS2 CLANG64 启用 ASan 与 UBSan 检测（Win64 host-libc）                        |
| `--optimize` / `--werror`                      | Windows C 测试启用 `-O2` / 所有 C 构建将警告视为错误                                 |
| `--suite SUITE` / `--case SUITE NAME`          | 仅运行指定的单个 `MR_TEST` 套件或用例（仅 Windows 目标）                             |
| `--test-timeout TEST_TIMEOUT`                  | C 测试运行超时秒数（默认 `600`）                                                     |

### 平台编译脚本（`ci/integration/vendor.py`）

| 参数             | 说明                                                                                                                  |
|------------------|-----------------------------------------------------------------------------------------------------------------------|
| 位置参数         | 目标芯片标识（STM32：`f103`/`f407`/`h563`/`h743`；CH32 / Zynq：`ch32v003`/`ch32v203`/`ch32v307`/`zed`） |
| `--cc CC`        | 指定交叉编译器可执行文件路径                                                                                          |
| `--upstream-sdk` | 使用官方 SDK 仓库默认分支的最新 `HEAD` 进行编译检查                                                                   |
