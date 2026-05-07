"""医嘱核对规则测试"""

from datetime import date, datetime, timedelta

import pytest

from bloodguard.models import (
    ABOType,
    BloodType,
    BloodUnit,
    BloodUnitStatus,
    OrderStatus,
    Patient,
    RhType,
    StorageType,
    TransfusionOrder,
)
from bloodguard.rules.order import OrderVerificationRule


@pytest.fixture
def rule():
    return OrderVerificationRule()


@pytest.fixture
def normal_patient():
    return Patient(
        patient_id="P001",
        name="张三",
        blood_type=BloodType(ABOType.A, RhType.POSITIVE),
        ward="内科",
        bed="001",
    )


@pytest.fixture
def normal_blood_unit():
    return BloodUnit(
        unit_id="BU001",
        blood_type=BloodType(ABOType.A, RhType.POSITIVE),
        collection_date=date.today() - timedelta(days=5),
        expiration_date=date.today() + timedelta(days=30),
        volume_ml=200,
        storage_location="血库A区",
        status=BloodUnitStatus.IN_STOCK,
        storage_type=StorageType.REFRIGERATED,
    )


@pytest.fixture
def normal_order(normal_patient):
    return TransfusionOrder(
        order_id="ORD001",
        patient_id="P001",
        doctor_id="D001",
        blood_unit_type=BloodType(ABOType.A, RhType.POSITIVE),
        ordered_at=datetime.now() - timedelta(hours=2),
        status=OrderStatus.PENDING,
    )


class TestOrderVerificationRule:
    def test_all_match_pass(self, rule, normal_blood_unit, normal_patient, normal_order):
        """血袋、医嘱、患者全部匹配 → 通过"""
        result = rule.check(normal_blood_unit, normal_patient, normal_order)
        assert result.passed is True
        assert "通过" in result.message

    def test_blood_type_mismatch(self, rule, normal_blood_unit, normal_patient, normal_order):
        """血袋血型与医嘱不符 → 失败"""
        # 医嘱要求 B 型，但血袋是 A 型
        normal_order = TransfusionOrder(
            order_id="ORD001",
            patient_id="P001",
            doctor_id="D001",
            blood_unit_type=BloodType(ABOType.B, RhType.POSITIVE),
            ordered_at=datetime.now() - timedelta(hours=2),
            status=OrderStatus.PENDING,
        )
        result = rule.check(normal_blood_unit, normal_patient, normal_order)
        assert result.passed is False
        assert "血型不符" in result.details

    def test_blood_unit_issued(self, rule, normal_patient, normal_order):
        """血袋已发出给其他患者 → 失败"""
        blood_unit = BloodUnit(
            unit_id="BU002",
            blood_type=BloodType(ABOType.A, RhType.POSITIVE),
            collection_date=date.today() - timedelta(days=5),
            expiration_date=date.today() + timedelta(days=30),
            volume_ml=200,
            storage_location="血库A区",
            status=BloodUnitStatus.ISSUED,  # 已发出
            storage_type=StorageType.REFRIGERATED,
        )
        result = rule.check(blood_unit, normal_patient, normal_order)
        assert result.passed is False
        assert "状态异常" in result.details

    def test_blood_unit_transfused(self, rule, normal_patient, normal_order):
        """血袋已输注 → 失败"""
        blood_unit = BloodUnit(
            unit_id="BU003",
            blood_type=BloodType(ABOType.A, RhType.POSITIVE),
            collection_date=date.today() - timedelta(days=5),
            expiration_date=date.today() + timedelta(days=30),
            volume_ml=200,
            storage_location="血库A区",
            status=BloodUnitStatus.TRANSFUSED,  # 已输注
            storage_type=StorageType.REFRIGERATED,
        )
        result = rule.check(blood_unit, normal_patient, normal_order)
        assert result.passed is False
        assert "状态异常" in result.details

    def test_blood_unit_discarded(self, rule, normal_patient, normal_order):
        """血袋已报废 → 失败"""
        blood_unit = BloodUnit(
            unit_id="BU004",
            blood_type=BloodType(ABOType.A, RhType.POSITIVE),
            collection_date=date.today() - timedelta(days=5),
            expiration_date=date.today() + timedelta(days=30),
            volume_ml=200,
            storage_location="血库A区",
            status=BloodUnitStatus.DISCARDED,  # 报废
            storage_type=StorageType.REFRIGERATED,
        )
        result = rule.check(blood_unit, normal_patient, normal_order)
        assert result.passed is False
        assert "状态异常" in result.details

    def test_order_cancelled(self, rule, normal_blood_unit, normal_patient):
        """医嘱已取消 → 失败"""
        order = TransfusionOrder(
            order_id="ORD002",
            patient_id="P001",
            doctor_id="D001",
            blood_unit_type=BloodType(ABOType.A, RhType.POSITIVE),
            ordered_at=datetime.now() - timedelta(hours=2),
            status=OrderStatus.CANCELLED,
        )
        result = rule.check(normal_blood_unit, normal_patient, order)
        assert result.passed is False
        assert "医嘱已取消" in result.details

    def test_order_completed(self, rule, normal_blood_unit, normal_patient):
        """医嘱已完成 → 失败"""
        order = TransfusionOrder(
            order_id="ORD003",
            patient_id="P001",
            doctor_id="D001",
            blood_unit_type=BloodType(ABOType.A, RhType.POSITIVE),
            ordered_at=datetime.now() - timedelta(hours=2),
            status=OrderStatus.COMPLETED,
        )
        result = rule.check(normal_blood_unit, normal_patient, order)
        assert result.passed is False
        assert "医嘱已完成" in result.details

    def test_multiple_issues(self, rule, normal_patient):
        """同时存在多个问题 → 报告所有问题"""
        # 血型不符 + 血袋已发出
        blood_unit = BloodUnit(
            unit_id="BU005",
            blood_type=BloodType(ABOType.O, RhType.NEGATIVE),
            collection_date=date.today() - timedelta(days=5),
            expiration_date=date.today() + timedelta(days=30),
            volume_ml=200,
            storage_location="血库A区",
            status=BloodUnitStatus.ISSUED,
            storage_type=StorageType.REFRIGERATED,
        )
        order = TransfusionOrder(
            order_id="ORD004",
            patient_id="P001",
            doctor_id="D001",
            blood_unit_type=BloodType(ABOType.AB, RhType.POSITIVE),
            ordered_at=datetime.now() - timedelta(hours=2),
            status=OrderStatus.PENDING,
        )
        result = rule.check(blood_unit, normal_patient, order)
        assert result.passed is False
        # 两条问题都应出现在 details 中
        assert "血型不符" in result.details
        assert "状态异常" in result.details

    def test_rh_mismatch_in_order(self, rule, normal_blood_unit, normal_patient, normal_order):
        """医嘱 Rh 与血袋 Rh 不符 → 失败"""
        # 医嘱要求 A-，但血袋是 A+
        normal_order = TransfusionOrder(
            order_id="ORD005",
            patient_id="P001",
            doctor_id="D001",
            blood_unit_type=BloodType(ABOType.A, RhType.NEGATIVE),
            ordered_at=datetime.now() - timedelta(hours=2),
            status=OrderStatus.PENDING,
        )
        result = rule.check(normal_blood_unit, normal_patient, normal_order)
        assert result.passed is False
        assert "血型不符" in result.details
