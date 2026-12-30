# package 源码包管理

`package` 将平台或组件的源码复制到工程中。以下示例从 mrX 根目录执行，需要 Python 3.11+ 和[主机脚本依赖](../README.md)。从 Git 仓库安装还需要 Git。

| 文件                   | 谁维护     | 用途                                                     |
|------------------------|------------|----------------------------------------------------------|
| `package.toml`         | 包作者     | 描述一个包的名称、版本、依赖和文件映射                   |
| `packages.toml`        | 应用开发者 | 记录工程选用的包及来源，供 `package sync` 读取           |
| `.package/<包名>.json` | 包管理器   | 记录当前安装的文件、校验值和来源，供检查、更新和卸载使用 |

## 试用一个平台包

以下示例适用于尚未安装平台的工作区。`--dry-run` 只预览本次操作。

```bash
python scripts package install https://github.com/mrXena/platform-windows.git --ref v1.0.1 --dry-run
python scripts package install https://github.com/mrXena/platform-windows.git --ref v1.0.1
python scripts package list
python scripts package info win
python scripts package status win
python scripts package status --check
```

要预览切换到 `main` 的变化，或在不再需要该平台时卸载：

```bash
python scripts package update win --ref main --dry-run
python scripts package uninstall win
```

本地安装可传目录或 `package.toml`。Git 安装使用临时检出，`--ref` 支持标签、分支和完整 commit ID，默认使用远端 HEAD。`--path` 指定仓库内的包目录。使用 `-o <目录>` 可将操作目标从 mrX 根目录切换到指定目录。安装、更新、同步和卸载均支持 `--dry-run`；预览 Git 包仍需拉取源码。

`-o` 只改变本次包操作的目标。若安装到其他目录，后续 `list`、`status`、`update` 和 `uninstall` 也要指向同一目录。mrX 默认的 Kconfig、HTC 和 CMake 仍从框架源码树读取文件。

`info` 接受包名、本地路径或 Git URL，可在安装前查看元数据、来源、依赖和文件数量。`list` 列出版本、互斥组、文件数量和状态。`status` 省略包名时检查全部已安装包，分别列出修改和缺失的文件；加 `--check` 时，存在差异会返回非零退出码。

`update <包名>` 重新读取原来源、子目录和原 `ref`，本地目录会读取当前工作副本。跟踪分支时可获取新提交；固定版本时可传 `--ref` 切换版本。更新前检查新增目标、原文件及反向依赖，拒绝覆盖用户文件或丢弃本地修改。

Git 操作需要系统安装 Git。脚本按提交浅拉取，显示解析、下载和检出进度，每条 Git 命令超时 120 秒，临时网络错误最多重试两次。加 `--cache` 可复用 `~/.cache/mrx/package/` 下的 Git 对象，标签和分支仍会查询远端。缓存也可能包含私有仓库内容。

## package.toml

以 [crypto 组件](https://github.com/mrXena/component-crypto) 为例：

```bash
python scripts package install https://github.com/mrXena/component-crypto.git --ref v1.0.0
python scripts kconfig
```

在 `Crypto: Cryptographic algorithms` 菜单中启用所需功能。外扩芯片驱动组件 [`component-drivers`](https://github.com/mrXena/component-drivers) 在同一仓库内提供多个独立包，用 `--path` 选择具体芯片，例如：

```bash
python scripts package install https://github.com/mrXena/component-drivers.git --path gpio/pca9555 --ref v1.0.0
```

以 `crypto` 的目录布局为例，包作者可这样编写清单：

```toml
[package]
name = "crypto"
version = "1.0.0"
description = "Cryptographic algorithms for mrX"
authors = ["MacRsh"]
license = "Apache-2.0"
repository = "https://github.com/mrXena/component-crypto"

[files]
"README.md" = "components/crypto/README.md"
"README_en.md" = "components/crypto/README_en.md"
"LICENSE" = "components/crypto/LICENSE"
"documents" = "components/crypto/documents"
"include" = "include/mrX/components/crypto"
"src" = "components/crypto"
```

文档需要显式映射或包含在已映射的目录中。平台包通常将包根目录的 `README.md` 映射到 `platform/README.md`，组件包则安装到 `components/<包名>/README.md`。这些文件也参与 `status --check`、更新与卸载。早期标签的清单可能不含文档。仓库首页兼作安装指南时，一并映射语言版本、许可证和 `documents/`。芯片包保留各自的接入说明和 binding；测试、CI 脚本和构建产物不随包安装。

- `[package]` 中 `name` 和 `version` 必填。名称支持字母、数字、点、逗号、下划线和连字符。
- `[files]` 左侧相对于包目录，右侧相对于输出根目录。目录递归复制，单文件目标可用尾部 `/` 表示目录。通配符从首个通配路径段起保留相对结构。也可写成 `"src" = { to = "components/crypto", exclude = ["tests/**"] }`，`exclude` 相对于该规则的源目录。
- 可选 `[install]` 中设置 `exclusive = "platform"`，同一组只能安装一个包。
- 可选 `[dependencies]` 支持 `display = "1.0.0"` 和 `network = { git = "https://example.org/network.git", ref = "v2", path = "net" }`。仅声明版本时，依赖需已安装或在本次操作中提供来源。Git 依赖缺失时递归安装；`ref` 支持标签、分支和完整提交，兼容旧的 `tag` 字段（只匹配标签）。可省略 `path`。已安装的依赖缺文件时拒绝安装下游包，文件修改时显示警告。依赖冲突或循环时整批停止。卸载依赖前先卸载使用它的包。
- 新格式会检查未知配置表和字段。`[package]` 还可填写字符串 `repository`。

### 随包安装 CLI 命令

在 `package.toml` 的 `[files]` 中安装脚本，再用可选的 `[scripts]` 声明命令。例如 XVM 的 `vidlc`：

```toml
[files]
"scripts/vidlc" = { to = "components/xvm/scripts/vidlc", exclude = ["__pycache__"] }

[scripts]
vidlc = { plugin = "components/xvm/scripts/vidlc" }
```

安装后运行 `python scripts list` 或 `python scripts vidlc --help`。CLI 从自身工程根目录的 `.package/` 读取命令，更新、同步和卸载时随包记录变更。旧安装需要更新一次才会写入命令声明。`-o` 指定的其他工程由该工程的 CLI 发现命令。

- `plugin` 指向含 `__init__.py` 的已安装目录，按[插件约定](../cli/cli.md#新增插件约定) 提供 `create_plugin(services)`，返回一个与声明同名、无别名和子命令的 `Command`。包内模块使用相对导入。安装和列出命令不会导入插件；查看该命令帮助、补全参数和执行时会在 CLI 进程中加载插件代码，请只安装可信来源。
- 独立脚本可直接写 `convert = "components/demo/scripts/convert.py"`，也可指定含 `__main__.py` 的目录。CLI 使用当前 Python 解释器在会话工作目录启动子进程，透传参数和退出码。
- 入口文件必须由本包安装，路径相对于安装根目录。命令名以小写字母开头，只能包含小写字母、数字和连字符，不能与内置命令、别名或其他包的命令重名。

## 工程清单 packages.toml

下面的清单对应[接入指南](../../usage.md)中的 STM32 和两个可选组件。按需保留条目，将清单保存为 mrX 根目录的 `packages.toml`：

```toml
[packages]
"st,stm32" = { git = "https://github.com/mrXena/platform-st.git", path = "stm32", ref = "v1.0.0" }
pca9555 = { git = "https://github.com/mrXena/component-drivers.git", path = "gpio/pca9555", ref = "v1.0.0" }
crypto = { git = "https://github.com/mrXena/component-crypto.git", ref = "v1.0.0" }
# demo = { local = "../demo" }
```

```bash
python scripts package sync --dry-run
python scripts package sync
python scripts package status --check
```

若应用目录下有 `packages.toml` 和 `mrX/` 子目录，在 **应用目录**执行 `python mrX/scripts package sync packages.toml --cache`，包会安装到 `mrX/`。同步后按[接入顺序](../../usage.md)生成配置和硬件树头文件。

默认读取输出根目录下的 `packages.toml`，也可指定清单路径。`local` 相对清单目录解析。键名必须与包名一致，含点号或逗号的包名要加引号。同步安装缺失的包，更新清单列出的同来源包，保留未列出的包。切换来源需先显式卸载。需要精确复现时直接把 `ref` 写成完整提交 ID。单独执行 `install` 或 `update` 不会改写工程清单。框架的 [`ci/dependencies.toml`](../../../ci/dependencies.toml) 记录仓库名与包路径，CI 默认跟踪各仓库的 `main` 并输出实际提交 ID。`package sync` 读取的是上面的 `[packages]` 格式。

## 文件管理

仅安装可信来源，并检查其递归引用的 Git 依赖。安装拒绝覆盖已有文件，不备份源码。`.package/<包名>.json` 记录来源、版本、依赖、文件路径、SHA-256 和包管理器创建的目录。卸载只删除清单中的文件并清理已登记的空目录；若文件被修改或丢失，先执行 `status` 核对，确认可丢弃修改后再使用 `uninstall <包名> --force`。

## 中断恢复

写入前先在 `.package/pending/` 暂存新内容并校验。若操作中断，先解除文件占用或权限问题，再执行 `python scripts package recover`（使用与原命令相同的 `-o`）。尚未发布操作清单时清理暂存内容；已发布时继续完成这次操作。恢复会核对文件内容，遇到意外修改会停止。旧版的非空 `install.tmp` 无法证明文件归属，需手动核对；旧版遗留的 `lock/` 目录也需确认旧进程已退出后手动移除。新版写入锁随进程结束自动释放。

## 旧版平台兼容

旧版平台可直接传入 `install.toml`，使用其中的 `[platform]` 和 `[[platform.add]]`。输出位置由命令确定，忽略旧的 `[dir].dst`。旧 `.platform/` 状态不会自动导入或删除。

```bash
python scripts package install ./legacy-win/install.toml
python scripts package status win
python scripts package uninstall win
```
