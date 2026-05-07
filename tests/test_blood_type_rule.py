"""血型兼容性规则测试"""

from datetime import date, datetime

import pytest

from bloodguard.models import (
    ABOType,
    BloodType,
    BloodUnit,
    BloodUnitStatus,
    OrderStatus,
    Patient,
    RhType,
    TransfusionOrder,
)
from bloodguard.rules.blood_type import ABO_COMPATIBILITY, BloodTypeCompatibilityRule


@pytest.fixture
def rule():
    return BloodTypeCompatibilityRule()


@pytest.fixture
def base_order():
    return TransfusionOrder(
        order_id="ORD001",
        patient_id="P001",
        doctor_id="D001",
        blood_unit_type=BloodType.parse("A+"),
        ordered_at=datetime.now(),
        status=OrderStatus.PENDING,
    )


class TestABOCompatibility:
    """测试ABO兼容性表

    兼容性表表示：供血者血型 -> 可以接受血液的患者血型集合
    例如：ABO_COMPATIBILITY[A] = {A, AB} 表示A型血可以输给A型和AB型患者
    """

    def test_a_donor_to_a_patient(self):
        """A型血 → A型患者（兼容）"""
        assert ABOType.A in ABO_COMPATIBILITY[ABOType.A]

    def test_a_donor_to_ab_patient(self):
        """A型血 → AB型患者（兼容）"""
        assert ABOType.AB in ABO_COMPATIBILITY[ABOType.A]

    def test_a_donor_to_b_patient(self):
        """A型血 → B型患者（不兼容）"""
        assert ABOType.B not in ABO_COMPATIBILITY[ABOType.A]

    def test_a_donor_to_o_patient(self):
        """A型血 → O型患者（不兼容）"""
        assert ABOType.O not in ABO_COMPATIBILITY[ABOType.A]

    def test_b_donor_to_b_patient(self):
        """B型血 → B型患者（兼容）"""
        assert ABOType.B in ABO_COMPATIBILITY[ABOType.B]

    def test_b_donor_to_ab_patient(self):
        """B型血 → AB型患者（兼容）"""
        assert ABOType.AB in ABO_COMPATIBILITY[ABOType.B]

    def test_b_donor_to_a_patient(self):
        """B型血 → A型患者（不兼容）"""
        assert ABOType.A not in ABO_COMPATIBILITY[ABOType.B]

    def test_b_donor_to_o_patient(self):
        """B型血 → O型患者（不兼容）"""
        assert ABOType.O not in ABO_COMPATIBILITY[ABOType.B]

    def test_ab_donor_to_ab_patient(self):
        """AB型血 → AB型患者（兼容）"""
        assert ABOType.AB in ABO_COMPATIBILITY[ABOType.AB]

    def test_ab_donor_to_a_patient(self):
        """AB型血 → A型患者（不兼容）"""
        assert ABOType.A not in ABO_COMPATIBILITY[ABOType.AB]

    def test_ab_donor_to_b_patient(self):
        """AB型血 → B型患者（不兼容）"""
        assert ABOType.B not in ABO_COMPATIBILITY[ABOType.AB]

    def test_ab_donor_to_o_patient(self):
        """AB型血 → O型患者（不兼容）"""
        assert ABOType.O not in ABO_COMPATIBILITY[ABOType.AB]

    def test_o_donor_to_all(self):
        """O型血 → 所有血型患者（兼容）"""
        for abo in ABOType:
            assert abo in ABO_COMPATIBILITY[ABOType.O]


class TestBloodTypeCompatibilityRule:
    """测试血型兼容性规则"""

    def test_compatible_a_to_a(self, rule, base_order):
        """A+ → A+（兼容）"""
        donor = BloodUnit(
            unit_id="BU001",
            blood_type=BloodType.parse("A+"),
            collection_date=date.today(),
            expiration_date=date.today(),
            volume_ml=200,
            storage_location="A1",
        )
        patient = Patient(
            patient_id="P001",
            name="张三",
            blood_type=BloodType.parse("A+"),
            ward="内科",
            bed="001",
        )
        result = rule.check(donor, patient, base_order)
        assert result.passed is True

    def test_compatible_a_to_ab(self, rule, base_order):
        """A+ → AB+（兼容）"""
        donor = BloodUnit(
            unit_id="BU001",
            blood_type=BloodType.parse("A+"),
            collection_date=date.today(),
            expiration_date=date.today(),
            volume_ml=200,
            storage_location="A1",
        )
        patient = Patient(
            patient_id="P001",
            name="张三",
            blood_type=BloodType.parse("AB+"),
            ward="内科",
            bed="001",
        )
        result = rule.check(donor, patient, base_order)
        assert result.passed is True

    def test_incompatible_a_to_b(self, rule, base_order):
        """A+ → B+（不兼容）"""
        donor = BloodUnit(
            unit_id="BU001",
            blood_type=BloodType.parse("A+"),
            collection_date=date.today(),
            expiration_date=date.today(),
            volume_ml=200,
            storage_location="A1",
        )
        patient = Patient(
            patient_id="P001",
            name="张三",
            blood_type=BloodType.parse("B+"),
            ward="内科",
            bed="001",
        )
        result = rule.check(donor, patient, base_order)
        assert result.passed is False
        assert "ABO不兼容" in result.details

    def test_incompatible_o_to_ab_neg_patient(self, rule, base_order):
        """O+ → AB-（不兼容：Rh问题）"""
        donor = BloodUnit(
            unit_id="BU001",
            blood_type=BloodType.parse("O+"),
            collection_date=date.today(),
            expiration_date=date.today(),
            volume_ml=200,
            storage_location="A1",
        )
        patient = Patient(
            patient_id="P001",
            name="张三",
            blood_type=BloodType.parse("AB-"),
            ward="内科",
            bed="001",
        )
        result = rule.check(donor, patient, base_order)
        assert result.passed is False
        assert "Rh不兼容" in result.details

    def test_compatible_o_neg_to_ab_neg(self, rule, base_order):
        """O- → AB-（兼容）"""
        donor = BloodUnit(
            unit_id="BU001",
            blood_type=BloodType.parse("O-"),
            collection_date=date.today(),
            expiration_date=date.today(),
            volume_ml=200,
            storage_location="A1",
        )
        patient = Patient(
            patient_id="P001",
            name="张三",
            blood_type=BloodType.parse("AB-"),
            ward="内科",
            bed="001",
        )
        result = rule.check(donor, patient, base_order)
        assert result.passed is True

    def test_incompatible_rh_neg_patient_to_rh_pos_donor(self, rule, base_order):
        """A- 患者 不能接受 A+ 血液"""
        donor = BloodUnit(
            unit_id="BU001",
            blood_type=BloodType.parse("A+"),
            collection_date=date.today(),
            expiration_date=date.today(),
            volume_ml=200,
            storage_location="A1",
        )
        patient = Patient(
            patient_id="P001",
            name="张三",
            blood_type=BloodType.parse("A-"),
            ward="内科",
            bed="001",
        )
        result = rule.check(donor, patient, base_order)
        assert result.passed is False
        assert "Rh不兼容" in result.details

    def test_compatible_rh_pos_patient_can_receive_rh_neg_donor(self, rule, base_order):
        """A+ 患者可以接受 A- 血液"""
        donor = BloodUnit(
            unit_id="BU001",
            blood_type=BloodType.parse("A-"),
            collection_date=date.today(),
            expiration_date=date.today(),
            volume_ml=200,
            storage_location="A1",
        )
        patient = Patient(
            patient_id="P001",
            name="张三",
            blood_type=BloodType.parse("A+"),
            ward="内科",
            bed="001",
        )
        result = rule.check(donor, patient, base_order)
        assert result.passed is True

    def test_all_ab_combinations(self, rule, base_order):
        """测试所有ABO组合"""
        blood_types = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
        results = []

        for donor_str in blood_types:
            for patient_str in blood_types:
                donor = BloodUnit(
                    unit_id="BU001",
                    blood_type=BloodType.parse(donor_str),
                    collection_date=date.today(),
                    expiration_date=date.today(),
                    volume_ml=200,
                    storage_location="A1",
                )
                patient = Patient(
                    patient_id="P001",
                    name="张三",
                    blood_type=BloodType.parse(patient_str),
                    ward="内科",
                    bed="001",
                )
                result = rule.check(donor, patient, base_order)
                results.append((donor_str, patient_str, result.passed))

        # O-型血（Rh阴性）是万能供血者，可以输给所有血型
        for patient_str in blood_types:
            o_neg_donor_result = next(r for d, p, r in results if d == "O-" and p == patient_str)
            assert o_neg_donor_result is True, f"O- -> {patient_str} should be compatible"

        # AB型血只能输给AB型患者，且Rh需兼容
        # AB+ (Rh阳性) 不能输给 AB- (Rh阴性) 患者
        # AB- (Rh阴性) 可以输给 AB+ 或 AB- 患者
        for patient_str in blood_types:
            ab_pos_donor_result = next(r for d, p, r in results if d == "AB+" and p == patient_str)
            # AB+只能输给AB+（Rh阳性），不能输给AB-（Rh阴性）
            expected = patient_str == "AB+"
            assert ab_pos_donor_result is expected, f"AB+ -> {patient_str}: expected {expected}, got {ab_pos_donor_result}"
