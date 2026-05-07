# BloodGuard - Blood Transfusion Safety Verification Edge System

BloodGuard is an edge computing device based on barcode/RFID + rule engine that automates the "Three Checks and Seven Verifications" process before nurses perform blood transfusions, detecting anomalies and alerting in real-time to effectively prevent transfusion errors and ensure patient safety.

## Core Features

- **Automated Three Checks and Seven Verifications**: Scan patient wristband + scan blood bag barcode, system automatically executes all verification rules
- **Blood Type Compatibility Check**: ABO + Rh blood type cross-matching compatibility verification
- **Expiration Monitoring**: Automatically determines if blood bag is within validity period, supports different storage conditions (refrigerated/frozen)
- **Order Verification**: Verifies consistency between blood bag and transfusion order, prevents mismatches
- **Offline Mode**: Edge device can work independently without network connection
- **Alert Notifications**: Critical/error level issues trigger immediate audio-visual alarms

## Technical Architecture

```
BloodGuard
├── rules/          # Rule Engine
│   ├── blood_type.py    # Blood type compatibility rules
│   ├── expiration.py    # Expiration check rules
│   ├── order.py         # Order verification rules
│   ├── patient.py       # Patient identity verification rules
│   └── engine.py        # Rule orchestrator
├── hardware/       # Hardware Interface
│   └── scanner.py       # Barcode scanner interface
├── data/           # Data Management
│   └── local_bank.py    # Local blood bank cache
├── integration/    # System Integration
│   └── his_client.py    # HIS API Client
├── cli.py          # CLI Entry Point
├── config.py       # Configuration Management
├── alerts.py       # Alert Module
└── logging/        # Audit Log
    └── audit.py
```

## Installation

### Prerequisites

- Python 3.10+
- pip

### Installation Steps

```bash
cd blood-guard
pip install -r requirements.txt
```

### Quick Start

```bash
# View system status
python -m bloodguard status

# Scan and verify (parse blood bag barcode)
python -m bloodguard scan <barcode>

# Execute complete verification workflow (Three Checks and Seven Verifications)
python -m bloodguard verify

# View/modify configuration
python -m bloodguard config show
python -m bloodguard config set his_api_url http://hishospital/api
```

## CLI Command Reference

| Command | Description |
|---------|-------------|
| `bloodguard scan <barcode>` | Parse blood bag barcode, query local blood bank cache, return blood bag information |
| `bloodguard verify` | Guide through Three Checks and Seven Verifications: scan patient wristband → scan blood bag → execute all rule checks → output results |
| `bloodguard status` | Display system status (rule engine, cache entry count, HIS connection status, offline mode) |
| `bloodguard config` | Configuration management (show/set/reset) |

## Configuration

Configuration file is located at `~/.bloodguard/config.json`, or automatically generated after first run.

Main configuration items:

| Config | Description | Default |
|--------|-------------|---------|
| `scanner_port` | Barcode scanner serial port | `/dev/ttyUSB0` |
| `scanner_baudrate` | Serial baud rate | `9600` |
| `his_api_url` | HIS API address (optional) | `""` |
| `offline_mode` | Offline mode switch | `true` |
| `rules.blood_type_check` | Blood type compatibility check | `true` |
| `rules.expiration_check` | Expiration check | `true` |
| `log_level` | Log level | `INFO` |

## Sample Data

Project includes mock data for testing:

```bash
# Test scan with sample data
python -m bloodguard scan "BK1234567890"

# Test complete verification workflow with sample data
python -m bloodguard verify
```

Sample data files are located in `data/` directory:
- `sample_blood_units.csv` - Blood unit data
- `sample_patients.json` - Patient data
- `sample_orders.json` - Order data

## Workflow

```
Nurse performs pre-transfusion
    │
    ▼
┌─────────────────┐
│ Scan Patient Wristband │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Scan Blood Bag Barcode │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Rule Engine Verification │
│ ├─ Blood Type Compatibility │
│ ├─ Expiration Check │
│ ├─ Order Verification │
│ └─ Patient Identity Verification │
└────────┬────────┘
         │
         ▼
    ┌────┴────┐
    │ Output Result │
    └────┬────┘
         │
    ┌────┴────┐
    │ PASS → Proceed with Transfusion
    │ WARN → Prompt for Confirmation
    │ ERROR → Refuse Execution
    └─────────┘
```

## Use Cases

- Primary hospital transfusion department
- Large hospital ward nurse station
- Blood transfusion service edge devices
- Medical information system integration

## License

MIT