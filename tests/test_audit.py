"""审计日志模块测试"""

import json
from datetime import datetime, timedelta

import pytest

from bloodguard.logging.audit import AuditLogger
from bloodguard.models import (
    ABOType,
    BloodType,
    BloodUnit,
    BloodUnitStatus,
    Patient,
    RhType,
    Severity,
    StorageType,
    TransfusionOrder,
    VerificationResult,
    VerificationSummary,
)


class TestAuditLogger:
    """审计日志测试"""

    @pytest.fixture
    def temp_log_dir(self, tmp_path):
        """创建临时日志目录"""
        log_dir = tmp_path / "logs"
        log_dir.mkdir()
        return log_dir

    @pytest.fixture
    def audit_logger(self, temp_log_dir, monkeypatch):
        """创建审计日志实例（使用临时目录）"""
        def mock_get_log_dir():
            return temp_log_dir

        monkeypatch.setattr("bloodguard.logging.audit._get_log_dir", mock_get_log_dir)

        logger = AuditLogger()
        logger._log_dir = temp_log_dir
        logger._log_file = temp_log_dir / "audit.log"
        return logger

    @pytest.fixture
    def sample_blood_unit(self):
        """创建示例血袋"""
        return BloodUnit(
            unit_id="BT0012345678901",
            blood_type=BloodType(abo=ABOType.A, rh=RhType.POSITIVE),
            expiration_date=datetime.now() + timedelta(days=10),
            collection_date=datetime.now() - timedelta(days=5),
            volume_ml=200,
            storage_location="A-1-1",
            status=BloodUnitStatus.IN_STOCK,
            storage_type=StorageType.REFRIGERATED,
        )

    @pytest.fixture
    def sample_patient(self):
        """创建示例患者"""
        return Patient(
            patient_id="P001",
            name="张三",
            blood_type=BloodType(abo=ABOType.A, rh=RhType.POSITIVE),
            ward="心内科",
            bed="01",
        )

    @pytest.fixture
    def sample_order(self):
        """创建示例医嘱"""
        return TransfusionOrder(
            order_id="ORD001",
            patient_id="P001",
            doctor_id="D001",
            blood_unit_type=BloodType(abo=ABOType.A, rh=RhType.POSITIVE),
            ordered_at=datetime.now() - timedelta(hours=2),
            status="pending",
            notes="",
        )

    def test_log_verification(self, audit_logger):
        """测试记录核查结果"""
        results = [
            VerificationResult(
                rule_id="blood_type_compatibility",
                passed=True,
                message="血型兼容",
                details="",
                severity=Severity.CRITICAL,
            ),
            VerificationResult(
                rule_id="expiration_date",
                passed=True,
                message="未过期",
                details="",
                severity=Severity.ERROR,
            ),
        ]
        summary = VerificationSummary(results=results)

        audit_logger.log_verification(
            nurse_id="N001",
            patient_id="P001",
            blood_unit_barcode="BT0012345678901",
            verification_summary=summary,
            order_id="ORD001",
        )

        assert audit_logger._log_file.exists()

        with open(audit_logger._log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            assert len(lines) >= 1

            last_line = json.loads(lines[-1].strip())
            assert last_line["event"] == "transfusion_verification"
            assert last_line["nurse_id"] == "N001"
            assert last_line["patient_id"] == "P001"
            assert last_line["blood_unit_barcode"] == "BT0012345678901"
            assert last_line["order_id"] == "ORD001"
            assert last_line["result"] == "PASS"
            assert last_line["total_rules"] == 2
            assert last_line["passed_count"] == 2
            assert last_line["failed_count"] == 0

    def test_log_verification_failure(self, audit_logger):
        """测试记录失败的核查"""
        results = [
            VerificationResult(
                rule_id="blood_type_compatibility",
                passed=False,
                message="血型不兼容",
                details="A+ 患者不能接受 B+ 血",
                severity=Severity.CRITICAL,
            ),
        ]
        summary = VerificationSummary(results=results)

        audit_logger.log_verification(
            nurse_id="N001",
            patient_id="P001",
            blood_unit_barcode="BT0012345678901",
            verification_summary=summary,
        )

        assert audit_logger._log_file.exists()

        with open(audit_logger._log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            last_line = json.loads(lines[-1].strip())
            assert last_line["result"] == "FAIL"
            assert last_line["failed_count"] == 1
            assert last_line["has_critical"] is True

    def test_log_scan_success(self, audit_logger):
        """测试记录扫码成功"""
        audit_logger.log_scan(
            scanner_id="SCANNER-01",
            barcode="BT0012345678901",
            scan_result="success",
            nurse_id="N001",
        )

        assert audit_logger._log_file.exists()

        with open(audit_logger._log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            last_line = json.loads(lines[-1].strip())
            assert last_line["event"] == "barcode_scan"
            assert last_line["scanner_id"] == "SCANNER-01"
            assert last_line["barcode"] == "BT0012345678901"
            assert last_line["scan_result"] == "success"

    def test_log_scan_invalid(self, audit_logger):
        """测试记录无效条码"""
        audit_logger.log_scan(
            scanner_id="SCANNER-01",
            barcode="INVALID123",
            scan_result="invalid",
        )

        with open(audit_logger._log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            last_line = json.loads(lines[-1].strip())
            assert last_line["scan_result"] == "invalid"

    def test_log_system_event(self, audit_logger):
        """测试记录系统事件"""
        audit_logger.log_system_event(
            event_type="startup",
            details="BloodGuard 系统启动",
            user="system",
        )

        with open(audit_logger._log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            last_line = json.loads(lines[-1].strip())
            assert last_line["event"] == "system_startup"
            assert last_line["details"] == "BloodGuard 系统启动"
            assert last_line["user"] == "system"

    def test_get_recent_logs(self, audit_logger):
        """测试获取最近日志"""
        for i in range(5):
            audit_logger.log_scan(
                scanner_id=f"SCANNER-{i}",
                barcode=f"BT{i:010d}",
                scan_result="success",
            )

        logs = audit_logger.get_recent_logs(count=3)
        assert len(logs) == 3

    def test_get_recent_logs_empty(self, audit_logger):
        """测试获取空日志"""
        logs = audit_logger.get_recent_logs()
        assert isinstance(logs, list)

    def test_multiple_events_same_session(self, audit_logger):
        """测试同一会话多次记录"""
        audit_logger.log_scan(
            scanner_id="SCANNER-01",
            barcode="BT0012345678901",
            scan_result="success",
            nurse_id="N001",
        )

        results = [
            VerificationResult(
                rule_id="blood_type_compatibility",
                passed=True,
                message="通过",
                details="",
                severity=Severity.CRITICAL,
            ),
        ]
        summary = VerificationSummary(results=results)

        audit_logger.log_verification(
            nurse_id="N001",
            patient_id="P001",
            blood_unit_barcode="BT0012345678901",
            verification_summary=summary,
        )

        with open(audit_logger._log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            assert len(lines) == 2

            scan_log = json.loads(lines[0].strip())
            verify_log = json.loads(lines[1].strip())

            assert scan_log["event"] == "barcode_scan"
            assert verify_log["event"] == "transfusion_verification"

    def test_log_file_path_property(self, audit_logger):
        """测试日志文件路径属性"""
        assert audit_logger.log_file_path == audit_logger._log_file
        assert audit_logger.log_file_path.name == "audit.log"

    def test_rule_details_include_all_fields(self, audit_logger):
        """测试规则详情包含所有必要字段"""
        results = [
            VerificationResult(
                rule_id="blood_type_compatibility",
                passed=False,
                message="血型不兼容",
                details="患者血型 A+，供血者血型 B+",
                severity=Severity.CRITICAL,
            ),
            VerificationResult(
                rule_id="expiration_date",
                passed=True,
                message="未过期",
                details="",
                severity=Severity.ERROR,
            ),
        ]
        summary = VerificationSummary(results=results)

        audit_logger.log_verification(
            nurse_id="N001",
            patient_id="P001",
            blood_unit_barcode="BT0012345678901",
            verification_summary=summary,
        )

        with open(audit_logger._log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            last_line = json.loads(lines[-1].strip())

            assert "rule_details" in last_line
            assert len(last_line["rule_details"]) == 2

            rule1 = last_line["rule_details"][0]
            assert rule1["rule_id"] == "blood_type_compatibility"
            assert rule1["passed"] is False
            assert rule1["message"] == "血型不兼容"
            assert rule1["severity"] == "CRITICAL"

            rule2 = last_line["rule_details"][1]
            assert rule2["rule_id"] == "expiration_date"
            assert rule2["passed"] is True
            assert rule2["severity"] == "ERROR"