# BloodGuard - 输血安全核查边缘系统

BloodGuard 是一款基于条码/RFID + 规则引擎的边缘计算设备，在护士执行输血前完成"三查七对"自动化核查，及时发现异常并报警，有效防止输血差错，保障患者安全。

## 核心功能

- **自动化三查七对**：扫患者腕带 + 扫血袋条码，系统自动执行所有核查规则
- **血型兼容性检查**：ABO + Rh 血型交叉配血兼容性验证
- **有效期监控**：自动判断血袋是否在有效期内，支持冷藏/冷冻不同存储条件
- **医嘱核验**：核对血袋与输血医嘱的一致性，防止张冠李戴
- **离线模式**：边缘设备可在无网络环境下独立工作
- **告警提示**：critical/error 级别问题立即声光报警

## 技术架构

```
BloodGuard
├── rules/          # 规则引擎
│   ├── blood_type.py    # 血型兼容性规则
│   ├── expiration.py    # 有效期检查规则
│   ├── order.py         # 医嘱核对规则
│   ├── patient.py        # 患者身份核对规则
│   └── engine.py        # 规则编排器
├── hardware/       # 硬件接口
│   └── scanner.py       # 条码扫描器接口
├── data/           # 数据管理
│   └── local_bank.py    # 本地血库缓存
├── integration/    # 系统集成
│   └── his_client.py    # HIS API 客户端
├── cli.py          # CLI 入口
├── config.py       # 配置管理
├── alerts.py       # 告警模块
└── logging/        # 审计日志
    └── audit.py
```

## 安装

### 前置依赖

- Python 3.10+
- pip

### 安装步骤

```bash
cd blood-guard
pip install -r requirements.txt
```

### 快速开始

```bash
# 查看系统状态
python -m bloodguard status

# 扫码核查（解析血袋条码）
python -m bloodguard scan <barcode>

# 执行完整验证流程（三查七对）
python -m bloodguard verify

# 查看/修改配置
python -m bloodguard config show
python -m bloodguard config set his_api_url http://hishospital/api
```

## CLI 命令参考

| 命令 | 说明 |
|------|------|
| `bloodguard scan <barcode>` | 解析血袋条码，查询本地血库缓存，返回血袋信息 |
| `bloodguard verify` | 引导完成三查七对：扫患者腕带 → 扫血袋 → 执行所有规则检查 → 输出结果 |
| `bloodguard status` | 显示系统状态（规则引擎、缓存条目数、HIS连接状态、离线模式） |
| `bloodguard config` | 配置管理（show/set/reset） |

## 配置说明

配置文件位于 `~/.bloodguard/config.json`，或在首次运行后自动生成。

主要配置项：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `scanner_port` | 条码扫描器串口 | `/dev/ttyUSB0` |
| `scanner_baudrate` | 串口波特率 | `9600` |
| `his_api_url` | HIS API 地址（可选） | `""` |
| `offline_mode` | 离线模式开关 | `true` |
| `rules.blood_type_check` | 血型兼容性检查 | `true` |
| `rules.expiration_check` | 有效期检查 | `true` |
| `log_level` | 日志级别 | `INFO` |

## 示例数据

项目自带模拟数据用于测试：

```bash
# 使用示例数据测试扫码
python -m bloodguard scan "BK1234567890"

# 使用示例数据测试完整验证流程
python -m bloodguard verify
```

示例数据文件位于 `data/` 目录：
- `sample_blood_units.csv` - 血袋数据
- `sample_patients.json` - 患者数据
- `sample_orders.json` - 医嘱数据

## 工作流程

```
护士执行输血前
    │
    ▼
┌─────────────────┐
│ 扫患者腕带条码   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 扫血袋条码       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 规则引擎核查     │
│ ├─ 血型兼容性    │
│ ├─ 有效期检查   │
│ ├─ 医嘱核验      │
│ └─ 患者身份核验  │
└────────┬────────┘
         │
         ▼
    ┌────┴────┐
    │ 输出结果 │
    └────┬────┘
         │
    ┌────┴────┐
    │ PASS → 执行输血
    │ WARN → 提示确认
    │ ERROR → 拒绝执行
    └─────────┘
```

## 适用场景

- 基层医院输血科
- 大型医院病房护士站
- 输血服务边缘设备
- 医疗信息化系统集成

## License

MIT

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8qaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
