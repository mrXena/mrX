# 设备驱动（Drivers）

设备驱动层基于统一的设备模型与生命周期契约，屏蔽芯片厂商 SDK 与外设硬件差异，提供面向应用的标准外设接口和面向移植者的 Backend 移植规范；串行外设扩展芯片驱动由独立的 `component-drivers` 组件仓库提供。

## 框架与通用指南

| 文档                         | 说明                                              |
|------------------------------|---------------------------------------------------|
| [驱动框架 Driver](driver.md) | 统一设备模型、注册、查找、打开/关闭与控制生命周期 |
| [驱动组合示例](examples.md)  | 跨外设联动与典型业务组合用法示例                  |

## 外设驱动列表

| 外设  | 使用文档                           | 移植文档（Backend）                    |
|-------|------------------------------------|----------------------------------------|
| GPIO  | [gpio.md](gpio/gpio.md)            | [porting.md](gpio/porting.md)          |
| UART  | [uart.md](uart/uart.md)            | [porting.md](uart/porting.md)          |
| I2C   | [i2c.md](i2c/i2c.md)               | [porting.md](i2c/porting.md)           |
| SPI   | [spi.md](spi/spi.md)               | [porting.md](spi/porting.md)           |
| ADC   | [adc.md](adc/adc.md)               | [porting.md](adc/porting.md)           |
| DAC   | [dac.md](dac/dac.md)               | [porting.md](dac/porting.md)           |
| DMA   | [dma.md](dma/dma.md)               | [porting.md](dma/porting.md)           |
| TMR   | [tmr.md](tmr/tmr.md)               | [porting.md](tmr/porting.md)           |
| PWM   | [pwm.md](pwm/pwm.md)               | [porting.md](pwm/porting.md)           |
| WDT   | [wdt.md](wdt/wdt.md)               | [porting.md](wdt/porting.md)           |
| RAM   | [ram.md](ram/ram.md)               | [porting.md](ram/porting.md)           |
| FLASH | [flash.md](flash/flash.md)         | [porting.md](flash/porting.md)         |
| ETH   | [eth.md](eth/eth.md)               | [porting.md](eth/porting.md)           |
| CAN   | [can.md](can/can.md)               | [porting.md](can/porting.md)           |

## 外扩芯片驱动组件

扩展芯片驱动源码与文档由 [component-drivers](https://github.com/mrXena/component-drivers) 按包提供，
仓库首页说明串行总线的通用行为，包内 `README.md` 说明接线、HardTree 属性、快速上手与运行限制。
在 mrX 根目录按需安装，`--path` 指定包所在子目录：

```bash
python scripts package install https://github.com/mrXena/component-drivers.git --path gpio/pca9555 --ref main
python scripts package status pca9555 --check
```

安装后源码和 HardTree binding 位于 `components/<包名>/`。以 PCA9555 为例，在 Kconfig
中启用 `MR_USE_DRIVER_GPIO` 和 `MR_USE_DRIVER_I2C`，在板级 `.hts` 中为 `gpio,pca9555`
节点指定 `i2c` 引用和 `addr` 地址，再运行 [HTC](../scripts/htc/htc.md)。
HTC 默认扫描 `components/`，无需额外指定 `-B`。

示例安装后可离线阅读 `components/pca9555/README.md`。正式工程请将 `main` 替换为已验证的完整提交 ID。
下表的仓库路径链接到各驱动文档：

| 外设  | 包名       | 仓库路径        | 芯片 / 功能                         |
|-------|------------|-----------------|-------------------------------------|
| GPIO  | `hc165`    | [gpio/hc165](https://github.com/mrXena/component-drivers/blob/main/gpio/hc165/README.md)    | 74HC165 并行输入串行输出扩展        |
| GPIO  | `hc595`    | [gpio/hc595](https://github.com/mrXena/component-drivers/blob/main/gpio/hc595/README.md)    | 74HC595 串行输入并行输出扩展        |
| GPIO  | `mcp23x17` | [gpio/mcp23x17](https://github.com/mrXena/component-drivers/blob/main/gpio/mcp23x17/README.md) | MCP23017（I2C）/ MCP23S17（SPI）    |
| GPIO  | `pca9555`  | [gpio/pca9555](https://github.com/mrXena/component-drivers/blob/main/gpio/pca9555/README.md)  | PCA9555 16 位 I2C GPIO 扩展         |
| GPIO  | `pcf8574`  | [gpio/pcf8574](https://github.com/mrXena/component-drivers/blob/main/gpio/pcf8574/README.md)  | PCF8574/PCF8574A 8 位 I2C GPIO 扩展 |
| ADC   | `ads1x15`  | [adc/ads1x15](https://github.com/mrXena/component-drivers/blob/main/adc/ads1x15/README.md)   | ADS1015/ADS1115 4 通道 I2C ADC      |
| ADC   | `mcp3008`  | [adc/mcp3008](https://github.com/mrXena/component-drivers/blob/main/adc/mcp3008/README.md)   | MCP3008 8 通道 SPI ADC              |
| DAC   | `mcp4725`  | [dac/mcp4725](https://github.com/mrXena/component-drivers/blob/main/dac/mcp4725/README.md)   | MCP4725 12 位 I2C DAC               |
| DAC   | `mcp4922`  | [dac/mcp4922](https://github.com/mrXena/component-drivers/blob/main/dac/mcp4922/README.md)   | MCP4922 双通道 12 位 SPI DAC        |
| PWM   | `pca9685`  | [pwm/pca9685](https://github.com/mrXena/component-drivers/blob/main/pwm/pca9685/README.md)   | PCA9685 16 通道 12 位 I2C PWM       |
| FLASH | `spi-nor`  | [flash/spi-nor](https://github.com/mrXena/component-drivers/blob/main/flash/spi-nor/README.md) | 通用 JEDEC SPI NOR Flash            |

## 相关文档

- 平台端口契约与 HardTree 安装规范见 [平台移植层](../platform/README.md)。
- 硬件描述文件（HTC）编译工具见 [htc 文档](../scripts/htc/htc.md)。
- 框架接入与编译配置见 [框架使用指南](../usage.md)。
