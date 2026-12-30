# 平台移植层（Platform）

平台移植层为 mrX 内核提供与硬件或宿主环境相关的底层端口契约（`mr_port_*`，涵盖时钟节拍、中断开关、字符输出、断言与缓存维护），并通过 `package` 命令从源码包安装具体目标的实现到 `platform/`。

## 文档列表

| 文档                               | 说明                                                          |
|------------------------------------|---------------------------------------------------------------|
| [平台移植层 Platform](platform.md) | `package.toml` 规范、`mr_port_*` 移植契约、内核启动与配置说明 |

## 相关文档

- 平台包安装、查看与卸载工具见 [package 命令文档](../scripts/package/package.md)。

-

各平台包与芯片运行期说明见 [STM32](https://github.com/mrXena/platform-st/blob/main/stm32/README.md)、[WCH CH32](https://github.com/mrXena/platform-wch/blob/main/ch32/README.md)、[Zynq-7000](https://github.com/mrXena/platform-xilinx/blob/main/zynq7000/README.md) 与 [Windows](https://github.com/mrXena/platform-windows/blob/main/README.md) 仓库 README。

- 框架接入与构建流程见 [框架使用指南](../usage.md)。
