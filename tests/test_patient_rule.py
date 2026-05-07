"""PatientIdentityRule 单元测试"""

import pytest
from datetime import date, datetime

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
)
from bloodguard.rules.patient import PatientIdentityRule


def make_blood_unit(unit_id: str = "BT001") -> BloodUnit:
    """创建测试用血袋"""
    return BloodUnit(
        unit_id=unit_id,
        blood_type=BloodType(ABOType.A, RhType.POSITIVE),
        collection_date=date.today(),
        expiration_date=date.today(),
        volume_ml=200,
        storage_location="血库A-01",
        status=BloodUnitStatus.IN_STOCK,
        storage_type=StorageType.REFRIGERATED,
    )


def make_patient(patient_id: str = "P001") -> Patient:
    """创建测试用患者"""
    return Patient(
        patient_id=patient_id,
        name="张三",
        blood_type=BloodType(ABOType.A, RhType.POSITIVE),
        ward="ICU-1",
        bed="01",
    )


def make_order(patient_id: str = "P001") -> TransfusionOrder:
    """创建测试用医嘱"""
    return TransfusionOrder(
        order_id="ORD001",
        patient_id=patient_id,
        doctor_id="D001",
        blood_unit_type=BloodType(ABOType.A, RhType.POSITIVE),
        ordered_at=datetime.now(),
        status=OrderStatus.PENDING,
    )


class TestPatientIdentityRule:
    """患者身份核对规则测试"""

    def test_identity_match(self):
        """患者ID与医嘱一致 - 应通过"""
        rule = PatientIdentityRule()
        patient = make_patient("P001")
        order = make_order("P001")
        blood_unit = make_blood_unit()

        result = rule.check(blood_unit, patient, order)
        assert result.passed is True
        assert result.rule_id == "patient_identity"

    def test_identity_mismatch(self):
        """患者ID与医嘱不一致 - 应失败"""
        rule = PatientIdentityRule()
        patient = make_patient("P001")
        order = make_order("P002")  # 不同患者ID
        blood_unit = make_blood_unit()

        result = rule.check(blood_unit, patient, order)
        assert result.passed is False
        assert "患者ID不匹配" in result.details
        assert result.severity.value == "critical"

    def test_rule_properties(self):
        """验证规则属性"""
        rule = PatientIdentityRule()
        assert rule.rule_id == "patient_identity"
        assert rule.name == "患者身份核对"
        assert rule.severity.value == "critical"