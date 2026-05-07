"""BloodGuard CLI - 输血安全核查边缘系统命令行接口"""

import sys
from datetime import datetime
from pathlib import Path

import click

from bloodguard import __version__
from bloodguard.data.local_bank import LocalBloodBank
from bloodguard.hardware.scanner import MockBarcodeScanner, BarcodeScanner
from bloodguard.models import Patient, TransfusionOrder, OrderStatus, Severity
from bloodguard.rules import (
    BloodTypeCompatibilityRule,
    ExpirationDateRule,
    OrderVerificationRule,
    PatientIdentityRule,
    RuleEngine,
)
from bloodguard.alerts import AlertLevel, AlertModule
from bloodguard.config import Config, ConfigManager


# ──────────────────────────────────────────────
# 全局上下文
# ──────────────────────────────────────────────

def load_config() -> Config:
    """加载配置"""
    manager = ConfigManager()
    return manager.load()


# ──────────────────────────────────────────────
# 主 CLI 入口
# ──────────────────────────────────────────────

@click.group()
@click.version_option(version=__version__)
def cli():
    """BloodGuard — 输血安全核查边缘系统

    用条码/RFID + 规则引擎在护士执行输血前做三查七对自动化核查，
    发现异常立即报警，防止输血差错。
    """
    pass


# ──────────────────────────────────────────────
# scan 子命令
# ──────────────────────────────────────────────

@cli.group()
def scan():
    """扫码核查命令"""
    pass


@scan.command(name="barcode")
@click.argument("barcode", required=False)
@click.option("--scanner", is_flag=True, help="使用扫码枪实时扫描")
def scan_barcode(barcode: str, scanner: bool):
    """解析血袋条码，查询本地血库缓存，返回血袋基本信息

    用法:
      bloodguard scan barcode <条码>
      bloodguard scan barcode --scanner
    """
    if scanner:
        click.echo("请扫描血袋条码（按 Esc 退出）...")
        # 使用 MockBarcodeScanner 模拟扫码枪
        scanner_instance: BarcodeScanner = MockBarcodeScanner()
        barcode = scanner_instance.scan()
        if not barcode:
            click.echo("未扫描到条码，退出。")
            return

    if not barcode:
        click.echo("错误：请提供条码或使用 --scanner 模式。", err=True)
        click.echo("用法: bloodguard scan barcode <条码>")
        sys.exit(1)

    # 解析 ISBT-128 条码（格式示例：BT001234567890A0101）
    # 简化解析：从条码中提取 unit_id
    unit_id = parse_isbt128(barcode)

    # 查询本地血库
    bank = LocalBloodBank()
    bank_data_dir = Path(__file__).parent.parent.parent / "data"
    sample_data = bank_data_dir / "sample_blood_units.json"

    if sample_data.exists():
        bank.load_from_json(str(sample_data))
    else:
        click.echo("警告：未找到示例数据文件，仅解析条码。")

    blood_unit = bank.find_by_barcode(unit_id)

    if blood_unit:
        click.echo(f"\n{'='*50}")
        click.echo(f"  血袋信息 - {unit_id}")
        click.echo(f"{'='*50}")
        click.echo(f"  血型:     {blood_unit.blood_type}")
        click.echo(f"  血量:     {blood_unit.volume_ml}ml")
        click.echo(f"  有效期:   {blood_unit.expiration_date}")
        click.echo(f"  状态:     {blood_unit.status.value}")
        click.echo(f"  存储位置: {blood_unit.storage_location}")
        click.echo(f"  采血日期: {blood_unit.collection_date}")

        if blood_unit.is_expired():
            click.secho("  ⚠️  该血袋已过期！", fg="red")
        else:
            days_left = blood_unit.days_until_expiration()
            click.secho(f"  剩余有效期: {days_left} 天", fg="green")
        click.echo(f"{'='*50}\n")
    else:
        click.secho(f"错误：未找到条码 {unit_id} 对应的血袋", err=True, fg="red")
        sys.exit(1)


def parse_isbt128(barcode: str) -> str:
    """解析 ISBT-128 条码，提取血袋编号

    ISBT-128 格式: 标识符 + 血袋编号
    简化实现：直接返回原始条码字符串
    """
    if not barcode:
        raise ValueError("条码不能为空")
    return barcode.strip()


# ──────────────────────────────────────────────
# verify 子命令
# ──────────────────────────────────────────────

@cli.group()
def verify():
    """完整验证流程命令"""
    pass


@verify.command(name="transfusion")
@click.option("--patient-id", help="患者ID（可手动输入）")
@click.option("--order-id", help="医嘱ID（可手动输入）")
@click.option("--blood-barcode", help="血袋条码（可手动输入）")
@click.option("--offline", is_flag=True, help="离线模式")
def verify_transfusion(patient_id: str, order_id: str, blood_barcode: str, offline: bool):
    """引导护士完成三查七对流程

    交互式流程：
    1. 扫患者腕带
    2. 扫血袋条码
    3. 系统自动执行所有规则检查
    4. 输出通过/警告/错误
    """
    alert = AlertModule()

    # 加载本地血库数据
    bank = LocalBloodBank()
    bank_data_dir = Path(__file__).parent.parent.parent / "data"

    sample_blood = bank_data_dir / "sample_blood_units.json"

    if sample_blood.exists():
        bank.load_from_json(str(sample_blood))

    click.echo("\n" + "="*50)
    click.echo("  BloodGuard 输血安全核查")
    click.echo("="*50)

    # Step 1: 扫患者腕带
    if not patient_id:
        click.echo("\n[Step 1] 请扫描患者腕带条码...")
        scanner = MockBarcodeScanner()
        patient_id = scanner.scan()
        if not patient_id:
            click.secho("错误：未扫描到患者条码", fg="red")
            sys.exit(2)

    # Step 2: 扫血袋条码
    if not blood_barcode:
        click.echo("\n[Step 2] 请扫描血袋条码...")
        scanner = MockBarcodeScanner()
        blood_barcode = scanner.scan()
        if not blood_barcode:
            click.secho("错误：未扫描到血袋条码", fg="red")
            sys.exit(2)

    unit_id = parse_isbt128(blood_barcode)

    # 查询数据
    blood_unit = bank.find_by_barcode(unit_id)

    # 模拟患者和医嘱数据（离线模式使用示例数据）
    patient = _get_mock_patient(patient_id)
    order = _get_mock_order(order_id, patient_id)

    if not blood_unit:
        click.secho(f"\n错误：未找到条码 {unit_id} 对应的血袋", fg="red")
        alert.trigger(AlertLevel.ERROR, "血袋未找到")
        sys.exit(2)

    # 加载规则引擎
    engine = RuleEngine()
    engine.add_rule(BloodTypeCompatibilityRule())
    engine.add_rule(ExpirationDateRule())
    engine.add_rule(OrderVerificationRule())
    engine.add_rule(PatientIdentityRule())

    # 执行核查
    summary = engine.run_all(blood_unit, patient, order)

    # 输出结果
    click.echo(f"\n{'='*50}")
    click.echo("  核查结果")
    click.echo(f"{'='*50}")

    if summary.all_passed:
        click.secho("  ✅ 核查通过", fg="green", bold=True)
        alert.trigger(AlertLevel.INFO, "输血核查通过")
    else:
        stats = engine.get_summary(summary)
        if stats["has_critical"]:
            click.secho("  ❌ 核查失败 — 严重错误", fg="red", bold=True)
            alert.trigger(AlertLevel.CRITICAL, "输血核查严重错误")
        elif stats["has_errors"]:
            click.secho("  ⚠️  核查失败 — 错误", fg="red", bold=True)
            alert.trigger(AlertLevel.ERROR, "输血核查错误")
        else:
            click.secho("  ⚠️  核查警告", fg="yellow", bold=True)
            alert.trigger(AlertLevel.WARN, "输血核查警告")

    # 显示详情
    for result in summary.results:
        if result.passed:
            status_icon = "✅"
            color = "green"
        else:
            status_icon = "❌"
            color = "red" if result.severity.value in ("error", "critical") else "yellow"

        click.secho(f"  {status_icon} {result.rule_id}: {result.message}", fg=color)
        if result.details:
            click.echo(f"      详情: {result.details}")

    click.echo(f"\n  通过: {summary.passed_count} / {len(summary.results)}")
    click.echo(f"{'='*50}\n")

    # 返回码：0=通过, 1=警告, 2=错误
    if summary.all_passed:
        sys.exit(0)
    elif summary.has_critical or any(r.severity == Severity.ERROR and not r.passed for r in summary.results):
        sys.exit(2)
    else:
        sys.exit(1)


def _get_mock_patient(patient_id: str) -> Patient:
    """获取模拟患者数据"""
    bank_data_dir = Path(__file__).parent.parent.parent / "data"
    patients_file = bank_data_dir / "sample_patients.json"

    if patients_file.exists():
        with open(patients_file, encoding="utf-8") as f:
            import json
            data = json.load(f)
            for p in data:
                if p["patient_id"] == patient_id:
                    from bloodguard.models import BloodType
                    bt = BloodType.parse(p["blood_type"])
                    return Patient(
                        patient_id=p["patient_id"],
                        name=p["name"],
                        blood_type=bt,
                        ward=p["ward"],
                        bed=p["bed"],
                    )

    # 默认模拟患者
    from bloodguard.models import BloodType, ABOType, RhType
    return Patient(
        patient_id=patient_id,
        name="张三",
        blood_type=BloodType(ABOType.A, RhType.POSITIVE),
        ward="心内科",
        bed="12床",
    )


def _get_mock_order(order_id: str, patient_id: str) -> TransfusionOrder:
    """获取模拟医嘱数据"""
    bank_data_dir = Path(__file__).parent.parent.parent / "data"
    orders_file = bank_data_dir / "sample_orders.json"

    if orders_file.exists():
        with open(orders_file, encoding="utf-8") as f:
            import json
            data = json.load(f)
            for o in data:
                if o["order_id"] == order_id or o["patient_id"] == patient_id:
                    from bloodguard.models import BloodType
                    bt = BloodType.parse(o["blood_unit_type"])
                    return TransfusionOrder(
                        order_id=o["order_id"],
                        patient_id=o["patient_id"],
                        doctor_id=o["doctor_id"],
                        blood_unit_type=bt,
                        ordered_at=datetime.fromisoformat(o["ordered_at"]),
                        status=OrderStatus.PENDING,
                        notes=o.get("notes"),
                    )

    # 默认模拟医嘱
    from bloodguard.models import BloodType, ABOType, RhType
    return TransfusionOrder(
        order_id=order_id or "ORD001",
        patient_id=patient_id,
        doctor_id="DOC001",
        blood_unit_type=BloodType(ABOType.A, RhType.POSITIVE),
        ordered_at=datetime.now(),
        status=OrderStatus.PENDING,
    )


# ──────────────────────────────────────────────
# status 子命令
# ──────────────────────────────────────────────

@cli.group()
def status():
    """系统状态命令"""
    pass


@status.command(name="show")
def status_show():
    """显示系统状态

    显示：规则引擎就绪状态、最后核查时间、本地血库缓存条目数、
    HIS 连接状态、离线模式指示
    """
    config = load_config()

    # 规则引擎状态
    engine = RuleEngine()
    engine.add_rule(BloodTypeCompatibilityRule())
    engine.add_rule(ExpirationDateRule())
    engine.add_rule(OrderVerificationRule())
    engine.add_rule(PatientIdentityRule())

    # 本地血库缓存统计
    bank = LocalBloodBank()
    bank_data_dir = Path(__file__).parent.parent.parent / "data"
    sample_blood = bank_data_dir / "sample_blood_units.json"

    cache_count = 0
    if sample_blood.exists():
        bank.load_from_json(str(sample_blood))
        cache_count = len(bank._units)

    # HIS 连接状态
    his_status = "已连接" if config.his_api_url else "未配置（离线模式）"

    click.echo("\n" + "="*50)
    click.echo("  BloodGuard 系统状态")
    click.echo("="*50)
    click.echo(f"  版本:       {__version__}")
    click.echo(f"  规则引擎:   ✅ 就绪 ({len(engine)} 条规则)")
    click.echo(f"  血库缓存:   {cache_count} 条记录")
    click.echo(f"  HIS API:    {his_status}")
    click.echo(f"  离线模式:   {'是' if config.offline_mode else '否'}")
    click.echo(f"  配置路径:   {ConfigManager().config_path}")
    click.echo(f"{'='*50}\n")


# ──────────────────────────────────────────────
# config 子命令
# ──────────────────────────────────────────────

@cli.group()
def config_cmd():
    """配置管理命令"""
    pass


@config_cmd.command(name="show")
def config_show():
    """显示当前配置"""
    manager = ConfigManager()
    cfg = manager.load()

    click.echo("\n" + "="*50)
    click.echo("  BloodGuard 当前配置")
    click.echo("="*50)
    click.echo(f"  HIS API URL:     {cfg.his_api_url or '(未配置)'}")
    click.echo(f"  离线模式:        {cfg.offline_mode}")
    click.echo(f"  扫描枪端口:      {cfg.scanner_port or '(未配置)'}")
    click.echo(f"  扫描枪波特率:    {cfg.scanner_baudrate}")
    click.echo(f"  启用血型规则:    {cfg.enable_blood_type_rule}")
    click.echo(f"  启用有效期规则:  {cfg.enable_expiration_rule}")
    click.echo(f"  启用医嘱规则:    {cfg.enable_order_rule}")
    click.echo(f"  启用患者规则:    {cfg.enable_patient_rule}")
    click.echo(f"{'='*50}\n")


@config_cmd.command(name="set")
@click.argument("key")
@click.argument("value")
def config_set(key: str, value: str):
    """修改配置项

    用法: bloodguard config set <key> <value>
    """
    manager = ConfigManager()

    # 允许的配置项
    valid_keys = {
        "his_api_url": "his_api_url",
        "offline_mode": "offline_mode",
        "scanner_port": "scanner_port",
        "scanner_baudrate": "scanner_baudrate",
        "enable_blood_type_rule": "enable_blood_type_rule",
        "enable_expiration_rule": "enable_expiration_rule",
        "enable_order_rule": "enable_order_rule",
        "enable_patient_rule": "enable_patient_rule",
    }

    key_lower = key.lower()
    if key_lower not in valid_keys:
        click.secho(f"错误：无效的配置项 '{key}'", fg="red")
        click.echo("有效的配置项: " + ", ".join(valid_keys.keys()))
        sys.exit(1)

    attr = valid_keys[key_lower]

    # 类型转换
    if attr in ("offline_mode", "enable_blood_type_rule", "enable_expiration_rule",
               "enable_order_rule", "enable_patient_rule"):
        new_value = value.lower() in ("true", "1", "yes", "on")
    elif attr == "scanner_baudrate":
        new_value = int(value)
    else:
        new_value = value if value != "(未配置)" else None

    # 更新配置
    current = manager.get_config()
    setattr(current, attr, new_value)
    manager.update_config(current)

    click.secho(f"✅ 配置已更新: {key} = {new_value}", fg="green")


@config_cmd.command(name="reset")
def config_reset():
    """恢复默认配置"""
    manager = ConfigManager()
    manager.reset_to_defaults()
    click.secho("✅ 配置已重置为默认值", fg="green")


# ──────────────────────────────────────────────
# CLI 入口点
# ──────────────────────────────────────────────

def main():
    """CLI 主入口"""
    cli()


if __name__ == "__main__":
    main()