"""BloodUnit 模型单元测试"""

import pytest
from datetime import date, timedelta

from bloodguard.models import (
    ABOType,
    RhType,
    BloodType,
    BloodUnit,
    BloodUnitStatus,
    StorageType,
    Patient,
    TransfusionOrder,
    OrderStatus,
    VerificationResult,
    VerificationSummary,
)


class TestBloodType:
    """血型解析测试"""

    def test_parse_ap(self):
        """测试解析 A+"""
        bt = BloodType.parse("A+")
        assert bt.abo == ABOType.A
        assert bt.rh == RhType.POSITIVE

    def test_parse_an(self):
        """测试解析 A-"""
        bt = BloodType.parse("A-")
        assert bt.abo == ABOType.A
        assert bt.rh == RhType.NEGATIVE

    def test_parse_ab_positive(self):
        """测试解析 AB+"""
        bt = BloodType.parse("AB+")
        assert bt.abo == ABOType.AB
        assert bt.rh == RhType.POSITIVE

    def test_parse_ab_negative(self):
        """测试解析 AB-"""
        bt = BloodType.parse("AB-")
        assert bt.abo == ABOType.AB
        assert bt.rh == RhType.NEGATIVE

    def test_parse_o_positive(self):
        """测试解析 O+"""
        bt = BloodType.parse("O+")
        assert bt.abo == ABOType.O
        assert bt.rh == RhType.POSITIVE

    def test_parse_o_negative(self):
        """测试解析 O-"""
        bt = BloodType.parse("O-")
        assert bt.abo == ABOType.O
        assert bt.rh == RhType.NEGATIVE

    def test_parse_lowercase(self):
        """测试解析小写血型"""
        bt = BloodType.parse("a+")
        assert bt.abo == ABOType.A
        assert bt.rh == RhType.POSITIVE

    def test_parse_with_whitespace(self):
        """测试解析带空白的血型"""
        bt = BloodType.parse("  A+  ")
        assert bt.abo == ABOType.A
        assert bt.rh == RhType.POSITIVE

    def test_parse_invalid_abo(self):
        """测试解析无效ABO血型"""
        with pytest.raises(ValueError, match="无法解析 ABO 血型"):
            BloodType.parse("X+")

    def test_parse_missing_rh(self):
        """测试解析缺少Rh标识"""
        with pytest.raises(ValueError, match="缺少 Rh 标识"):
            BloodType.parse("A")

    def test_parse_empty_string(self):
        """测试解析空字符串"""
        with pytest.raises(ValueError, match="血型字符串不能为空"):
            BloodType.parse("")

    def test_str_representation(self):
        """测试字符串表示"""
        bt = BloodType(ABOType.A, RhType.POSITIVE)
        assert str(bt) == "A+"

    def test_equality(self):
        """测试血型相等"""
        bt1 = BloodType.parse("A+")
        bt2 = BloodType.parse("A+")
        assert bt1 == bt2

    def test_inequality(self):
        """测试血型不等"""
        bt1 = BloodType.parse("A+")
        bt2 = BloodType.parse("A-")
        assert bt1 != bt2


class TestBloodUnit:
    """血袋模型测试"""

    def test_create_blood_unit(self):
        """测试创建血袋"""
        today = date.today()
        bt = BloodType.parse("A+")
        unit = BloodUnit(
            unit_id="BT001",
            blood_type=bt,
            collection_date=today - timedelta(days=5),
            expiration_date=today + timedelta(days=30),
            volume_ml=200,
            storage_location="BloodBank-A-001",
        )
        assert unit.unit_id == "BT001"
        assert unit.blood_type == bt
        assert unit.volume_ml == 200
        assert unit.status == BloodUnitStatus.IN_STOCK

    def test_create_blood_unit_invalid_volume(self):
        """测试创建血袋 - 无效血量"""
        today = date.today()
        bt = BloodType.parse("A+")
        with pytest.raises(ValueError, match="血量必须大于0"):
            BloodUnit(
                unit_id="BT001",
                blood_type=bt,
                collection_date=today - timedelta(days=5),
                expiration_date=today + timedelta(days=30),
                volume_ml=0,
                storage_location="BloodBank-A-001",
            )

    def test_create_blood_unit_expiration_before_collection(self):
        """测试创建血袋 - 有效期早于采血日期"""
        today = date.today()
        bt = BloodType.parse("A+")
        with pytest.raises(ValueError, match="有效期不能早于采血日期"):
            BloodUnit(
                unit_id="BT001",
                blood_type=bt,
                collection_date=today,
                expiration_date=today - timedelta(days=1),
                volume_ml=200,
                storage_location="BloodBank-A-001",
            )

    def test_is_expired_false(self):
        """测试血袋未过期"""
        today = date.today()
        bt = BloodType.parse("A+")
        unit = BloodUnit(
            unit_id="BT001",
            blood_type=bt,
            collection_date=today - timedelta(days=5),
            expiration_date=today + timedelta(days=30),
            volume_ml=200,
            storage_location="BloodBank-A-001",
        )
        assert unit.is_expired() is False

    def test_is_expired_true(self):
        """测试血袋已过期"""
        today = date.today()
        bt = BloodType.parse("A+")
        unit = BloodUnit(
            unit_id="BT001",
            blood_type=bt,
            collection_date=today - timedelta(days=40),
            expiration_date=today - timedelta(days=1),
            volume_ml=200,
            storage_location="BloodBank-A-001",
        )
        assert unit.is_expired() is True

    def test_is_expired_on_specific_date(self):
        """测试指定日期检查过期"""
        collection = date(2026, 1, 1)
        expiration = date(2026, 2, 5)
        bt = BloodType(ABOType.A, RhType.POSITIVE)
        unit = BloodUnit(
            unit_id="BT001",
            blood_type=bt,
            collection_date=collection,
            expiration_date=expiration,
            volume_ml=200,
            storage_location="BloodBank-A-001",
        )
        # 2月4日未过期
        assert unit.is_expired(date(2026, 2, 4)) is False
        # 2月5日未过期（当天不算过期）
        assert unit.is_expired(date(2026, 2, 5)) is False
        # 2月6日已过期
        assert unit.is_expired(date(2026, 2, 6)) is True

    def test_days_until_expiration(self):
        """测试距离过期天数"""
        today = date.today()
        bt = BloodType.parse("A+")
        unit = BloodUnit(
            unit_id="BT001",
            blood_type=bt,
            collection_date=today - timedelta(days=5),
            expiration_date=today + timedelta(days=10),
            volume_ml=200,
            storage_location="BloodBank-A-001",
        )
        assert unit.days_until_expiration() == 10

    def test_is_available(self):
        """测试血袋可用性"""
        today = date.today()
        bt = BloodType.parse("A+")
        unit = BloodUnit(
            unit_id="BT001",
            blood_type=bt,
            collection_date=today - timedelta(days=5),
            expiration_date=today + timedelta(days=30),
            volume_ml=200,
            storage_location="BloodBank-A-001",
        )
        # 在库且未过期 -> 可用
        assert unit.is_available() is True
        # 已发出 -> 不可用
        unit.status = BloodUnitStatus.ISSUED
        assert unit.is_available() is False
        # 恢复在库 -> 可用
        unit.status = BloodUnitStatus.IN_STOCK
        assert unit.is_available() is True
        # 过期 -> 不可用
        unit.expiration_date = today - timedelta(days=1)
        assert unit.is_available() is False

    def test_str_representation(self):
        """测试字符串表示"""
        bt = BloodType.parse("A+")
        unit = BloodUnit(
            unit_id="BT001",
            blood_type=bt,
            collection_date=date(2026, 1, 1),
            expiration_date=date(2026, 2, 5),
            volume_ml=200,
            storage_location="BloodBank-A-001",
        )
        assert "BT001" in str(unit)
        assert "A+" in str(unit)
        assert "200ml" in str(unit)


class TestPatient:
    """患者模型测试"""

    def test_create_patient(self):
        """测试创建患者"""
        bt = BloodType.parse("A+")
        patient = Patient(
            patient_id="P001",
            name="张三",
            blood_type=bt,
            ward="内科01",
            bed="01",
        )
        assert patient.patient_id == "P001"
        assert patient.name == "张三"
        assert patient.blood_type == bt

    def test_create_patient_empty_id(self):
        """测试创建患者 - 空ID"""
        bt = BloodType.parse("A+")
        with pytest.raises(ValueError, match="患者ID不能为空"):
            Patient(
                patient_id="",
                name="张三",
                blood_type=bt,
                ward="内科01",
                bed="01",
            )

    def test_create_patient_empty_name(self):
        """测试创建患者 - 空姓名"""
        bt = BloodType.parse("A+")
        with pytest.raises(ValueError, match="患者姓名不能为空"):
            Patient(
                patient_id="P001",
                name="",
                blood_type=bt,
                ward="内科01",
                bed="01",
            )


class TestTransfusionOrder:
    """输血医嘱模型测试"""

    def test_create_order(self):
        """测试创建医嘱"""
        from datetime import datetime
        bt = BloodType.parse("A+")
        order = TransfusionOrder(
            order_id="ORD001",
            patient_id="P001",
            doctor_id="D001",
            blood_unit_type=bt,
            ordered_at=datetime(2026, 5, 7, 10, 0, 0),
        )
        assert order.order_id == "ORD001"
        assert order.patient_id == "P001"
        assert order.blood_unit_type == bt
        assert order.status == OrderStatus.PENDING

    def test_create_order_with_status(self):
        """测试创建医嘱 - 指定状态"""
        from datetime import datetime
        bt = BloodType.parse("A+")
        order = TransfusionOrder(
            order_id="ORD001",
            patient_id="P001",
            doctor_id="D001",
            blood_unit_type=bt,
            ordered_at=datetime(2026, 5, 7, 10, 0, 0),
            status=OrderStatus.IN_PROGRESS,
        )
        assert order.status == OrderStatus.IN_PROGRESS


class TestVerificationSummary:
    """验证汇总测试"""

    def test_summary_all_passed(self):
        """测试全部通过"""
        results = [
            VerificationResult(rule_id="R1", passed=True, message="OK"),
            VerificationResult(rule_id="R2", passed=True, message="OK"),
        ]
        summary = VerificationSummary(results=results)
        assert summary.passed_count == 2
        assert summary.failed_count == 0
        assert summary.all_passed is True

    def test_summary_some_failed(self):
        """测试部分失败"""
        results = [
            VerificationResult(rule_id="R1", passed=True, message="OK"),
            VerificationResult(rule_id="R2", passed=False, message="Failed"),
        ]
        summary = VerificationSummary(results=results)
        assert summary.passed_count == 1
        assert summary.failed_count == 1
        assert summary.all_passed is False

    def test_summary_empty(self):
        """测试空汇总"""
        summary = VerificationSummary()
        assert summary.passed_count == 0
        assert summary.failed_count == 0
        assert summary.all_passed is True  # 空列表 all() 为 True
